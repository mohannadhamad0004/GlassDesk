# GlassDesk v3 batch 3 live QA

C7 and C8 ran on `abde94c`. C10 ran on the D2 integration merge `c6491a2`. The runs used isolated GlassDesk profiles on the live 1920 × 1080 Windows desktop at 100% scale.

| Gate | Result | Observed behavior |
| --- | --- | --- |
| C7 Do Not Disturb | **PASS** | **Opens Settings** brought **System › Notifications** to the foreground. Windows UI Automation exposed the Do not disturb switch. [Quick toggles](quick-toggles.png) · [Windows controls](dnd-settings.png) |
| C7 Night light | **PASS** | **Opens Settings** brought **System › Display › Night light** to the foreground. Windows UI Automation exposed the Strength slider. [Windows controls](night-settings.png) |
| C8 Explorer → shelf | **PASS** | One native `SendInput` drag carried both selected files. Two tiles appeared with the exact original paths. Both source file IDs and hashes matched, and the isolated profile contained settings, logs and shelf metadata only. [Explorer selection](explorer-selection.png) · [Shelf tiles](shelf-after-drop.png) |
| C8 shelf → Explorer | **PASS** | Explorer copied `qa-alpha.txt` into the destination. It produced a new file ID with the same 28 bytes and SHA-256. The original remained in the source folder. [Destination](explorer-copy.png) |
| C8 shelf → Chromium | **PASS** | The local `<input type="file">` showed `qa-alpha.txt`. Its change handler displayed 28 bytes. [Before](chromium-before.png) · [After](chromium-after.png) |
| C8 shelf → Microsoft Word | **PASS** | After closing the QA Word instance’s activation prompt, dropping `qa-beta.rtf` inserted **GlassDesk QA beta payload** into the scratch document. The scratch document was discarded. [Before](word-before.png) · [After](word-after.png) |
| C8 clear shelf | **PASS** | Clicking **Clear** removed both tiles and left an empty reference array. Both sources retained their original file IDs and hashes through all three drag-out trials. [Empty shelf](shelf-cleared.png) |
| C10 notification counts | **PASS** | Windows returned 10 toast entries before and after. The dock matched the count for all four sampled app identities. [Counts](c10.json) |
| C10 running dots | **FAIL** | The QA pin’s dot was off → on → off with its window. The running Chrome executable pin had a dot, but the canonical Chrome Start-app pin lacked one throughout. [Window closed](dock-closed_initial.png) · [Window open](dock-opened.png) · [Window closed again](dock-closed_final.png) |

## C10 badge counts and Chrome running-dot defect

| Pinned app | Windows toast count | Dock badge |
| --- | ---: | --- |
| WhatsApp | 2 | 2 |
| New Outlook | 0 | Hidden |
| Microsoft Teams | 0 | Hidden |
| Google Chrome | 0 | Hidden |

The six pins in the dock captures are Outlook, WhatsApp, Teams, Chrome from Start, Chrome by executable path, and the QA window. `Get-StartApps` identified Google Chrome as `Chrome`. The existing Chrome window had a `chrome.exe` path and an empty AppUserModelID. The executable pin showed the running dot for that window and the Start-app pin did not. That false negative fails the running-dot requirement. Closing the QA window returned its screenshot to the original frame pixel for pixel. The probe read only app identities and aggregate notification counts.

## Desktop restoration

The QA instances and their Explorer, Chromium, Word and running-dot fixture windows closed. The original foreground window and pointer position were restored. Windows Settings was already open to Night light before QA. The same window returned to Night light afterward.

Before and after readings matched for 100% scale, the current wallpaper image, taskbar mode, dark theme, Wi-Fi on, Bluetooth off, volume 78% unmuted and brightness 76%. The DND and Night light checks matched all seven Windows settings fingerprints. The desktop used the Spotlight image `134407124651180311.jpg` with wallpaper mode already at 0. QA preserved that starting mode. The user's GlassDesk PID 26964 retained its original process start time.

[C7 and C8 readings](c7-c8.json) · [C10 readings](c10.json)

## Harness verification

The native drag helper checks both endpoint windows and cancels an active drag if the target becomes covered. A regression test verifies cancellation before mouse release. The geometry observer now forwards the badge painter’s font options.

`python -m unittest discover -s tests` passed all 345 tests with `85b2881` as the integration base.
