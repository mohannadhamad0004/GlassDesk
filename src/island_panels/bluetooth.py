"""Paired Bluetooth devices and confirmed connection notifications."""
from functools import partial
from time import monotonic

from island_host import Panel
import system_controls
from v08_dock import content_ink, token_color
from v08_shell import Worker


PAGE = 5
WIDTH = 428


class ConnectionNotice(Panel):
    id, priority, transient = "bluetooth-notice", 15, True
    text = ""

    def size(self, scale):
        return WIDTH, 56

    def paint(self, host, canvas):
        ink = content_ink(host.desktop, "icon")
        canvas.icon(0xE702, 16, 18, 20, ink)
        canvas.text(48, 16, WIDTH - 64, 24, self.text, 14, token_color(ink)[0], 600)


def create(host):
    notice = ConnectionNotice()
    host.register(notice)
    return BluetoothPanel(host, notice)


class BluetoothPanel(Panel):
    id, priority, quick_link = "bluetooth", 11, "Bluetooth devices"

    def __init__(self, host, notice):
        self.host, self.notice = host, notice
        self.worker = None
        self.devices = []
        self.previous = None
        self.page = 0
        self.message = "Checking paired devices…"
        self.pending = {}
        self.scanning = self.closed = False
        self.timer = host.root.after(1500, self.refresh)

    def refresh(self):
        if self.timer is not None:
            self.host.root.after_cancel(self.timer)
            self.timer = None
        if self.scanning or self.closed:
            return
        if self.worker is None:
            self.worker = Worker(self.host.root)
        self.scanning = True
        self.worker.submit(system_controls.paired_devices, self.received)

    def received(self, devices):
        self.scanning = False
        if isinstance(devices, Exception):
            self.message = "Bluetooth devices are unavailable. Open Windows Settings."
        else:
            self.devices = devices
            self.page = min(self.page, max(0, (len(devices) - 1) // PAGE))
            self.message = "" if devices else "No paired devices"
            current = {d.id: d for d in devices}
            if self.previous is not None:
                for key in self.previous.keys() | current.keys():
                    old, new = self.previous.get(key), current.get(key)
                    if bool(old and old.connected) != bool(new and new.connected):
                        device = new or old
                        state = "connected" if new and new.connected else "disconnected"
                        self.notice.text = f"{device.name} {state}"
                        self.host.show(self.notice.id)
            self.previous = current
            for key, (desired, until) in tuple(self.pending.items()):
                if key in current and current[key].connected == desired:
                    self.pending.pop(key)
                elif monotonic() >= until:
                    self.pending.pop(key)
                    self.message = "The device did not change connection state."
        if self.host.current() == self.id:
            self.host.request_redraw()
        self.timer = self.host.root.after(1200 if self.pending or self.host.current() == self.id else 4000,
                                          self.refresh)

    def on_show(self, host):
        self.refresh()

    def toggle(self, device):
        if device.id in self.pending:
            return
        self.pending[device.id] = (not device.connected, monotonic() + 10)
        self.host.request_redraw()
        self.worker.submit(partial(system_controls.set_device_connected, device, not device.connected),
                           partial(self.requested, device))

    def requested(self, device, result):
        if result is not True:
            self.pending.pop(device.id, None)
            self.message = "Use Windows Bluetooth settings for this device."
            self.open_settings()
        self.refresh()

    def open_settings(self):
        try:
            system_controls.open_settings("bluetooth")
        except OSError:
            self.message = "Could not open Windows Bluetooth settings."
        self.host.request_redraw()

    def turn(self):
        self.page = (self.page + 1) % max(1, (len(self.devices) + PAGE - 1) // PAGE)
        self.host.request_redraw()

    def size(self, scale):
        return WIDTH, 124 + 40 * min(PAGE, len(self.devices))

    def paint(self, host, canvas):
        ink = content_ink(host.desktop, "icon")
        text = token_color(content_ink(host.desktop, "text_primary"))[0]
        button = partial(host.desktop.button, canvas)
        canvas.text(16, 16, 250, 26, "Bluetooth devices", 16, text, 600)
        button(WIDTH - 82, 12, 66, 30, "Back", partial(host.hide, self.id), host.surface)
        rows = self.devices[self.page * PAGE:(self.page + 1) * PAGE]
        for index, device in enumerate(rows):
            y = 46 + 40 * index
            canvas.icon(0xE702, 16, y + 8, 18, ink)
            battery = "" if device.battery is None else f" · {device.battery}%"
            canvas.text(44, y, 230, 36, device.name + battery, 13, text, 600)
            action = "Disconnect" if device.connected else "Connect"
            button(280, y, 132, 36, "Updating…" if device.id in self.pending else action,
                   partial(self.toggle, device), host.surface, key=device.id)
        y = 48 + 40 * min(PAGE, len(self.devices))
        canvas.text(16, y, WIDTH - 32, 22, self.message, 12, text)
        button(16, y + 28, 160, 32, "Pair new device", self.open_settings, host.surface)
        if len(self.devices) > PAGE:
            button(WIDTH - 130, y + 28, 114, 32, "Next page", self.turn, host.surface)

    def close(self):
        self.closed = True
        if self.timer is not None:
            self.host.root.after_cancel(self.timer)
        if self.worker is not None:
            self.worker.close()
