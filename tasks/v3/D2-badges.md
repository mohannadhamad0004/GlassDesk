# D2: Notification badges + running dot (B-Dock+Settings lane, criterion 10)

**Time box:** 1h. **Branch:** `agent/v3-d2-badges`. **Start after:** D1 merged.

## Contract
`contracts/dock_items.md` (`register_decorator`, `DockItem.badge`/`running`).

## Owns
`src/dock_badges.py` (new), `src/dock_items.py` + `src/desktop_dock.py` (**only** `load_extensions()` per `contracts/dock_items.md` 'Extension loading', and its single startup call; added 15:01), `tests/test_dock_badges.py` (new), `requirements.txt` (**only** add `winrt-Windows.UI.Notifications.Management`, `winrt-Windows.UI.Notifications`, `winrt-Windows.ApplicationModel`, pinned `==4!10.0.28000.2957` like the other winrt pins; added 15:17)

## Do
A decorator that sets `running` (a top-level window whose process/AUMID matches the pin) and `badge`: the unread count per app from what Windows exposes to an **unpackaged** app: the taskbar button UI Automation names/HelpText (badge/notification text, e.g. '… - 3 new notifications'), parsed per app. `UserNotificationListener` needs package identity + the `userNotificationListener` capability (V13): keep it as an optional source that's used only if the process has package identity. Map AUMID ↔ pin path. Update on `NotificationChanged` events (no polling), and call `items_changed()`.

## Done when
- [ ] Tests with a fake listener: counts per app, removal, access denied, running mapping
- [ ] `docs/evidence/D2/apps.md`: which apps show real counts on this machine (try Mail/Outlook, Teams, a browser PWA, WhatsApp/Telegram if installed)
- [ ] `tasks/v3/README.md` §6 (merge integration, full suite, regression test, scope check).


