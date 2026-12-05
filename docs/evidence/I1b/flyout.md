# I1b level popups and the Windows flyout

Physical volume keys continue to invoke the Windows volume flyout on systems that show it. GlassDesk listens for Core Audio endpoint changes and shows its own island panel alongside the Windows indicator. The Windows shell controls its indicator's placement and duration. Microsoft documents the hardware volume and brightness indicators. [Windows Insider Blog](https://blogs.windows.com/windows-insider/2022/01/12/announcing-windows-11-insider-preview-build-22533/)

## Builder evidence

| Check | Result |
| --- | --- |
| Simulated endpoint event to panel activation | 25 ms with a simulated desktop queue poll at 25 ms |
| Bar fill at default animation speed | Reaches the endpoint scalar by 120 ms after delivery |
| Inactivity | Returns to the previous panel 1,500 ms after the last valid event. Further valid events restart the timer. |
| Unsupported brightness | A `None` reading neither opens the popup nor extends its timeout. |
| Mute | The mute glyph reflects the flag. The fill keeps the underlying endpoint scalar, which Windows retains while muted. |

The 30 PNGs cover zero, 45%, 100%, muted at 45%, and brightness at 60% in Light and Dark at 1×, 1.5×, and 2×. They use the production content renderer and the island's software glass tokens over transparency. The files show the glyphs, bar, and edge coverage. Live DWM Acrylic and placement require display QA.

The center row of every PNG has the expected accent fill width within two physical pixels. At 2×, both themes have 0, 197, 439, 197, and 263 full-accent pixels for the five states, respectively, on a 440-pixel track.

## Display QA pending

Use a physical volume key with GlassDesk running and the island enabled. Record the Windows build, the first visible island frame relative to the keypress, the native indicator's placement and visible duration, and any overlap. Repeat with closely spaced presses to time the island's return after the final press. On a supported internal display, repeat the onset and trailing timeout checks with brightness keys. Live flyout timing and overlap remain unmeasured in this builder session.
