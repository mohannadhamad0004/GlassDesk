# I4b drag-out QA

Use a disposable text file with spaces and a non-ASCII character in its name, plus a small PNG for Word. Prepare two different source folders and a separate empty Explorer destination. Keep the source files through the checks. Drag the files onto the island to populate the shelf.

- [ ] **Explorer.** Hold the primary button on the text tile, move into the empty destination folder and release. Confirm Explorer creates a copy with the same name and contents. Confirm that the original and shelf tile are still present.
- [ ] **Chromium upload field.** Save `<input type="file">` in a local HTML file and open it in Chrome or Edge. Drop the text tile onto the input. Confirm it shows the original filename. In DevTools evaluate `await document.querySelector('input').files[0].text()` and compare the result with the original. No upload is required.
- [ ] **Word.** Open a blank editable document in desktop Word. Drag the PNG tile into the document body and confirm Word inserts the image or a file object. Confirm the source image and tile are still present.
- [ ] **Esc.** Hold the button over the Explorer destination during a fresh drag. Press Esc with the button still held, then release. Confirm no destination file appears, the drag cursor clears, and the next drag from the shelf works.
- [ ] **Click and missing file.** Click a tile without dragging and confirm no drag starts. Rename a disposable source outside GlassDesk, then attempt to drag its tile. Confirm the tile shows Missing on redraw and no drop is offered.
- [ ] **Restart and clear.** Restart GlassDesk, reopen the shelf and drag a surviving tile again. Clear the shelf and confirm the originals remain in place.

Record the Windows build, target app versions, and outcome for each check. The automated tests inspect both file formats and simulate the OLE feedback loop. Explorer, Chromium and Word acceptance requires these interactive checks.
