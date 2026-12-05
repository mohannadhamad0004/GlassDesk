# LEAK-2: Fix the native memory leak (criteria 11, 12). PRIORITY

**Time box:** 1h30 (allowed exception: a root-cause hunt + the 5-min gate). **Branch:** `agent/v3-leak2` (base `agent/v3-leak1`, which has the WIP reproduction harness).

## Evidence
- QA-F soak on 68ee7c8: **RSS 158.8 → 346.7 MiB, +1.777 MiB/min** (`docs/final/v3-68ee7c8/soak/`).
- LEAK-1 WIP (`docs/evidence/LEAK-1/private-desktop-wip.md`): private desktop, 53 cycles: RSS 197.6 → 271.9 MiB; in 26–60 s **private +28.54 MiB vs traced Python +0.79 MiB → native leak**. The lead is the ctypes/**composition texture resize** path.

## Owns
`src/v08_native.py`, `src/island_host.py`, `src/island_panels/**`, `src/dock_stacks.py`, `src/dock_badges.py`, `src/system_levels.py`, `src/system_controls.py`, `tests/test_leak_v3.py` (new), `src/v09_search.py` + `src/v08_shell.py` (**only** fixed-size, pixel-only Search result icons without HICON/JUMBO retention + a bounded cache; added 22:12), `tests/test_dock_stacks.py` (**only** the fan lifecycle assertion: hidden/reused tiles instead of destroy-at-close, timing bounds kept; added 22:39), `tests/test_shelf.py` (**only** the shelf tile icon test; added 22:28), `src/v08_shell.py` also for de-duplicating shared bitmap originals across dock output sizes **if a targeted count confirms duplicates** (added 22:28), `tests/test_search.py` (**only** `test_icon_worker_requests_each_rendered_scale` → patch the pixel-only loader; added 22:15), `docs/evidence/LEAK-1/**` (inherited WIP evidence; added 21:55). **Not** `src/wallpaper_theme.py` or `src/theme.py` (DOCK-T).

## Do
1. Continue the private-desktop accelerated soak. Bisect the native paths that run per cycle: composition surface/swap-chain/DComp visual/D2D bitmap/GDI DIB **re-creation on resize/morph** (A2/I2 island morphs, FIX-1b clip/rim/shadow rebuild, D1b fan surfaces, the toggles/levels panels), WinRT objects from the D2 poll, and COM callbacks in system_levels. Count native handles/objects (DComp visuals, D3D textures via debug layer/refcount logging) per cycle.
2. Fix at the root: reuse surfaces when the size is unchanged, release the old surface/bitmap/visual before re-creating, `Release()` COM/WinRT objects, and a bounded cache.
3. A regression test: N resize/morph cycles keep the native allocation count bounded (fakes or counted wrappers).

## Done when
- [ ] Root cause(s) with before/after numbers
- [ ] A private-desktop 5-min accelerated soak after warm-up: private-bytes slope ≤ 0.2 MiB/min, and steady working set ≤ 181 MiB
- [ ] `tasks/v3/README.md` §6 (merge `agent/integration` first; the scope check against this task file)





