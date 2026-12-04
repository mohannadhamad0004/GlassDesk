# BUG-2: Dark fringe around dock app icons (alpha blending)

**Lane:** L1 (after BUG-1). **Model:** gpt-6.2-astra, High. **Time box:** 1h30. **Branch:** `agent/bug-icon-fringe`. **Start after:** L1-2 merged. First check whether L1-2 already fixed it; if it did, prove it and close.

## Symptom (Mohannad, D16)
Dock app icons show black or dark dots along their anti-aliased edges. This is the classic straight-alpha vs premultiplied-alpha mismatch, or edge pixels upscaled from a small source.

## Owns
`src/v08_shell.py`, `src/v08_native.py` (icon upload/draw path only), `src/windows_icons.py`, `tests/test_icon_alpha.py` (new)

## Do
1. Source: the highest-resolution shell image (JUMBO 256 / the icon's largest frame), never a 48px image scaled up.
2. Convert to a 32-bit **premultiplied** BGRA DIB exactly once (handle icons with only an AND mask, and icons whose alpha is all 0 → derive it from the mask). Downscale in premultiplied space with high-quality (bicubic/box) filtering to the exact device px. Upload to the composition/GDI+ path declared as premultiplied (`PixelFormat32bppPARGB` / `DXGI_ALPHA_MODE_PREMULTIPLIED`). No double premultiplication.
3. The dock, search results and the pin library all use this one path.

## Done when
- [ ] A unit test that renders a known icon over pure white and pure black: no edge pixel is darker (on white) or lighter (on black) than both its interior and the background by more than 8/255, at 30/40/60/80 px
- [ ] Off-screen 400% crops of 3 real app icons (Chrome, Explorer, Terminal) on light and dark backgrounds, before and after, in `docs/evidence/BUG-2/`
- [ ] `python -m unittest discover -s tests` passes
