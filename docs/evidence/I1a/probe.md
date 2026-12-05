# I1a read-only Windows probe

Measured on this machine on 4 December 2026 at 13:53 Asia/Hebron using Python 3.14.7.

| Read | Result |
| --- | --- |
| Default multimedia render endpoint volume | 78% (scalar 0.7799999713897705) |
| Default endpoint mute | Off |
| Internal panel brightness supported | Yes. One active internal WMI monitor reported 76% (scalar 0.76). |
| Core Audio notification registration | Windows accepted the endpoint volume and default-device callbacks. Two subscribe/unsubscribe cycles released both callbacks each time. |
| WMI brightness event registration | Windows accepted the query. The read timed out after 250 ms with no change event. |
| WMI brightness method parameters | The selected panel's method accepted and returned the prepared timeout and brightness values in memory. The probe stopped before invoking the hardware method. |

The probe read system state and registered and released notifications. It made no changes to levels, mute, display scaling, or wallpaper. The mocked tests exercise writes and event delivery. Live keypress, endpoint-switch, and island timing checks belong to display QA.
