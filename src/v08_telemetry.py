"""Local Windows telemetry with no helper executables or audio recording."""

import ctypes as C
from ctypes import wintypes as W
from threading import Lock
import uuid

import platform_api
import v08_native as n
import v08_shell as shell


class Guid(C.Structure):
    _fields_ = [("bytes", C.c_ubyte * 16)]

    @classmethod
    def named(cls, value):
        return cls.from_buffer_copy(uuid.UUID(value).bytes_le)


class AudioMeter:
    def __init__(self):
        self.ole = C.windll.ole32
        self.owns_com = n.bind(self.ole, "CoInitializeEx", C.c_long, n.P, n.D)(None, 2) >= 0
        self.pointer = None
        self.connect()

    def connect(self):
        enumerator, device, meter = n.P(), n.P(), n.P()
        create = n.bind(self.ole, "CoCreateInstance", C.c_long, n.P, n.P, n.D, n.P, C.POINTER(n.P))
        clsid = Guid.named("bcde0395-e52f-467c-8e3d-c4579291692e")
        interface = Guid.named("a95664d2-9614-4f35-a746-de8db63617e6")
        meter_id = Guid.named("c02216f6-8c67-4b5b-9d00-d008e73e0064")
        try:
            if create(C.byref(clsid), None, 1, C.byref(interface), C.byref(enumerator)) != 0:
                return
            get_default = n.com_call(enumerator, 4, C.c_long, n.I, n.I, C.POINTER(n.P))
            if get_default(enumerator, 0, 1, C.byref(device)) != 0:
                return
            activate = n.com_call(device, 3, C.c_long, n.P, n.D, n.P, C.POINTER(n.P))
            if activate(device, C.byref(meter_id), 23, None, C.byref(meter)) == 0:
                self.pointer = meter
        finally:
            for pointer in (device, enumerator):
                if pointer:
                    n.com_call(pointer, 2, n.U)(pointer)

    def peak(self):
        if not self.pointer:
            return None
        level = C.c_float()
        read = n.com_call(self.pointer, 3, C.c_long, C.POINTER(C.c_float))
        return level.value if read(self.pointer, C.byref(level)) == 0 else None

    def close(self):
        if self.pointer:
            n.com_call(self.pointer, 2, n.U)(self.pointer)
            self.pointer = None
        if self.owns_com:
            self.ole.CoUninitialize()
            self.owns_com = False


class CounterValue(C.Structure):
    _fields_ = [("status", n.D), ("number", C.c_double)]


class CounterItem(C.Structure):
    _fields_ = [("name", W.LPCWSTR), ("value", CounterValue)]


class Gpu:
    def __init__(self):
        self.query, self.counter = n.P(), n.P()
        pdh = C.windll.pdh
        self.collect = n.bind(pdh, "PdhCollectQueryData", n.D, n.P)
        self.close_query = n.bind(pdh, "PdhCloseQuery", n.D, n.P)
        self.read_array = n.bind(pdh, "PdhGetFormattedCounterArrayW", n.D, n.P, n.D,
                                 C.POINTER(n.D), C.POINTER(n.D), n.P)
        op = n.bind(pdh, "PdhOpenQueryW", n.D, W.LPCWSTR, C.c_size_t, C.POINTER(n.P))
        add = n.bind(pdh, "PdhAddEnglishCounterW", n.D, n.P, W.LPCWSTR, C.c_size_t, C.POINTER(n.P))
        if op(None, 0, C.byref(self.query)) == 0:
            if add(self.query, r"\GPU Engine(*)\Utilization Percentage", 0, C.byref(self.counter)) == 0:
                self.collect(self.query)

    def read(self):
        if not self.counter or self.collect(self.query):
            return None
        size, count = n.D(), n.D()
        self.read_array(self.counter, 0x200, C.byref(size), C.byref(count), None)
        if not size.value or size.value > 8000000:
            return None
        buffer = C.create_string_buffer(size.value)
        if self.read_array(self.counter, 0x200, C.byref(size), C.byref(count), buffer):
            return None
        values = C.cast(buffer, C.POINTER(CounterItem))
        engines = {}
        for i in range(count.value):
            value = values[i]
            if value.name and value.value.status in (0, 1):
                engine = value.name.partition("_luid_")[2] or value.name
                engines[engine] = engines.get(engine, 0) + value.value.number
        return round(max(0, min(100, max(engines.values())))) if engines else None

    def close(self):
        if self.query:
            self.close_query(self.query)


class Telemetry:
    def __init__(self):
        self.lock = Lock()
        self.metrics = platform_api.Metrics()
        self.gpu = Gpu()

    def sample(self):
        with self.lock:
            return (*self.metrics.read(), self.gpu.read(), *shell.power_status(), shell.network_connected())

    def close(self):
        with self.lock:
            self.gpu.close()
