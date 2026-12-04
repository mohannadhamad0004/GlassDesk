# SET-4: Real app icons in the Qt pin manager

**Lane:** L2 or L3 when free. **Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/set-pin-icons`. **Start after:** BUG-2 merged (the correct premultiplied icon path).

## Owns
`src/settings_qt/**` (the PinManager delegate and an image provider), `tests/test_settings_qt_icons.py` (new)

## Do
`PinManager.qml` shows a generic Fluent glyph for every pin. Add a `QQuickImageProvider` (`image://shellicon/<path>?px=<n>`) that gets the icon at exact device pixels through `v08_shell.get_icon(path, px)` (premultiplied, BUG-2 path), converts it to a `QImage` (`Format_ARGB32_Premultiplied`), and caches it. Use the Fluent glyph only for websites or as a fallback.

## Done when
- [ ] Off-screen grabs of the pin manager at DPR 1.0/2.0 with real app icons, with no fringe on light or dark
- [ ] Tests: the provider returns the exact px size, the cache works, and the fallback glyph is used for URLs
- [ ] `python -m unittest discover -s tests` passes
