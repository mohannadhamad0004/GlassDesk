# D2 notification counts on Windows

The unpackaged GlassDesk decorator requested access and read a live snapshot through `UserNotificationListener.GetNotificationsAsync`. Windows returned `Allowed`. The snapshot contained 13 Windows toast records. The probe constructed dock pins for the identities below and read `DockItem.badge` after the production callback completed. The evidence records app identities and aggregate counts only. Notification Center counts can differ from unread items inside an app. [Windows notification listener](https://learn.microsoft.com/en-us/windows/apps/develop/notifications/app-notifications/notification-listener)

| App | Windows identity or discovery result | Live dock badge |
| --- | --- | --- |
| New Outlook | `Microsoft.OutlookForWindows_8wekyb3d8bbwe!Microsoft.OutlookforWindows` | 3 |
| Outlook (classic) | `Microsoft.Office.OUTLOOK.EXE.15` | Hidden, 0 matching toasts |
| Mail | No Mail entry in Start | Hidden, 0 matching toasts |
| Microsoft Teams | `MSTeams_8wekyb3d8bbwe!MSTeams` | Hidden, 0 matching toasts |
| Google Chrome | `Chrome` | Hidden, 0 matching toasts |
| Microsoft Edge | `MSEdge` | Hidden, 0 matching toasts |
| Browser PWA | No distinct known PWA source in the probe | Unverified |
| WhatsApp | `5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App` | 2 |
| Telegram | No Telegram entry in Start | Hidden, 0 matching toasts |

Two native snapshots completed 15.01 seconds apart and each contained 13 toasts. The isolated probe measured a 10.28 MiB increase in working set and a 2.09 MiB increase in private memory after loading the listener and reading both snapshots. On this unpackaged host, `NotificationChanged` failed with `0x80070490` (`Element not found`), so D2 refreshes periodically and on dock opens or hovers. An off-screen native HWND verified that a show event queues a refresh. The listener and Shell shortcut resolution both run in the GlassDesk process. The Shell resolved three of four sampled `.lnk` AUMIDs. Explicit app IDs match exactly, and a pin identified only by a package family can use the sum for that family.

Six off-screen PNGs show D2 and the existing dock painter at 1×, 1.5×, and 2× in both colour modes. The mock inputs are one running app with a count of three, a second app with a count of 105, and a third with none. The automated tests cover removal, denied and revoked access, app mapping, queued callbacks, and interaction refreshes. Display QA can dismiss a confirmed app's toast, compare the resulting badge with Notification Center, and check that closing its last top-level window clears the running dot.
