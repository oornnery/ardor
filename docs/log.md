# Work log

One entry per work session, newest first. What changed for users of the library is in [`CHANGELOG.md`](../CHANGELOG.md).

## 2026-12-26

- Bug: the list of a `DataView` read the values of a row as Markdown (issue 93) → data that goes into a title or a
  description passes through `markdown_escape` → `tests/dataview/test_columns.py`.
- Did: `markdown_escape`, instead of a `markdown=False` on each component (issue 93). Why: one function serves
  every field that takes inline marks, and a text of the app can go around the part it did not write.
- Bug: the focus ring of a line tab was cut (issue 92): a list that scrolls clips what is drawn outside its children →
  a scrolling list needs padding for the ring → `pieces` in `tests/native_controls.py`.
- Bug: the active tab had no focus ring in the line variant and in the dark theme (issue 92): the rule for its look has
  a shadow and a border of its own and comes later → a state that sets those needs a rule for the focus too → `pieces`.
- Bug: a code block ended at any three backticks (issue 90), in four places that each read or wrote fences → one rule,
  the one of CommonMark: same character, at least as long, alone → `tests/test_markdown_code.py`,
  `tests/blocks/test_blocks.py`, and `md-live` in `tests/native_driver.py`.
- Bug: `paste-limits` failed at random (2016 ms of 2000): its clock counted the parser of the browser, 1.3 to 1.9 s by
  itself → a time limit covers only the code it is about → the scenario takes the parser out and allows 1000 ms.
- Did: backslash escapes in Markdown (issue 90). Why: an app could not show text it did not write free of links.
- Did: `Whiteboard` tells its selection, view and open edits (issues 69 and 75), charts take `format=` (issue 84), and
  one week start rules the filters, charts, timeline and calendar of a `DataView` (issue 83). Why: an app had to guess
  each of these from outside.
- Did: a missing `gdbus` is one warning in the log (issue 72). Why: the notification fell back with no reason given.
- Bug: `Graph` ran away around a node with about 110 edges (issue 87): each edge added its full pull, so one step moved
  the node further than the damping takes back, until the loop over the grid could not count up → a simulation needs a
  maximum step → `graph-hubs` in `tests/native_controls.py`.
- Bug: a `Select` or a `DatePicker` kept showing a choice that the app had refused (issue 78): nothing changed in the
  state, so the diff had nothing to send → a control that changes by itself needs an answer to each event → the answer
  that `Slider` had for a clamp now covers all of them, after an `async def` too → `tests/test_echo.py` and `refused` in
  `tests/native_controls.py`.
- Did: a field that sends at each key gets that answer when the person leaves it. Why: at once, "80" could not be erased
  to type "443".
- Bug: a handler with a default in its value parameter lost the value with no error (issue 79) → check the signature
  when the handler is bound → `tests/test_handler_values.py`.
- Bug: the underline of line tabs hangs under the list, so the list could not scroll and went past the window (issue 81)
  → what hangs out needs padding inside the box that scrolls → `pieces` in `tests/native_controls.py`, which also covers
  the second × of a search (issue 80) and the empty line of a read-only document (issue 85).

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
- Bug: Enter in a `prompt()` pressed Cancel, the first submit button of the form → a button that cancels is
  `type="button"`, and a key is tested with a real press → `prompt-enter` in `tests/native_driver.py`.
- Bug: Enter on a shape of the `Whiteboard` erased its text: the same press went into the field it opened → a key that
  moves the focus calls `preventDefault()` → `board-keys` in `tests/native_driver.py`.
- Bug: the bars of a small `Whiteboard` covered each other, each placed on its own → bars that share an area share one
  layout → `board-keys`.
- Bug: a `TextArea` did not grow with a text from the app: only typing measured it → one function sets the height, and
  every path that writes the text calls it → `text-area-grows` in `tests/native_driver.py`.
- Bug: the `BlockEditor` lost text when the app changed the document: the page replaced all it had, with what Python had
  not seen → a document names the last change it counts (`took`), and the later ones go over it →
  `app-change-while-typing`, `app-refuses-typing` and `typing-before-events` in `tests/native_blocks.py`.
- Bug: a change made before the page saw the document of the app was refused whole, or removed the block the app had just
  added → a change names what it removes (`gone`), and Python reads it over the document it holds → `tests/blocks/test_late.py`,
  `app-removes-while-typing` and `app-adds-while-writing`.
- Bug: a move, or a removal taken back, was lost when a document of the app arrived first: page and Python merged by
  different rules → two sides that merge the same change are compared on random cases → `merge-agrees` and
  `app-changes-while-moving`.
- Bug: a board of the app replaced the local edit, and `order` told what to keep without telling what was removed → the
  page names each change, says `gone`, and lays what Python has not taken over the new board → `board-app-changes`,
  `board-merge-agrees`.
- Bug: a change waiting to leave held the live blocks, so it went with later text and the next one repeated it → what goes
  out is a copy made at the change → `change-as-it-was`.
- Bug: sources from the app covered text sent from a synced copy and not yet taken → a source follows the same `took` as
  the document → `source-change-after-sending`.
- Bug: with the animations of the system off, `*` got a 0.01 ms transition on every property and a size read at once was
  the old one; CI on Windows Server saw it → no property without a declared transition moves →
  `test_a_text_area_grows_at_once_with_the_animations_of_the_system_off`.
- Bug: a document of the app emptied the undo history → only the steps on what the app changed go →
  `undo-after-app-change`.
