# I3 quick toggles evidence

Right-click the island’s expand chevron to open Quick Toggles. Right-click the open panel or click its close button to return to media. The media body’s existing right-click action still opens notifications. The sliders preview the value while dragging and apply it on release.

## Read-only capability probe

Windows build 26300 with the pinned Windows Devices Radios projection available. The probe requested radio access, enumerated devices, checked that the theme registry key could be opened for writes, and read the level endpoints. Actual writes and Settings launches were exercised with fakes.

| Control | Route on this machine | Observed state or destination |
| --- | --- | --- |
| Wi-Fi | Direct via Windows Devices Radios, access allowed | On |
| Bluetooth | Direct via Windows Devices Radios, access allowed | Off |
| Do Not Disturb | Opens Settings | System → Notifications (`ms-settings:notifications`) |
| Dark mode | Direct via Windows personalization plus `ImmersiveColorSet` broadcast | On for both apps and system |
| Night light | Opens Settings | Display → Night light (`ms-settings:nightlight`) |
| Volume | Direct via the system levels module | 78%, unmuted |
| Brightness | Direct via the system levels module | 76%, internal display exposed |

Wi-Fi, Bluetooth and Dark mode also show **Opens Settings** when direct access is unavailable. Windows 10 uses Focus assist (`ms-settings:quiethours`) for the Do Not Disturb fallback. GlassDesk follows the Windows dark-mode switch when its appearance is set to System and Match wallpaper has no active appearance override.

## Off-screen visual evidence

Each image shows the panel over a light sample at left and a dark sample at right. The renders use the production panel painter and host software skin, with mocked control values. The lowest measured peak contrast for any text or icon was **5.94:1** across the 12 rendered views. The inherited theme used 55% tint in three combinations and 79% for dark mode over the light sample. That adaptive case exceeds the 65% design target for this backdrop.

| Mode | 1× | 1.5× | 2× |
| --- | --- | --- | --- |
| Light | [PNG](light-1x.png) | [PNG](light-1p5x.png) | [PNG](light-2x.png) |
| Dark | [PNG](dark-1x.png) | [PNG](dark-1p5x.png) | [PNG](dark-2x.png) |

QA still needs to confirm live Acrylic, right-click and slider gestures on the island, that real Windows switches apply and reflect external changes, and that the two Settings shortcuts land on the intended pages.
