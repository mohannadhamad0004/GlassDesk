# LEAK-1: Memory leak in the v3 runtime (criteria 11 soak, 12 RAM). PRIORITY

**Time box:** 1h. **Branch:** `agent/v3-leak1`.

## Evidence (`docs/final/v3-68ee7c8/soak/README.md` on `agent/v3-qa-final`)
30-min visible soak on 68ee7c8: **RSS 158.8 → 346.7 MiB, +1.777 MiB/min** (gate 0.50). GDI/USER/threads/windows all pass. No crash. The soak exercised dock/calendar/music hover, music seek, search, overlay toggle, widget drag, toggles and levels every ~10 s. v2 was flat at ~151 MiB, so the leak is in **v3 code**.

## Owns (one builder; no other builder runs during LEAK-1)
`src/dock_badges.py`, `src/wallpaper_theme.py`, `src/theme.py`, `src/system_levels.py`, `src/system_controls.py`, `src/island_panels/**`, `src/island_host.py`, `src/shelf_store.py`, `src/dock_stacks.py`, `src/v08_native.py` (only if the leak is proven there), `tests/test_leak_v3.py` (new)

## Do
1. Reproduce on a **private desktop** with an accelerated soak (the same actions every 1–2 s, 5–10 min). Sample private bytes + `tracemalloc` snapshots (top-N diff by traceback).
2. Bisect by disabling one v3 feature at a time (env flags or monkeypatching in the harness, not in production): D2 listener poll, W1 watcher/decoding, theme wallpaper-luma sampling, system_levels callbacks, the toggles panel, island panel morphs/shelf icons.
3. Fix at the root (unreleased WinRT objects/async ops, growing caches without a bound, bitmaps not freed, callbacks re-subscribed on each show, Tk image references kept), with a bounded cache or explicit release.

## Done when
- [ ] Root cause(s) with the tracemalloc/private-bytes evidence in the report
- [ ] A private-desktop accelerated soak shows an RSS slope ≤ 0.2 MiB/min after warm-up, and steady RSS within +30 MiB of 151 MiB (report it)
- [ ] A regression test for the leaking path (bounded growth)
- [ ] `tasks/v3/README.md` §6
