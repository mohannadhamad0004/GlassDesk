# GlassDesk v1.1 for Windows x64

Extract the entire portable ZIP and open **GlassDesk.exe**. Keep the bundled runtime and source folders alongside the executable. Exit previous GlassDesk instances before starting v1.1. The release reads the same settings and pinned applications as v1.0. The portable runtime is unsigned and includes Python and Tcl/Tk.

## Appearance

Open Settings from the dock clock or tray menu. **Appearance** controls the color mode, tint, tint opacity, material, radius and motion. Acrylic and Blur use the Windows compositor. The blur kernel and outer Acrylic corner radius are chosen by Windows. Solid mode supports the full radius range. High contrast, safe mode and disabled Windows transparency select a solid fallback. The preview illustrates the selected material on a controlled gradient. Changes also apply to visible overlays.

**Dock & Island** controls dock thickness, icon size, spacing and additional dock transparency independently. Large icons are constrained by the available space within a thin dock. Native shell images use the 48-pixel base icon where available. An application, website or broken shortcut can supply a lower-resolution image or require a glyph fallback. **Review similar pins** lists entries sharing a resolved target, including matches against the built-in apps. Select individual entries to remove and confirm. Shortcuts pointing to one executable can have distinct arguments or profiles.

## Widgets

**Widget gallery** has individual visibility and size controls. Unlock the widgets to drag by their upper edge or resize from the lower-right corner. Reset positions returns the visible widgets to a compact column layout. Saved positions take precedence. Clock face, seconds, time format and calendar options are on the **Clock** page.

Music uses Windows media-session artwork and controls. Click the progress track to seek when the current player advertises position control. Performance displays a rolling history of CPU, GPU and RAM samples. Unsupported counters show a dash. Network shows the active route's connection type when Windows supplies one. Battery charge and charging status require hardware support.

## Recovery and removal

**Start-GlassDesk-v11-Safe.cmd** opens Settings with solid surfaces and taskbar management disabled. **Startup & Recovery → Reset appearance** resets the glass and dock dimensions after confirmation. **Search & Taskbar → Windows Default**, the **Ctrl+Alt+Shift+G** shortcut, or **Restore-GlassDesk-Taskbar.cmd** restores Windows taskbar management. See [the recovery guide](README-v09.md) for crash recovery.

To uninstall this portable build, disable startup in Settings if you enabled it, select Windows Default and exit GlassDesk. Remove the extracted release folder. The existing profile remains in %LOCALAPPDATA%\GlassDesk\settings-v09.json.
