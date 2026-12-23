# Work log

One entry per work session, newest first. What changed for users of the library is in [`CHANGELOG.md`](../CHANGELOG.md).

## 2026-12-23

- Did: released 0.0.51 (layouts for a phone, Templates, apps on Android).
- Did: one task list for the machine and CI (`uv run task check`), workflows `lint`, `test` and `publish`, tags with a
  `v`. Why: the CI file and the README listed the checks by hand and differed.
- Did: rumdl, tach, vulture, xenon and semgrep in the checks. The 18 most complex functions were split; xenon stands at
  C, and issue 59 takes it to B.
- Did: the contributor guide is in English.
- Bug: two native tests failed on Windows, where the size of a window includes its frame → compare with the size of the
  page, with a pixel of tolerance → `shell-narrow` and `bottom-nav` in `tests/native_driver.py`.
- Checked: `task lint`, `type`, `code` and `sec` pass; 2941 tests in the default run and 118 in the native window (Linux).
- Did: `BlockEditor` turns a pasted page or document into blocks (issue 60) and takes entries of the app for several
  blocks and for selected text (issue 57).
- Bug: the regex of `<u>` was quadratic in Python and in the page → a repeated group must not cross its own opening
  mark → `test_a_long_run_of_open_marks_is_read_soon`.
- Bug: a mark split between the block and the paste was refused by Python, with every change after it → check the
  joined text, not the piece → `paste-hostile` in `tests/native_blocks.py`.
- Did: a paste in a synced copy makes blocks under it, a spreadsheet range fills the cells of a table, and a pasted link
  to a page or a person must be one the document or the app knows. Why: any web page can write such a link.
- Bug: a synced block pasted in a document without its source was refused by Python, with every change after it → what
  the page inserts must pass the same rules as Python → `paste-links` in `tests/native_blocks.py`.
- Bug: on Windows, `quit_app()` with an `on_close`, and `window("hide")` inside one, froze the app: pywebview's calls
  wait for the GUI thread, which waits for the session's worker → `window()`, `set_title()` and closing go through the
  outbox, as the messages do → `close-hides` and `close-quit` in `tests/native_driver.py`.
- Bug: a paste with thousands of formatting tags left open held the page for seconds or minutes in the browser's own
  parser → the HTML is read in pieces: over 1.5 s, or over 20,000 formatting tags, it comes in as text → `paste-limits` in `tests/native_blocks.py`.
- Bug: `--smoke` closed the window like its X does, which an app may answer by hiding it → a run that ends by itself ends
  through `quit()` → `test_a_smoke_run_ends_with_an_app_that_does_not_just_close` in `tests/test_native.py`.
- Bug: on Windows, `open_window()` inside `on_close` froze the app: creating a window waits for the GUI thread too → windows are created by the
  outbox too → `close-asks` in `tests/native_driver.py`.
- Bug: a window opened again in the handler that closed it was forgotten when the old one closed → compare the window,
  not its name → `test_a_window_closed_and_opened_again_in_one_handler_stays` in `tests/test_windows.py`.
- Did: released 0.0.53.
- Did: `publish.yml` makes the README's relative addresses absolute before the build. Why: PyPI has only the README.
- Left: issue 59.
