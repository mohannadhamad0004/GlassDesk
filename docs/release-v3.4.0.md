# GlassDesk 3.4.0 release candidate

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

## Test the portable build

Exit all running GlassDesk copies from their tray menus. Extract the entire archive into its own folder and run GlassDesk.exe. The app reuses your existing profile. Back up that profile before trying a review build if you want to restore the exact old settings. Keep your previous installation in its own folder for rollback.

Before release, try both physical keys with the dock and island hidden, check a full-screen app and test the display scales you use. Verify the chosen designs and weather city survive a restart. To switch back, exit the review build and start the previous copy.
