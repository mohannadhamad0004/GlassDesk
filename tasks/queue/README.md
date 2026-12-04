# Task queue: shared rules for every task in tasks/queue/

Read `GOAL.md`, `DESIGN.md` and `AGENTS.md` first, then your task file. Your task file wins if it conflicts with this README.

## Stack (decided, see docs/run-log.md D6)
- Overlays (dock, island, 7 widgets, search) stay **Python + Win32**. Glass comes from the **composition host-backdrop surface** prototyped in S1-A (`src/v08_native.py`, `GLASSDESK_SPIKE_CLOCK`): real Acrylic blur clipped to an anti-aliased rounded rect, with the depth recipe drawn in the composition scene.
- **Settings → PySide6 + QML**, a separate on-demand process that shares the settings JSON. The S1-B reference is on branch `agent/s1-b`, in `spike/qml/`.
- **Tokens:** `contracts/tokens.json`. Load it with `json.load` and never hardcode a visual value. If you need a token that's missing, ask with `ao report --needs-input`.

## Git
- Work only on the branch you were spawned on (`agent/<lane>-<task>`). It starts from `agent/integration`. Commit small and often. **Never push, never open a PR, and never touch `main` or `agent/integration`.**
- **Edit only the files your task lists under "Owns".** If you need a change elsewhere, ask with `ao report --needs-input` and don't make it.
- Keep the app runnable: `python -m unittest discover -s tests` must pass on your branch before you report done.

## Display
- **Builders never touch the display**: no scaling or wallpaper changes, no on-screen screenshots. Verify with unit tests and off-screen renders, for example rendering a Canvas into a DIB at scale 1.0/1.5/2.0 and saving the PNG under `docs/evidence/<task-id>/`.
- Only the QA lane (L4) uses the display and produces the official screenshots, 400% crops and perf numbers.

## Model and effort
`gpt-6.2-sol` at Medium, except lane L1 (`gpt-6.2-astra` at High). Don't change it yourself.

## Done report (`ao report --done`)
1. Branch + final commit hash
2. Files changed
3. "Done when" checklist with [x]/[ ] and one line of evidence each (test name, off-screen PNG path, number)
4. What QA must check on the display (surfaces, states, hotkeys)
5. Open risks

At the time box, commit what works, report `--done` with what's left, and stop.
