# Contract: system volume and brightness (v3 I1 implements; I3 imports read-only). Orchestrator-owned

## `src/system_levels.py` (owned by I1, B-Island lane)
```python
def volume() -> tuple[float, bool]            # (0..1 scalar of the default render endpoint, muted)
def set_volume(level: float) -> None
def set_muted(muted: bool) -> None
def brightness() -> float | None              # 0..1 of the primary internal display; None if unsupported (external monitors / desktops)
def set_brightness(level: float) -> bool       # False if unsupported
def subscribe(callback) -> callable            # callback(kind: "volume"|"brightness", level: float, muted: bool|None)
                                               # delivered on the Tk thread via the BUG-1 UI queue; returns unsubscribe
```
- Volume: Core Audio `IAudioEndpointVolume` (+ `IAudioEndpointVolumeCallback` for change events, including volume keys and other apps). Follow default-device changes (`IMMNotificationClient`).
- Brightness: WMI `root\wmi` `WmiMonitorBrightness` / `WmiMonitorBrightnessMethods`, with change events from `WmiMonitorBrightnessEvent`. No polling loop faster than 1 s, and none at all if events work.
- No Tk calls from COM/WMI threads.
