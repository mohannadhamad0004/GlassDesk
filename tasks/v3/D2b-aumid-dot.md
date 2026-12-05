# D2b: Running dot for Start-app (AUMID) pins (criterion 10)

**Time box:** 30m. **Branch:** `agent/v3-d2b-aumid-dot`.

## Evidence (`docs/qa/v3-b3-abde94c/summary.md` C10)
The Chrome **Start-app pin** (an AUMID from `Get-StartApps`) shows no running dot while a `chrome.exe` top-level window is open, because that window reports an **empty AUMID**. The executable pin works.

## Owns
`src/dock_badges.py`, `tests/test_dock_badges.py`

## Do
For AUMID pins, also resolve the app's target executable (shell `IShellItem` for `shell:AppsFolder\<AUMID>` → `System.Link.TargetParsingPath` / the `PKEY_AppUserModel_ID` of the shortcut / the package's install-location exe for packaged apps) and match windows by AUMID **or** by process image path. Cache it per pin.

## Done when
- [ ] A test: an AUMID pin + a window with an empty AUMID but a matching exe path → running=True. A packaged app still matches by AUMID
- [ ] `tasks/v3/README.md` §6
