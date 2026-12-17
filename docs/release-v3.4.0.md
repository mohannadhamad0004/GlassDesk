# GlassDesk 3.4.0

## Install or update on Windows x64

Download **GlassDesk-v3.4.0-portable.zip** from the release assets. Exit the previous copy from the tray, extract the entire ZIP into a new folder and open **GlassDesk.exe**. GlassDesk reuses your existing profile. Keep the old folder until you have checked your setup.

For automatic startup, open Settings in the new copy and enable launch at Windows sign-in. Keep that folder in place. To change the installation location later, update the sign-in setting from the new location.

## GlassDesk Studio

Open **GlassDesk Studio** from the tray and select **Glass**. Choose the dock and island finishes independently, tune refraction, frost, edge width, highlights and transparency, then select **Apply glass**.

- **Liquid** refracts the wallpaper over the live Windows backdrop.
- **Silk** adds colored reflections using the bundled Studio scene. Your wallpaper stays unchanged.
- **Economy** disables the GPU effects. Adaptive reduces them on battery. Solid mode and high contrast retain a readable fallback.

The Direct3D 11 effects keep icons and text on a separate layer. The Studio sample uses a generated scene. The effect does not capture or refract other windows' contents.

Studio also includes workspace tools, timers, clipboard and file utilities, stack previews, and optional settings history.

## Use the whole screen

Choose **GlassDesk Only** to hide the Windows taskbar while GlassDesk is active. Under **Dock & Island**, turn on **Windows go behind the dock** for full-size maximized windows. Use the on-demand dock with always-on-top enabled to bring it over your apps. The default shortcut is **Ctrl + Alt + G**. Tapping the Windows key is optional.

This release fixes Explorer edge reveal and work-area sizing, keeps glass settings responsive after battery updates and improves Settings maximization. Exit GlassDesk normally to restore the Windows taskbar. If recovery is needed, run **Restore-GlassDesk-Taskbar.cmd** from the extracted folder.

## Choose a dock and island

Go to **Settings > Dock & Island > Personalize**. Select each design independently and see the combination in the live preview. Existing profiles start with Classic on both surfaces.

- **Classic** keeps the familiar layout.
- **Studio** uses a single glass surface, full-size icons, a larger clock and short lines under running apps. Only the hovered app gets a highlight. Studio transparency controls the tint separately from the island. The dock uses the configured thickness in GlassDesk Only mode, subject to the space needed for icons and the clock. The compact player shows larger artwork and playback progress when the track has a known duration.
- **Focus** leaves extra space around apps and shows the track title or clock on one line.

Use **Running apps** to choose Auto, Dot, Line or Off. Design changes keep your pins, key bindings, dock edge and expanded player. For a compact layout, try a Studio dock with 39 px icons, 8 px spacing, 56 px thickness and 60% transparency. Pair it with a Focus island.

## Volume and brightness

Volume keys and reported brightness changes can show GlassDesk even with the dock and island hidden. Use the separate switches under **Dock & Island > Dynamic Island**, choose whether to show percentages and set the duration from 700 to 4000 ms. The GlassDesk brightness slider has its own popup switch.

Windows and display drivers vary. Brightness requires a monitor that reports changes through WMI. GlassDesk dismisses recognized Explorer level bars only when showing its own brightness indicator. Some vendor overlays may still appear. No system service is disabled.

## Set the weather city once

Choose **Detect once** next to **Weather city** in normal mode. Windows location access is required. GlassDesk matches the reading locally against the bundled GeoNames city list and saves the city name and ID. The forecast uses city-center coordinates. Exact device coordinates are discarded. Enter a city manually to replace the selection or if detection is unavailable.

City data is derived from [GeoNames](https://www.geonames.org/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [data notice](../src/settings_qt/GeoNames.txt).

## Other changes

- Refresh window titles in menus without repainting unchanged dock icons.
- Avoid reapplying the settings backdrop when its tone has stayed the same.
- Improve Quick setup previews, media and level controls, and startup checks on a new installation.
