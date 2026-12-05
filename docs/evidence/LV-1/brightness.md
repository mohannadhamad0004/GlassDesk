# LV-1 brightness validation

The read-only probe found one active WMI brightness panel with 101 supported
levels (0–100%). Windows WMI and GlassDesk both read the baseline as 76%.
The baseline was confirmed again immediately before the write.

| Operation | Requested | GlassDesk returned | WMI HRESULT | WMI output | Readback |
| --- | ---: | --- | --- | --- | ---: |
| Single upward step | 77% | `True` | `0x00000000` | NULL | 77% |
| Restore original level | 76% | `True` | `0x00000000` | NULL | 76% |

The probe invoked restoration in a `finally` block immediately after one
readback, 38.7 ms after starting the step. No display scaling or wallpaper
changes or screenshots were made.

The fake-WMI regression failed on the original setter and passed with the fix.
It also checks explicit zero and nonzero provider returns and a failed HRESULT.
The existing event subscription and Tk queue tests passed. The full visual
acceptance checks for criteria 5 and 7 remain with QA.
