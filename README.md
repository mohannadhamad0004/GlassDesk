# GlassDesk 3.5.1

[Download the Windows x64 portable release](https://github.com/mohannadhamad0004/GlassDesk/releases/tag/v3.5.1) or read the [update instructions](docs/release-v3.5.1.md).

In on-demand mode with **Edge and alerts**, tap **Windows** and hover at the top center to open the Island over a PDF or maximized app. Click outside GlassDesk to dismiss it.

## Legacy guide for GlassDesk 0.7 — Independent Panel

For the v0.8 portable build, installation instructions, and Windows validation, see [README-v08.md](README-v08.md). The rest of this guide covers v0.7.

Free, local, reversible Windows desktop overlay. Python 3.10+ with Tcl/Tk; no extra Python packages or administrator access. Close the previous GlassDesk version, extract the ZIP and double-click `Start-GlassDesk.cmd`. Do not run two versions together.

## What's new
- The control panel has one Hide button, which withdraws the complete panel without leaving a floating header or hiding the dock/calendar. Click the new GlassDesk dock icon to reopen it. There is no separate X or minimize button. The dock Hide button and global keyboard shortcut still hide the full overlay. If the dock is disabled, a mouse tab can reopen the hidden panel.
- The panel stays eight pixels above a bottom dock or below a top dock whenever screen space permits, using the actual dock bounds.
- On-demand mode defaults to hidden, leaving only a small GlassDesk mouse tab at the chosen screen edge. Tap the Windows key to summon or dismiss the dock, main panel and enabled clock widget. Click the tab to summon, dock Hide to dismiss, or use Ctrl+Alt+G. Escape dismisses when a panel has focus.
- The main panel follows the dock: below a top dock, above a bottom dock. The clock retains its separate side preference.
- The overlay dismisses when launching/switching to an app and when another process gains foreground focus in on-demand mode. Disable On-demand mode or Hide after opening an app in Settings to change these behaviors. Foreground restrictions and same-process window changes may affect automatic dismissal.
- The bare Windows key handler is experimental. It defers a standalone Win press until release, replaying Win-down if another keyboard key is pressed. Ordinary Windows shortcuts are intended to work, but have not been verified on Windows and might be affected. No keystrokes are stored, logged or transmitted. The hook is session-only. Disable Windows key tap in Settings or close GlassDesk and run `Start-GlassDesk-Safe.cmd` if normal shortcuts are affected. The safe launcher leaves the Windows key alone; Ctrl+Alt+G and the mouse still work. The Windows Start menu remains available via its mouse button or Ctrl+Esc.
- Pin app searches traditional Start menu/Desktop shortcuts and the Windows Start app catalog (Get-StartApps), including installed Microsoft Store apps such as Spotify and Snipping Tool when available. Launch packaged apps via their shell AppsFolder IDs. Native icons are attempted, with a letter icon fallback. Running-window matching for packaged apps remains limited; clicking may launch instead of focus.
- Pin website / Store link accepts HTTP(S) pages and supported ms-windows-store listing/search URIs. This can pin a web app or a Store page for an app not installed; it does not install or run missing software. Use Browse for an EXE, LNK, or URL shortcut.
- Existing pins, theme, dock position, clock settings and v0.5/v0.6 opacity are retained in %LOCALAPPDATA%\GlassDesk\settings.json. New visibility preferences are persisted. Native Acrylic remains disabled to avoid the rendering glitches seen in v0.4.

## Safety and recovery
No registry editing, Explorer replacement or permanent Windows hotkey changes. Optional native taskbar auto-hide is session-only and restored on normal exit. If force-terminated, use Restore-Taskbar-Settings.cmd and manually reset auto-hide if necessary. Primary monitor only. Close GlassDesk via Setup > Exit GlassDesk or the expanded panel Exit button.

## Tests
`py -3 -m unittest discover -s tests -v` on Windows, or `xvfb-run -a python -m unittest discover -s tests -v` on Linux. 28 automated tests passed on Linux/Xvfb. The hotkey state machine, Store catalog JSON, launcher dispatch, and window focus changes are simulated or mocked. Real Windows key/chord behavior, shell app discovery/launch, native icons and focus behavior require Windows testing. See CODEX-HANDOFF.md.
