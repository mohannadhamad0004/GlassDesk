# I1-P volume popup onset

All 30 direct private-desktop readbacks met the 110 ms target. Median onset was **34.8 ms** and maximum onset was **68.4 ms**.

QA-F2b's outlier was [attempt 1, volume up](../../final/v3-865ce8e/levels/result.json), at 217.3 ms. The historical delay inside the endpoint notification path is unknown. The original popup depended on the endpoint notification and showed in 56.7 ms on an ordinary private-desktop press. The private probe then simulated slow delivery by delaying the first endpoint event by 180 ms. That press showed in **249.8 ms** with the key observer bypassed and **39.9 ms** with it enabled.

## Procedure

- Start the production Desktop and island with default animation speed, dark appearance, a temporary profile, and a private Windows desktop. Post alternating volume up and down messages to the owned HWND and feed the matching key data to the production observer. Supply synthetic endpoint notifications through the registered listener callback and seed the startup reading at 78%. System volume and the active input desktop stay untouched.
- Wait two seconds after startup for the first trial. In the after-hide trials, verify the media panel has returned before pressing again. For mid-morph trials, start expanding the media panel and verify a morph timer is still pending 45 ms later before posting the key. Omit the endpoint notification in trials 14 and 29 to model a press at a volume limit.
- Read the composited island HWND directly with `PrintWindow` from a separate thread attached to the same private desktop. Measure from immediately before posting the key to completion of the first capture with at least 100 pixels differing from baseline by 20 or more in any RGB channel and with the levels bar visible. The bar detector looks for at least 30 consecutive accent-colored pixels across two adjacent rows. Record the first panel paint separately.
- An early thumbnail probe returned 223.1 ms on a mid-morph trial where one capture alone took 101 ms. That probe performed capture on the UI thread and located the bar using live HWND geometry, which could advance independently of the thumbnail. This series uses direct readback and detects the bar in the sampled image.

The native observer also installed and unhooked successfully on a private desktop.

## Results

| Press | Case | First paint (ms) | Readback onset (ms) |
| ---: | --- | ---: | ---: |
| 1 | First after startup, delayed endpoint event | 28.8 | 39.9 |
| 2 | After hide | 2.9 | 13.6 |
| 3 | During media morph | 22.9 | 37.0 |
| 4 | After hide | 11.0 | 20.8 |
| 5 | After hide | 9.6 | 20.6 |
| 6 | During media morph | 30.1 | 47.1 |
| 7 | After hide | 31.8 | 41.9 |
| 8 | After hide | 9.5 | 19.2 |
| 9 | During media morph | 35.6 | 54.8 |
| 10 | After hide | 2.8 | 12.8 |
| 11 | After hide | 9.7 | 20.8 |
| 12 | During media morph | 24.0 | 37.0 |
| 13 | After hide | 8.8 | 19.5 |
| 14 | After hide, no endpoint event | 29.6 | 40.6 |
| 15 | During media morph | 21.4 | 34.6 |
| 16 | After hide | 9.8 | 20.4 |
| 17 | After hide | 23.8 | 36.1 |
| 18 | During media morph | 8.9 | 24.6 |
| 19 | After hide | 36.9 | 56.6 |
| 20 | After hide | 23.1 | 33.6 |
| 21 | During media morph | 16.0 | 35.6 |
| 22 | After hide | 14.8 | 29.8 |
| 23 | After hide | 25.7 | 37.3 |
| 24 | During media morph | 21.3 | 36.2 |
| 25 | After hide | 3.0 | 14.1 |
| 26 | After hide | 9.3 | 19.3 |
| 27 | During media morph | 51.4 | 68.4 |
| 28 | After hide | 23.6 | 35.0 |
| 29 | After hide, no endpoint event | 3.1 | 13.5 |
| 30 | During media morph | 26.2 | 63.6 |

## 10-press continuation check

On `agent/v3-i1-p3`, the same private-desktop `PrintWindow` probe showed the levels bar within 110 ms on all 10 presses. Median onset was **33.9 ms** and maximum onset was **56.3 ms**. The startup press again used a 180 ms endpoint delay. No physical input or system volume changes were used.

| Press | Case | First paint (ms) | Readback onset (ms) |
| ---: | --- | ---: | ---: |
| 1 | First after startup, delayed endpoint event | 22.6 | 33.4 |
| 2 | After hide | 30.2 | 41.9 |
| 3 | During media morph | 37.2 | 56.3 |
| 4 | After hide | 2.7 | 13.2 |
| 5 | After hide | 21.9 | 32.8 |
| 6 | During media morph | 16.5 | 29.6 |
| 7 | After hide | 23.0 | 34.2 |
| 8 | After hide | 29.2 | 40.8 |
| 9 | During media morph | 20.1 | 34.0 |
| 10 | After hide | 23.9 | 33.7 |

## QA handoff

Recheck C5 on the active display with physical or injected volume keys. Include the first key after launch, a key after hide, and a key during a media morph. Verify the 150 ms acceptance limit for every press, real level tracking, the 1.5 s timeout, brightness, and Windows flyout behavior. The private probe exercises the app's observer and rendering path with synthetic key and endpoint inputs. Physical key routing and active-display presentation remain for QA.
