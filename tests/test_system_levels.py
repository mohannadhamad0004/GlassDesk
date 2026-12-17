"""System-level contract tests that never write to the real machine."""

from contextlib import contextmanager, nullcontext
import ctypes as C
from pathlib import Path
from queue import Queue, SimpleQueue
import sys
from threading import Event, Thread, get_ident
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import system_levels as levels
import theme


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(
            levels, _com=nullcontext, _audio_devices=lambda: nullcontext("devices")))

    def test_registered_media_keys_adjust_endpoint_and_unmute_without_shell(self):
        from contextlib import nullcontext
        with patch.multiple(levels, _com=nullcontext, _audio_devices=lambda: nullcontext("device"),
                            _endpoint=lambda _: nullcontext("endpoint")), \
                patch.object(levels, "_read_volume", return_value=(.99, True)), \
                patch.object(levels, "_invoke") as write:
            levels._adjust_volume_key(0xAF)
            self.assertEqual([(c.args[1], c.args[3]) for c in write.call_args_list], [(14, False), (7, 1)])
            write.reset_mock()
            levels._adjust_volume_key(0xAD)
            self.assertEqual([(c.args[1], c.args[3]) for c in write.call_args_list], [(14, False)])

    def test_volume_and_mute_round_trip(self):
        endpoint = {"volume": 0.5, "muted": False}

        def invoke(target, slot, types, value, *_args):
            self.assertIs(target, endpoint)
            if slot == 7:
                self.assertEqual(types[0], C.c_float)
                target["volume"] = value
            elif slot == 9:
                C.cast(value, types[0])[0] = target["volume"]
            elif slot == 14:
                target["muted"] = value
            elif slot == 15:
                C.cast(value, types[0])[0] = target["muted"]
            else:
                self.fail(f"unexpected endpoint method {slot}")

        with patch.multiple(levels, _endpoint=lambda _: nullcontext(endpoint), _invoke=invoke):
            self.assertEqual(levels.volume(), (0.5, False))
            levels.set_volume(0.25)
            levels.set_muted(True)
            self.assertEqual(levels.volume(), (0.25, True))
            levels.set_volume(2)
            self.assertEqual(levels.volume(), (1.0, True))
            levels.set_muted(False)
            self.assertEqual(levels.volume(), (1.0, False))

    def test_default_device_rebinds_and_ignores_old_endpoint_notifications(self):
        ready, events = Queue(), Queue()
        removed = []
        jobs, stopped = SimpleQueue(), Event()
        endpoints = iter([("first", 0.25, False), ("second", 0.75, True)])
        default_changed = []

        def default_changes(_devices, callback):
            default_changed.append(callback)
            return nullcontext()

        @contextmanager
        def volume_changes(endpoint, callback):
            ready.put((endpoint[0], callback))
            try:
                yield
            finally:
                removed.append(endpoint[0])

        with patch.multiple(
            levels, _endpoint=lambda _: nullcontext(next(endpoints)),
            _default_changes=default_changes, _volume_changes=volume_changes,
            _read_volume=lambda endpoint: endpoint[1:],
        ):
            worker = Thread(target=levels._watch_audio,
                            args=(lambda *event: events.put(event), stopped, jobs))
            worker.start()
            try:
                name, first_callback = ready.get(timeout=2)
                self.assertEqual(name, "first")
                first_callback(0.5, False)
                self.assertEqual(events.get(timeout=2), ("volume", 0.5, False))
                default_changed[0]()
                name, second_callback = ready.get(timeout=2)
                self.assertEqual(name, "second")
                self.assertEqual(removed, ["first"])
                self.assertEqual(events.get(timeout=2), ("volume", 0.75, True))
                first_callback(0.1, True)
                second_callback(0.8, False)
                self.assertEqual(events.get(timeout=2), ("volume", 0.8, False))
            finally:
                stopped.set()
                jobs.put(None)
                worker.join(timeout=2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(removed, ["first", "second"])

    def test_native_default_callback_filters_capture_and_other_roles(self):
        changed = Mock()
        with patch.object(levels, "_invoke"):
            with levels._default_changes("devices", changed):
                listener = next(iter(levels._Callback._live))
                native_default = listener.functions[6]
                native_default(listener.pointer, 1, levels._multimedia, "capture")
                native_default(listener.pointer, levels._render, 2, "communications")
                changed.assert_not_called()
                native_default(listener.pointer, levels._render, levels._multimedia, None)
                changed.assert_called_once_with()
        self.assertFalse(levels._Callback._live)


class BrightnessTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(
            levels, _com=nullcontext, _wmi=lambda: nullcontext("wmi")))

    def test_external_only_is_unsupported(self):
        with (patch.object(levels, "_wmi_rows", return_value=[("external", 10)]) as rows,
              patch.object(levels, "_write_brightness") as write):
            self.assertIsNone(levels.brightness())
            self.assertFalse(levels.set_brightness(0.5))
        self.assertEqual(rows.call_count, 2)
        write.assert_not_called()

    def test_primary_internal_brightness_round_trip(self):
        monitors = {"external_0": 95, "first_0": 20, "primary_0": 50}

        def rows(_service, query, *_properties):
            if "WmiMonitorConnectionParams" in query:
                return [("external_0", 10), ("first_0", 11), ("primary_0", -2147483648)]
            if "WmiMonitorBrightnessMethods" in query:
                return [(name, name + " path") for name in monitors]
            return list(monitors.items())

        def write(service, path, percent):
            self.assertEqual(service, "wmi")
            self.assertEqual(path, "primary_0 path")
            monitors["primary_0"] = percent
            return True

        with patch.multiple(levels, _wmi_rows=rows, _write_brightness=write,
                            _primary_monitor=lambda: "primary"):
            self.assertEqual(levels.brightness(), 0.5)
            self.assertTrue(levels.set_brightness(0.764))
            self.assertEqual(levels.brightness(), 0.76)
            self.assertEqual(monitors["first_0"], 20)

    def test_set_brightness_handles_wmi_method_status_and_optional_output(self):
        for hresult, return_value, expected in (
            (0, None, True),
            (0, 0, True),
            (0, 1, False),
            (-2147217407, None, False),  # WBEM_E_FAILED
        ):
            with self.subTest(hresult=hresult, return_value=return_value):
                def exec_method(_path, _name, _flags, _context, _params, output, _call):
                    if return_value is not None:
                        C.cast(output, levels._out)[0] = 1
                    return hresult

                def method(_interface, slot, *_types, **_kwargs):
                    return exec_method if slot == 24 else lambda *_args: 0

                with patch.multiple(
                    levels, _method=method, _active_monitor=Mock(return_value=("panel", 50)),
                    _wmi_rows=Mock(return_value=[("panel", "panel path")]),
                    _property=Mock(return_value=return_value),
                ):
                    self.assertIs(levels.set_brightness(0.51), expected)
                    if return_value is None:
                        levels._property.assert_not_called()
                    else:
                        result, name = levels._property.call_args.args
                        self.assertEqual(result.value, 1)
                        self.assertEqual(name, "ReturnValue")

    def test_brightness_watcher_waits_for_events_and_filters_other_monitors(self):
        stop = Mock()
        stop.is_set.side_effect = [False, False, False, True]
        results = iter([(levels._WBEM_TIMED_OUT, 0), (0, 1), (0, 1)])
        properties = iter([True, "external", True, "panel", 76])
        emit = Mock()
        with patch.multiple(
            levels, _wmi_query=Mock(return_value=nullcontext("events")),
            _wmi_next=Mock(side_effect=results), _property=Mock(side_effect=properties),
            _active_monitor=Mock(return_value=("panel", 50)),
        ):
            levels._watch_brightness(emit, stop)
            levels._wmi_query.assert_called_once_with(
                "wmi", "SELECT * FROM WmiMonitorBrightnessEvent", events=True)
            self.assertEqual(levels._active_monitor.call_count, 3)
        emit.assert_called_once_with("brightness", 0.76, None)
        stop.wait.assert_not_called()

    def test_brightness_fallback_waits_one_second_between_reads(self):
        stop = Mock()
        stop.wait.side_effect = [False, False, True]
        emit = Mock()
        with patch.multiple(
            levels, _wmi_query=Mock(side_effect=OSError("no brightness events")),
            _active_monitor=Mock(side_effect=[("panel", 50), ("panel", 50), ("panel", 76)]),
        ):
            levels._watch_brightness(emit, stop)
        emit.assert_called_once_with("brightness", 0.76, None)
        self.assertEqual([call.args for call in stop.wait.call_args_list], [(1,), (1,), (1,)])


class SubscriptionTests(unittest.TestCase):
    def test_worker_posts_to_tk_queue_and_unsubscribe_cancels_pending_delivery(self):
        actions = Queue()
        called = []
        keep_running = Event()

        def audio(emit, stopped, _jobs):
            emit("volume", 0.75, False)
            keep_running.wait(timeout=2)
            if not stopped.is_set():
                emit("volume", 0.8, True)

        with (patch.object(theme, "_actions", actions),
              patch.multiple(levels, _watch_audio=audio, _watch_brightness=Mock())):
            unsubscribe = levels.subscribe(lambda *event: called.append((get_ident(), event)))
            try:
                action, args = actions.get(timeout=2)
                self.assertFalse(called)
                action(*args)
                self.assertEqual(called, [(get_ident(), ("volume", 0.75, False))])
                keep_running.set()
                action, args = actions.get(timeout=2)
                unsubscribe()
                action(*args)
                self.assertEqual(len(called), 1)
            finally:
                unsubscribe()
                keep_running.set()


if __name__ == "__main__":
    unittest.main()
