# GlassDesk backlog

Plan: one or two orchestration sessions at the start of next week. Mohannad adds daily UX notes during the week.

Feedback from Mohannad's daily use of v3.0.1, plus the items left open by session v3.
Priority: P1 = fix first, P2 = next features, P3 = later.

## P1: island and quick toggles (from daily use)
| ID | Item | Done when |
|---|---|---|
| ISL-H | **The island is the #1 daily annoyance.** It stays on top of everything, even over YouTube, a fullscreen video or an open PDF/book | The island **auto-hides like the dock** and only appears when you hover at its edge (or on volume keys and notifications). It never covers fullscreen apps, videos or reading. On hover it expands into a control centre: Wi-Fi, Bluetooth, system Dark/Light, plus **today's temperature (°C)**. Hide delay and trigger are configurable |
| TOG-1 | **Quick toggles must really control the system**: Wi-Fi on/off, Bluetooth on/off, and **system Dark/Light mode** (Windows apps + system theme, not only GlassDesk), plus Night light and Do Not Disturb | Each toggle changes the real Windows state in ≤ 1 s and reflects changes made elsewhere (from Windows Settings) within 2 s. Any toggle Windows won't allow directly opens the exact Windows page and says so. Tested on a real laptop, not in a sandbox |
| BT-1 | **Bluetooth devices panel**: list paired devices (icon, battery where available), connect/disconnect on click, "Pair new device" opens Windows Bluetooth settings, island popup on connect/disconnect | Connect and disconnect real headphones from the panel, and the popup appears |
| WIFI-1 | **Wi-Fi networks panel**: list nearby networks with signal strength, connect to known networks, open Windows for new passwords | Switch between two known networks from the panel |
| FLAW-1 | **The Windows volume flyout covers GlassDesk's volume popup.** Pressing a volume key shows both, and the Windows one appears in front | Only GlassDesk's popup is visible on volume and brightness keys: the Windows flyout is suppressed while GlassDesk runs (and restored on exit or crash), or GlassDesk's popup reliably sits above it. Tested with the real keys on a laptop |
| FLAW-2 | **The dock doesn't sit flush at the bottom edge.** It floats roughly 1 inch or less above the bottom, but it sits correctly at the top | With "Dock edge = Bottom" the dock keeps the same small inset from the bottom as it does from the top. Check whether the old taskbar's reserved work area, the auto-hide strip or the shadow gutter is being added. Verified at 100/150/175% and in "GlassDesk only" and "Windows default" modes |
| DOCK-TXT | **The clock and date text on the dock looks foggy/blurry** (screenshot 5 Dec: "3:50 PM / 05 DEC") | Text as crisp as Windows' own taskbar clock at every scale: no soft shadow blur, no grey wash. Stronger weight/contrast while keeping the depth recipe. 400% crops compared with the native clock |
| STACK-UI | **App stacks work, but the display needs redesigning.** Opening a stack should fan its apps out in an **arc (half-circle) or V shape**, each app shown with its own logo, like the ChatGPT mockup | Fan or arc layout with full-size crisp logos and labels, a smooth open/close in 120–180 ms, click to launch, Esc or click outside to close. Choice of arc / V / grid in Settings |
| PWR-1 | **Power controls on the dock**: shutdown, restart, sleep (plus lock and sign out) | A power button on the dock opens a small glass menu with Lock, Sleep, Restart, Shut down and Sign out. Shut down and Restart ask for confirmation (or have a short undo countdown). Uses the real Windows actions and respects unsaved-work prompts. Optional in Settings |

## P2: features
| ID | Item |
|---|---|
| D3 | (idea, lower priority) Folder stacks: pin a folder (e.g. Downloads) to the dock; its newest files fan out as a fan, grid or list; click to open, drag out to use |
| F5 | Clipboard history in the island |
| F8 | Next calendar events in the island |
| F12 | Shareable themes (export/import) |
| F13 | Extra widgets: weather, notes, timer |
| F14 | Spring physics animations |
| F15 | Multi-monitor |

## P3: open technical items from session v3
- C5: the volume bar is 2–7 ms late on a second quick press during the animation.
- C11: Qt/QML warning messages (QObject disconnect, QML Connections) make 5 strict tests fail in sandboxes.
- Search memory ~182 MiB after use (PowerShell indexer). Replace it with a native indexer like PERF-1 did for media.
- Sharpness rework (old criteria 2 and 6: icon/text crispness vs native Windows).
- Repo size: move `docs/qa` evidence out of git history (the push was 223 MB).
