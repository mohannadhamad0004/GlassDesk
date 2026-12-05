# GlassDesk v3 batch 2 live QA

Product commit `1e839b3913bcec33cc47faba26a261bb886c0df3`. Windows primary display at 1920 × 1080. All interactions used temporary QA profiles and product windows. The harness used painted control callbacks, dock hit coordinates, and the Windows Shell data object as described below.

## C6 · Island notch and pill · PASS

The notch card started at the work-area top in all four conditions. Both bottom corners had graded edges in the 400% crops and the live composition clip matched the design radius of 18 DIPs. Saving the pill style rebuilt the clip and moved the card down on the same HWND and PID in all four runs.

| Condition | Window DPI | Render scale | Notch gap | Bottom radius | Pill gap | Evidence |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Windows 100% | 96 | 1× | 0 px | 18 px | 12 px | [Notch](100-notch.png) · [Left](100-left-400.png) · [Right](100-right-400.png) · [Pill](100-pill.png) |
| Windows 150% | 144 | 1.5× | 0 px | 27 px | 18 px | [Notch](150-notch.png) · [Left](150-left-400.png) · [Right](150-right-400.png) · [Pill](150-pill.png) |
| Windows 175% | 168 | 1.75× | 0 px | 31.5 px | 21 px | [Notch](175-notch.png) · [Left](175-left-400.png) · [Right](175-right-400.png) · [Pill](175-pill.png) |
| App 2× at Windows 100% | 96 | 2× | 0 px | 36 px | 24 px | [Notch](app2x-notch.png) · [Left](app2x-left-400.png) · [Right](app2x-right-400.png) · [Pill](app2x-pill.png) |

[Native geometry and clip readings](shape.json)

## C7 · Quick toggles · FAIL

The island's context handler opened Quick toggles. The painted states matched the native radio and theme readbacks. Each changed toggle was restored before starting the next one. Both sliders moved the actual Windows level to 50%. The brightness WMI call applied the requested level, but the application logged `NULL pointer access` while processing its return value. The same exception occurred when setting brightness back to 76%. An independent WMI read confirmed both level changes.

| Control | Before | Changed | After |
| --- | --- | --- | --- |
| Wi-Fi | On | Off | On |
| Bluetooth | Off | On | Off |
| Dark mode | On | Off | On |
| Volume | 78%, unmuted | 50% | 78%, unmuted |
| Brightness | 76% | 50% | 76% |

Do Not Disturb and Night light displayed **Opens Settings**. The painted actions passed `ms-settings:notifications` and `ms-settings:nightlight` respectively to the Shell launcher. The probe intercepted those calls because the user's Settings window was minimized and its current page could not be read. Actual page navigation remains unverified. The initial QA environment lacked the declared WinRT Radios dependency. Installing the pinned wheel into a temporary dependency directory enabled the live radio test.

[Panel](toggles.png) · [Native state and route readings](live.json)

## C8 · Shelf drop-in · FAIL

The registered island target accepted two real Windows Shell file references through its OLE callbacks and returned link effect `4` on enter and drop. Both tiles pointed to the original paths. Both 27-byte source files kept their original file IDs and SHA-256 hashes, and the QA profile contained only its settings, runtime record, and shelf metadata. A fresh process loaded both tiles from the same profile. Invoking **Clear shelf** left zero tiles and an empty store. The physical Explorer drag gesture remains unverified.

[Drop](shelf-drop.png) · [Restart](shelf-restart.png) · [Clear](shelf-cleared.png) · [Paths, file IDs, hashes and process readings](live.json)

## C9 · Dock stacks · FAIL

The dock's down, move and up handlers created a two-pin stack from a drop onto the centre of a pin. The rename action saved **QA stack**, and the member reorder swapped both entries. Clicking the launched member's painted action ran a temporary script and produced its marker file. Delete left zero stacks and restored both pins.

The fan configured a 180 ms duration. A separate capture thread recorded screen frames while the probe pumped the UI thread and checked completion. The first trial observed 187.9 ms open and 189.8 ms close. The full-width repeat observed 189.0 ms open and 192.5 ms close, with 16 open and 17 close captures. Both completion readings exceeded 180 ms on this host. The readings include dispatch and observation latency.

[Open frame at 98.6 ms](fan-open-05.png) · [Open frame at 209.2 ms](fan-open-12.png) · [Close frame at 71.0 ms](fan-close-04.png) · [Close frame at 214.8 ms](fan-close-13.png) · [Frame timestamps](live.json)

## V10 and V11 · Contrast detector · PASS

Full-colour app and file Shell icons are excluded from the C1 detector. A regression test verifies both sides of the 3:1 chart threshold and confirms that text and Fluent glyphs still require 4.5:1. The 53 focused QA harness tests passed. The live C1 matrix was outside this batch.

## Desktop restoration · PASS

| Setting | Before | After |
| --- | --- | --- |
| Windows scale | 100% | 100% |
| Wallpaper | Spotlight mode 3, `134407124651180311.jpg` | Spotlight mode 3, same image |
| Wi-Fi / Bluetooth | On / Off | On / Off |
| Apps / system light-theme values | 0 / 0 | 0 / 0 |
| Volume / mute | 78% / unmuted | 78% / unmuted |
| Brightness | 76% | 76% |
| User GlassDesk PID 26964 | Started 12:55:28 Asia/Hebron | Same PID and start time |

Do Not Disturb and Night light settings were left as found. Wallpaper mode and image were read before and after. The neutral capture backdrop used a temporary overlay window.
