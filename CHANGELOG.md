# Changelog

Versions are tagged in git. Up to 0.0.4 the package was called `leve` (a provisional name).

## 0.0.61 (2026-12-26)

Added:

- `markdown_escape(text)`: a text the app did not write (a name someone typed, a Windows path) is drawn as it is in
  `Markdown` and in the titles and descriptions that take inline marks.

Changed:

- `Item` draws `icon=` and `media=` before its children. The children came first.

Fixed:

- The focus ring of a tab in `Tabs(variant="line")` is whole. It was cut at the top and at the outer sides.
- The active tab of `Tabs` shows the focus ring, in both variants. In the line variant and in the dark theme it showed
  nothing.
- The list of a `DataView` draws the values of a row as they are, and not as Markdown.

## 0.0.60 (2026-12-26)

Added:

- Markdown: a backslash before ASCII punctuation makes it literal, so an app can show text it did not write free of
  links and emphasis. `~~~` opens a code block too.

Changed:

- In Markdown, and in the titles and descriptions that take its inline marks, `\\` is now one backslash and `\*` a
  star. Double the backslash where punctuation follows it, as in `\\\\server`.

Fixed:

- A Markdown code block ends only at a fence of the same character, at least as long as the one that opened it and with
  nothing after it. Code that shows a fence spilled out as Markdown.
- `BlockEditor` and the code block button of `MarkdownEditor` write a longer fence around code that holds one, so
  `blocks_to_markdown`, a copy and `markdown_to_blocks` keep it whole.
- A Markdown heading such as `# C#` keeps its last `#`.

## 0.0.59 (2026-12-26)

Added:

- `Whiteboard` tells the app more: `on_select` gets the ids of the selected shapes, `on_view` a `BoardView(x, y, zoom)`
  when a pan or a zoom ends, and `on_edit` says when a text or a gesture opens and ends. `view=` sets the view the board
  starts with, and `whiteboard_goto(key, shape_id)` selects a shape and centers the board on it.
- `format=` on `LineChart`, `AreaChart`, `BarChart`, `PieChart` and `RadialChart`: `"number"`, `"money"`, `"percent"` or
  a function writes the values of the axis, the tooltip, the text for screen readers and `chart_svg`. The chart of a
  `DataView` writes a money field as money.
- `Gantt(first_day=)`: the day the weeks of the week scale begin on.

Changed:

- `DataView(week_start=)` applies to the charts by week, the timeline and the calendar too, and not only to the date
  filters. Left out, it follows the locale of the app: with `en-US` or `pt-BR` the weeks now begin on Sunday. Pass
  `week_start=0` to keep Monday. The week scale of `Gantt` follows the locale in the same way.
- On Linux, `notify` without the `gdbus` program writes one warning in the log, with the name of the program and of its
  package. Before, the notification lost its buttons with no message.

## 0.0.58 (2026-12-26)

Fixed:

- `Graph` settles around a node with many edges. Before, from about 110 edges on one node (fewer when both ends have
  many), the positions grew without end and the window could freeze. A large graph also stays together, with no node thrown
  far from the others. A graph that already settled with no such jump looks the same.

## 0.0.57 (2026-12-26)

Changed:

- A control with `on_change=` goes back to the value of the app when the handler, `async def` included, ends without
  storing the change: `Select`, `Combobox`, `DatePicker`, `Calendar`, `RadioGroup`, `Toggle`, `ToggleGroup`, `Switch`,
  `Checkbox`, `Slider`, `Tags`, `ColorPicker` and `Rating`. `Input`, `TextArea`, `InputGroup` and `Number` do so when the
  person leaves the field; an empty text in the state does not erase what was typed. Before, the page kept showing the
  choice that the app had refused. The controls inside `Properties`, `TagList` and `DataView` do the same. While a
  `confirm()` waits for the answer, the control shows the old value.
- A handler whose value parameter has a default (`def pick(self, value="none")`), or that asks for more values than the
  event has, raises a `TypeError` with the names of the handler and of the parameter when it is given to `on_change=`,
  or to `on_click=` with `value=`. Before, the default was used and the value was lost with no error.

Fixed:

- `Input(type="search", clearable=True)` shows one × and not two.
- `Tabs(variant="line")` with more tabs than fit scrolls inside its width in a window of any size, with the active tab in
  view. Before, it went past the side of the window.
- `Combobox(allow_create=True)`: the entry that creates follows the language of the app, with the key `select.create`.
- `BlockEditor(readonly=True)` has no empty space for a new line at the end.

## 0.0.56 (2026-12-24)

Fixed:

- `Whiteboard`: a text being written, a gesture, or a change on its way to Python is kept when the app changes the shapes
  at that moment, and so is what the app changed. Before, the board of the app replaced the edit, and a change that
  reached Python after it removed the shapes the app had added.

## 0.0.55 (2026-12-23)

Fixed:

- `BlockEditor`: text typed in a synced copy and sent while the app was busy stays on the page when the app changes the
  source first. Before, it disappeared until the app took it, and typing at that moment wrote over it.
- `BlockEditor`: each `on_change` gets the document as it was at that change. Before, a change that had to wait went with
  the text typed after it, and the next one repeated it.

## 0.0.54 (2026-12-23)

Changed:

- Text held back for a moment, by `debounce=` or by the `BlockEditor`, reaches Python before any click, shortcut or other
  event that follows it. A handler no longer reads the text from before the last words.

Fixed:

- `BlockEditor`: a document the app changes while the user writes no longer takes back what was typed and had not reached
  the app, nor the undo steps. The new text goes over the app's document, with the cursor in place. A block the app adds
  or removes at that moment stays added or removed.
- `prompt()`: Enter answers with the text. Before, it pressed Cancel.
- `Whiteboard`: Enter on a selected shape opens its text. Before, it also replaced the text with a line break.
- `Whiteboard`: the bars no longer cover each other on a small board. They wrap or scroll, from 320 px wide.
- `TextArea(auto_grow=True)` also grows and shrinks with a text the app sets.
- With the animations of the system off, a size takes effect at once. Before, an element without a transition got one of
  0.01 ms, and a size read right after a change was the old one.

## 0.0.53 (2026-12-23)

Changed:

- `open_window()` returns before the window exists. An error while creating it goes to the log and `window_open(name)`
  turns false, instead of an exception in the handler.

Fixed:

- `--smoke` and `--screenshot` end the run with an app that keeps its window: `close_to_tray=True`, or an `on_close` that
  calls `keep_open()`. Before, the process never ended.
- `close_window()` and `open_window()` of the same window in one handler open it again. Before, the app lost track of the
  new window and did not end with it open.
- Windows: `open_window()` called inside `on_close` no longer freezes the app.
- The pictures and links of the README work on the PyPI page.

## 0.0.52 (2026-12-23)

Added:

- `BlockEditor`: a pasted web page or document becomes blocks (headings, lists, tasks, quotes, code, dividers, tables and
  paragraphs, with bold, italic, strike, underline, highlight, code and links). Several lines of plain text become a
  paragraph each; Ctrl+Shift+V pastes only the text. A paste is one step of undo and one change event.
- `BlockEditor(group_actions=, on_group_action=)`: entries of the app in the block menu when several blocks are selected.
  The handler gets every selected id.
- `BlockEditor(text_actions=, on_text_action=)`: buttons of the app in the bar over selected text. The handler gets the
  block id and the start and end of the selection in its `text`.
- `BlockEditor`: a range of a spreadsheet pasted in a table cell fills the cells from there on, and the table grows up to
  its limits.

Changed:

- `BlockEditor`: a paste of several lines inside a paragraph no longer joins them in one line. In a synced copy they
  become blocks under the copy.
- `BlockEditor`: a pasted link to a page or a person stays a link only when the document, `pages=` or `mentions=` has
  it, or it was copied from an editor in the same window. Any other one stays as text.

Fixed:

- Windows: `quit_app()` no longer freezes the app when `App(on_close=)` is set, nor does `window()` or `set_title()`
  called inside `on_close`: `keep_open()` with `window("hide")` works there. `export_page()` inside `on_close` reports
  an error after 10 seconds, as the page cannot be drawn while the window waits.
- `BlockEditor`: bold and italic on the same text (`***text***`) read back as they were written.
- `BlockEditor`: the notice about a picture that is too large says the limit.
- `BlockEditor`: cells copied from a spreadsheet paste as a table and not as a picture of them.
- `BlockEditor`: a text with thousands of `<u>` that never close no longer takes a second per block to check, and a line
  with a long run of spaces no longer freezes the page when pasted. HTML with over 20,000 formatting tags (`<b>`,
  `<a>`, `<font>` and the like), or that the browser cannot read in 1.5 seconds, is pasted as text.
- `BlockEditor`: `[text](color:x)` typed or joined in a block, with a colour that does not exist, stays as text; before,
  Python refused every change after it.
- `BlockEditor`: a source and its synced copy pasted together stay in sync. A copy pasted where its source is not is left
  out with a notice, and Tab, a drag or "Copy and sync" no longer puts a synced block inside a block that has a copy;
  before, Python refused every change after it.
- `BlockEditor(readonly=True)`: a paste changes nothing on the page, and the text of a synced copy is read-only too.
- `BlockEditor`: text cut to fit a table cell is told, and never ends in half an emoji.

## 0.0.51 (2026-12-23)

Added:

- `BottomNav`: the main pages at the bottom of an `AppShell` narrower than 48rem, icon over text, with badges.
  `SidebarTrigger(text="More", icon="menu")` in it opens the `Sidebar` with the other pages.
- `Grid(narrow=)`: the columns of the grid below 48rem.
- Showcase: a Templates group with whole screens to copy (dashboard, mail, settings, three panes, sign in, checkout,
  feed), each with a Phone tab that draws it as wide as a phone.
- Android: an app runs on a phone with the same code, in an APK made with Briefcase and Toga's web view. The Back button
  closes the open layer, then goes back a page, then leaves; the system bars follow the theme; a link opens in the
  phone's browser. How to build one: `docs/packaging.md`.
- `examples/pocket`: an expense tracker made for a phone, and `examples/android`, which makes its APK.
- `aria_label=` on `Input`, `TextArea`, `Number`, `Select`, `Combobox` and `ToggleGroup`: the name of a field with no
  `label=`.
- `App.tray_on`: whether the tray icon is there.

Changed:

- `AppShell` rearranges itself by its own width and not by the width of the window.
- On a phone: a `Dialog` rises from the bottom, controls are at least 44 px tall for a finger, and what showed only on
  hover is always there.
- A finger drags a `Kanban` card, a calendar event, a `Gantt` bar, a column header or a workspace tab after resting on
  it, so that a swipe over them scrolls.
- With a finger the scrollbars are the system's own, and a tap tints what it touches in the color of the text.
- `Tester`: the actions of a `Table` row are now one event each, `send(table, "action:0", row)` in place of
  `send(table, "action", [row, 0])`.
- `pywebview` is not installed on Android.
- `--web`: the address of `media_url` carries a key for that one file, no longer the token of the session.
- A `Table` too wide for its place scrolls sideways instead of crushing its flexible column.

Fixed:

- The handlers of a `Table` (sort, filter, columns, pick, check, row actions) and `on_complete` of an `InputOTP` work when
  they belong to a sub-state or are `async`.
- A row action of a `Table` with `key=` on its `MenuItem` runs.
- `BlockEditor` takes `None` for `slash`, `actions`, `pages` and `mentions`: no entries of the app.
- Pages that overflowed sideways in a narrow window: `Kanban`, `Table`, `Tabs`, `ToggleGroup`, `Carousel`, breadcrumbs.
- `DatePicker(width=)` sets the width of the field, the track of a `Progress` has its light tint back, and the labels of
  a chart no longer shrink so much on a phone.
- Linux: the buttons and the click of a notification reach their handlers. The object that receives them was made in the
  worker's thread, which delivers no signals.
- Linux: a notification with `stay=True` leaves the screen when the app quits, and the tick of a `MenuCheck` in the tray
  follows the state when the handler refuses the change.
- A method of an object that is not a `State` raises a clear error as a handler, instead of running with the state as its
  `self`.

## 0.0.50 (2026-12-23)

Added:

- `notify(actions=[("Answer", handler), ("Decline", handler)])`: buttons on a notification, each with its handler (Linux).
- `notify(stay=True)`: the notification stays on screen until it is answered (Linux and the page's Notification API).
- `dismiss_notification(key)`: takes a notification away.
- `Tester.click_notification(action=)` presses a button; `Tester.dismissed_notifications` lists the dismissed keys.
- `AudioPlayer("call.wav", channels=("Agent", "Customer"))`: plays an audio file and draws one waveform per channel, with
  seek and a mute for each.
- `Sortable`: a column that reorders any keyed children by drag or keyboard, also between containers of the same `group=`
  and into nested ones. `on_move` receives a `SortMove`, and `move.apply(lists)` gives the new order.
- `FlowSteps` and `FlowStep`: a flow as an ordered list, with repeat and if/else blocks, "Add step" menus, renaming in
  place, undo and redo.
- Drafts of two plans: web mode for many users and Android and iOS, in `docs/rfc/`.

Changed:

- `AppShell` in a window narrower than 48rem: the `Sidebar` is a drawer that the `SidebarTrigger` opens, the `StatusBar`
  hides and the `SearchButton` of the header shows only its icon.
- Notifications on Linux carry the app's name and icon (`App(title=)`, `App(icon=)`) instead of "ardor".

## 0.0.49 (2026-12-23)

Added:

- `CodeEditor`: 24 more languages (Java, PHP, C#, Kotlin, Swift, Ruby, Lua, shell, Dockerfile and others), 40 in all.
- `CodeEditor(autocomplete=)`: on by default. Without `on_complete` the editor now suggests from the language and the
  words of the text; `autocomplete=False` turns every suggestion off.
- `CodeEditor(vim=True)`: Vim keys, with the mode at the bottom; `:w` calls `on_save`.
- `LanguageServers`: finds the language servers and linters installed on the machine, starts the ones for the language of
  the file (`ty` or `pyright` with `ruff` for Python) and joins their problems. `use=` picks others;
  `known_servers(language)` and `installed_servers(language)` list them.

Changed:

- `LanguageServer` leaves out completions that also add an import, which the editor cannot apply.
- The CodeMirror bundle grew by about 125 KB in the wheel.

Fixed:

- `Terminal` draws the icons of prompts and `ls` tools when a Nerd Font is installed.
- Scrollbars have no arrow buttons on Linux.
- `BlockEditor`: a picture or a file that is cut and pasted in the same document keeps its address, also when it is a
  local file or an SVG picture.

## 0.0.48 (2026-12-23)

Fixed:

- Menus longer than the window (`DropdownMenu`, `Sidebar(menu=)`, `ContextMenu`, submenus and the others) stop at its
  height and scroll, so their last items can be reached.
- A menu label too long for the menu ends in "…"; its shortcut and submenu arrow stay inside.
- `BlockEditor`: the format bar is as wide as its buttons.

## 0.0.47 (2026-12-23)

Changed:

- `pip install pyardor` is enough on Linux: Qt is now installed along there (glibc 2.34 or newer), also when the app
  only runs with `--web`. `pyardor[qt]` still works.
- The showcase command is now `demo`: `uvx --from pyardor demo`. On upgrade, replace `ardor-demo` with `demo`.

Fixed:

- `Table` and `TreeTable`: a text longer than its column ends in "…" and shows whole when pointed at. With columns
  wider than the table, the row lines and the hover go as far as the columns do.
- `TreeTable`: the header follows the columns when scrolled sideways.
- `AppShell`: with a dock or an inspector after the panel, the menu bar, title bar and status bar reach the edge of
  the window. Without a `Sidebar`, that column stays after the panel.

## 0.0.46 (2026-12-23)

New:

- `AppShell` and `SidebarInset`: the frame of a desktop app. Menu bar, sidebar and status bar share one background and
  the content sits in a rounded panel; each child finds its place by what it is.
- `Sidebar(menu=[MenuItem(...)])` turns the brand at the top into a button that opens a menu.
- Showcase and the admin example use the new frame. The showcase has back and forward buttons, and one table of
  commands feeds its menus, palette, shortcuts dialog and keys.
- Showcase: a page for `KeyCapture`.
- Skill: `references/app.md` shows how to organise a whole app, from the files to the frame, the commands, the pages
  and what keeps it fluid.

Changed:

- Page change: the content rises a little as it fades in, and the renderer no longer lays out the old page first.
- `DataView` keeps its rows between renders when the data and the query are the same, on pages with many views too.
  `QRCode` keeps the last 32 codes.
- `SearchButton` is wider (18rem) and shrinks in a narrow header. A vertical `Separator` with a `height` is centred in
  its row.

Fixed:

- `Terminal`: leaving the page right after it opened no longer raises an error in the renderer.

- `CodeEditor`: `on_complete`, `on_hover` and `on_definition` run with the text on screen. A question asked before
  `debounce` ended reached the handler with the older text. With one of these hooks, `on_change` can run before
  `debounce` ends.

## 0.0.45 (2026-12-22)

New:

- `BlockEditor` undo and redo: Ctrl+Z, and Ctrl+Shift+Z or Ctrl+Y (Cmd on macOS), over text and blocks alike, up to
  200 steps. Typing without a pause is one step. A `view` or local file the page removed comes back with undo. A
  document that Python changes starts a new history.
- `CodeEditor` colours TOML: `language="toml"` or a file name (`"config.toml"`).
- Showcase: a `BlockEditor` demo with `view` blocks, `slash=` and `actions=`.

Fixed:

- `BlockEditor`: a text typed back to what it was before the last change reaches Python.
- `BlockEditor`: the announcements for selected, moved, removed, copied and cut blocks follow the language of the app
  (`blocks.count_*` labels).

## 0.0.44 (2026-12-22)

New:

- `Block(id, "view")` with `BlockEditor(doc, *views)`: a component of the app between the text blocks. Each child's
  `key=` is the id of its `view` block. The page can move and delete a view, never create or copy one; Markdown
  leaves it out. Build the children from the document: a child whose block is gone raises `ValueError`.
- `BlockEditor(slash=[MenuItem(...)], on_slash=)`: app entries in the `/` list, after the block types. Picking one
  clears the `/search` and calls `on_slash(state, block_id, key)`.

Fixed:

- `BlockEditor`: ArrowUp and ArrowDown between blocks, and out of a table, keep the cursor column.
- `BlockEditor`: typed text stays on screen when a prop change rebuilds the editor (`placeholder`, `actions`).

## 0.0.43 (2026-12-22)

Breaking:

- `TreeMove.index` is `None` for a move into a lazy branch whose children are not loaded: it means "at the end"
  (it was 0). `TreeMove.apply` appends.
- `Graph` drops a self-edge and `Backlinks` keeps the first of a repeated page, instead of raising.
- `CommandPalette(on_query=)` shows the items Python sent, in that order; the page no longer filters them again.
- An app shortcut wins over the same combination inside `BlockEditor` and `MarkdownEditor` (Ctrl+K opens the app's
  palette, not the link prompt).
- `--screenshot` reports `"ok": false` when the page did not mount.
- `desktop.TRAY_NOT_QT` is now `TRAY_UNSUPPORTED`.

New:

- `Tray` and system notifications on Windows.
- `LanguageServer` on Windows.
- `KeyCapture(target)`: a field that records a key combination in the format `set_keys` takes.
- `DataGrid(rows, columns, *footer)`: content pinned under the rows.
- `BlockEditor(actions=[MenuItem(...)], on_action=)`: app entries in the block menu; the handler gets the block id
  and the entry's key.
- `Workspace(on_new=)` draws a "+" after the last tab of each pane; `WorkspaceTab(running=True)` shows a spinner.
- `Item(actions_on_hover=True)`; `Checkbox(aria_label=)`.
- `App(store=)` also keeps the locale chosen with `set_locale`, and takes a folder (`store=Path(...)`) besides a name.
- `app.data`: app data in `data.json` beside the prefs, up to 16 MiB. `Prefs` is exported.
- The wheel carries the licence files of the package and of the bundled libraries.
- [`docs/packaging.md`](docs/packaging.md): PyInstaller, AppImage and Briefcase recipes.

Fixed:

- Space over a range of checkbox cells in a windowed `DataGrid` reached only the rows on screen.
- Markdown: an indented block after a blank line (code, paragraph, nested list) stays in its list item.
- A view that raised during `set_locale` left the window blank.
- `Tester` actions could return before a handler passed on by another handler had run.
- `ctrl+space` in `App(keys=)` never matched.

## 0.0.42 (2026-12-22)

Breaking:

- `Block(type="paragraph", open=True)` drops `open` instead of raising: only a toggle folds.
- `Graph` merges duplicate edges (the same pair in either order) instead of raising.
- A view that raises on the first render shows the error in an `Alert` instead of an empty window.
- `App(keys=)` refuses a handler that is not callable.

New:

- `toast(..., action=("Undo", handler))`.
- `Input(size=)` and `Number(size=)`: `sm`, `md`, `lg`, the heights of `Button`.
- `Progress(show_label=True)` writes the label above the bar.
- `Column(max_width=)` and `Row(max_width=)`.
- `set_keys(mapping)` replaces the app shortcuts while the app runs.
- `block_goto(key, block_id)` scrolls to a `BlockEditor` block and focuses it.
- `Item(variant="flush")`: no side padding.
- `today=` on `Calendar`, `DatePicker` and `EventCalendar`; `Gantt(today=date)`.

Fixed:

- A `NavAction` row was narrower than a plain `NavItem` row; the action now sits over the row's end.
- The `[[` list in `BlockEditor` showed page ids and scrolled sideways.
- Markdown: a fenced code block inside a list item, an ordered list that does not start at 1, and a continuation
  line of a list item.

## 0.0.41 (2026-12-21)

Breaking:

- Charts draw value labels on the Y axis; `y_axis=False` hides them.
- With `on_change=`, choice components (`Select`, `ToggleGroup`, `RadioGroup`, `Combobox`, `Tags`, `Pagination`,
  `Number`, `Slider`) check the value before the handler runs, as they did without it.
- `Tester` actions wait up to 1 s for background tasks, not for all of them; `t.settle()` waits for all.
- `EventCalendar`: `+N more` opens a popover with the day's events (it grew the cell).
- Internal modules moved into folders by subject (`ardor.components.dataview.engine`, `ardor.session`, ...).
  Everything imported from `ardor` is unchanged; `Tree` and `TreeItem` now live in `ardor.components.tree`.

New:

- `LanguageServer(command, root=, app=)`: an LSP client over stdio that fills the `CodeEditor` hooks (completion,
  hover, definition, diagnostics as you type). Linux and macOS.
- `App(store="name")`: `app.prefs.get/set` kept as JSON in the user's config folder; the theme mode is saved too.
- `open_url(url)` (http and https) and `MenuItem(href=)`.
- `export_page(path, on_done=)`: a PNG of the window, from a handler. Native only.
- `save_file` works in web mode: the file the handler writes becomes a browser download.
- `LineChart`, `AreaChart` and `BarChart` accept `None` as a missing sample: the line breaks there.
- `--theme light|dark|system` on the command line.
- `DataGrid(window=)`: copy, paste and range delete reach every row, not only the loaded ones (10,000 cells per
  operation); the grid returns to the top when the filter changes.
- Exported types: `Tone`, `AlertTone`, `ButtonVariant`, `AvatarSize`, `ChatRole`, `MenuEntry`, `TrayEntry`,
  `ThemeMode`, `Density`, `ToastPosition`, `Handler`.

Fixed:

- `Table` and `DataTable` flickered on every update: the old rows stay until the new ones arrive.
- `Number(min=, max=)` kept showing the typed value after Python clamped it; the same for `Input`, `Slider`,
  `Rating` and `InputOTP`.
- `DataView`: built records and search text are kept between renders (100,000 rows: a search keystroke from
  1.2 s to 43 ms).
- A `DataGrid` without `on_edit` drew every cell muted.
- The first chart colour had too little contrast in the dark theme.
- A disabled `MenuItem` no longer answers an event sent by the page.

## 0.0.40 (2026-12-21)

Breaking:

- Custom action children of a `ChatMessage` show on hover and focus, like the built-in bar (they were always
  visible). `ChatMessage(actions_visible="always")` keeps them.
- A code block has a header row with the language and the copy button, so it is about 1.5rem taller.
- `BlockEditor` drops `open` on a block that cannot fold instead of refusing the change.

New:

- `Tree`: `actions=` and `on_action` (a row menu), `menu=` and `on_menu` (right click, Shift+F10), `on_move` with
  `TreeMove(id, parent, index)` by drag or Alt+arrows, `variant="flush"` (rows like `NavItem`) and `max_height=`.
- `Chat(variant="flush", max_width=)`, `Workspace(variant="flush", tab_height=)`.
- `BlockEditor`: `gutter=`, underline (Ctrl+U) and highlight marks (`<u>` and `==` in Markdown), a path on `[[`
  and `@` suggestions, `on_create_link` to make a page from the query, and the public `BLOCK_FIELDS`.
  `NoteHeader(inset=, placeholder=)` lines up with the editor.
- `DescriptionList` takes components as values; `Item(inset=)`.
- `App(icon=)` sets the window and taskbar icon (`.ico` on Windows, `.png` elsewhere).
- `ChatInput(tools=[ChatToolOption(...)], on_tools=)` shows a menu of tools to tick, and `ChatInput(queue=True)`
  keeps sending while `loading=True` shows Stop.
- `ChatUsage(input=, output=, cache=, cost=, items=)` makes the ring a button that opens the numbers and what is in
  the context.
- `NavAction(item, action)` puts a row action beside a `NavItem`; `DropdownMenu(variant=, size=)`.
- The showcase has a menubar, and its Terminal page runs a real shell in native mode.

Changed:

- No component draws an accent bar on its left edge any more: quotes, calendar events, chat blocks, the outline and
  editor diagnostics use a tint or a dot.
- Every option, menu item and select trigger has a hover and a pointer cursor.

Fixed:

- Closing a window with `on_close` could freeze it ("not responding") when a message was on its way to the page.
- `notify` raised on Linux desktops where Qt could not build the D-Bus call; it now goes through `gdbus` and falls
  back to the tray and then to a toast.
- A `Table` fed a new but equal list on each render refetched and replaced every row on any click.
- An open `Popover` stays beside its trigger when the page around it moves.
- The `DataView` filter popover closed when the first filter was added, and a select open inside it was cut off.
- A `State` field typed with a name imported only under `TYPE_CHECKING` raised `NameError` on Python 3.14.
- A second `ardor.testing.capture` in one process crashed (Linux): each photo now runs in a child process, and
  `on_start` runs once.
- `SearchResults` count, the code copy label and the `CommandPalette` submit label come from the catalogue.
- `NavItem(grow=)` was ignored; `Properties` editors share one width; the `DataView` list has room around its rows.

## 0.0.39 (2026-12-21)

Breaking:

- Numbers, money and percentages follow `App(locale=)`, which defaults to `en`: tables, `DataGrid`, `DataView`,
  `TreeTable` and charts now show `$1,234.50` and `1,234.50` where they showed `R$ 1.234,50` and `1.234,50`, and a
  number typed in a grid cell is read the same way. Pass `locale="pt-BR"` for the old output. Dates stay
  `21/12/2026`.
- In a `DataView` formula a date field arrives as a date and a multi-select or relation as a list (they were text).
  Comparing a date with ISO text still works.

New:

- `App(locale=, labels=)`: `Locale` (presets `en`, `en-US`, `en-GB`, `pt-BR`, `es`, `de`, `fr`), `format_number`,
  `format_money`, `format_percent`, `format_date`, `format_time`, `format_datetime`, `parse_number`, the effect
  `set_locale`, `t(key)` and `label_keys()`. Every text of the library is one catalogue key; pt-BR ships, other
  languages go in `labels=`.
- `PdfView`, on bundled pdf.js 5.7.284 (about 520 KB more in the wheel): pages, zoom, search, `on_select`
  (`PdfSelection`, per page in `.pages`), `highlights=` (`PdfHighlight`, reachable by keyboard) and the effects
  `pdf_goto` and `pdf_find`.
- `notify(title, text, on_click=, on_result=)` sends a system notification, and `App(tray=Tray(...),
  close_to_tray=)` adds a tray icon with a menu (Linux; a toast elsewhere).
- Charts: `on_pick` (`ChartPick`), `selected=`, `dashed=` comparison series, `chart_svg` and the effect
  `export_chart` (PNG or SVG).
- `Diff`: `on_accept`, `on_reject` and `resolved=` per hunk (`DiffHunk`), line comments (`on_comment`,
  `DiffComment`) and `apply_hunks(before, after, accepted)`. Changes up to three lines apart are one hunk.
- `DataView`: `timeline`, `form` and `chart` views (`ViewSpec`), `DataField(required=)`, `aggregate_records`,
  date and list functions in formulas (`today`, `days`, `add_days`, `year`, `month`, `day`, `weekday`, `contains`,
  `join`), and `min`, `max`, `earliest` and `latest` rollups over dates.
- `DataGrid(window=)`: above 500 rows only the rows in view are on the page (fixed row height); a filter over
  100,000 rows sends about 100 bytes.
- `BlockEditor`: synced blocks (`Block.ref`, `sources=`, `on_source=`), and the pdf block opens a `PdfView`.
- `TreeTable` rows load their children on demand (`has_children=`, `loading=`).
- `release_upload(path)` deletes a `read=True` upload and returns its bytes to the quota; uploads nobody claimed
  expire after 30 minutes.
- `Terminal`: Ctrl+F6 and Ctrl+Shift+F6 leave the terminal by keyboard.

Fixed:

- Typing in a large `BlockEditor` no longer sends the whole document back (was about 160 KB a key at 2,000
  blocks).
- `MarkdownEditor` live mode: the arrows reach the fence line of a code block, and Select all includes the first
  marker.
- `CodeEditor` hooks accept a bound method of a list item.
- Numeric column headers align with their cells.
- `--dev` reloads the main script through `importlib`.
- An async handler no longer overwrites what another event wrote between two of its awaits.
- Windows: `--web` serves `.js` and `.mjs` as JavaScript whatever the registry says (pdf.js did not load), a
  `file:///C:/...` address works in `PdfView`, and `tzdata` is installed for `Locale(time_zone=)`.

## 0.0.38 (2026-12-21)

Breaking:

- `WorkspaceLayout` is a tree: `WorkspaceLayout(root)` of `WorkspaceSplit(direction, children, sizes=())` and
  `WorkspacePane`. `WorkspaceLayout(panes, direction, sizes)` becomes `WorkspaceLayout.flat(panes, direction, sizes)`;
  `layout.direction` and `layout.sizes` are gone. The change event carries `{"root": ...}`.
- `Whiteboard` accepts a pasted or dropped image of about 641 KB at most (was 2 MB), in both modes, so one always
  fits a web request. A larger image the app already holds still loads.

New:

- `Workspace` panes split in both directions, up to 8 panes and 4 levels; `split(layout, doc_id, direction)` splits
  only the pane that holds the document.
- `Terminal`, on bundled xterm.js 5.5.0 (about 72 KB more in the wheel), with `on_input`, `on_resize` and the effects
  `terminal_write`, `terminal_clear` and `terminal_focus`. Output skips the state and the diff, and is kept per key so
  a hidden or remounted terminal shows it again.
- `CodeEditor`, on bundled CodeMirror 6 with 15 languages (about 326 KB more in the wheel): bound text, `language=`
  by name or file name, `on_save`, `on_cursor`, `diagnostics=` (`CodeDiagnostic`), the effects `code_goto`,
  `code_select` and `code_focus`, and the hooks `on_hover`, `on_complete` and `on_definition`.
- `QRCode`, `qr_matrix`, `qr_svg` and `wifi_qr`: a pure-Python encoder (versions 1 to 40, levels L, M, Q, H), drawn as
  SVG.
- `export_png(shapes, name=, scale=, theme=)` saves the board as a PNG in any mode, with no Qt: a save dialog in
  native mode, a download in `--web`.
- `App.post(handler, value, key=)` queues a handler from any thread or asyncio loop; `key=` replaces a post still
  waiting.
- `send(key, name, data)` reaches a mounted `JsComponent` through its `receive(el, name, data)`, with no state or
  diff.
- `chat_append(key, delta)` and `chat_append_end(key)` stream text into a `ChatMessage` without rendering Markdown
  per token. `cancellable(key)` in an `async def` handler lets `cancel(key)` stop it.
- `DataView(on_add=, on_delete=, on_views=, week_start=)`: new and deleted rows, nested AND/OR filters
  (`FilterGroup`) with conditions per field type and relative dates, up to 5 sort keys, and columns hidden, resized
  and reordered per view (`ViewSpec.hidden`, `widths`, `order`). `Kanban(on_add=)`.
- `records_to_csv` and `csv_to_records`. The query engine is public for code with no view: `read_records`,
  `apply_query`, `group_records`, `rollup_values`, `evaluate_formula`.
- A rollup reads a formula column of the related table (`DataField(to_fields=)`); a cycle shows `#CYCLE`.
- `BlockEditor`: several blocks selected at once (delete, duplicate, copy, cut, paste, drag, indent), the block types
  `file`, `audio`, `video`, `pdf`, `bookmark` and `equation` with `on_open=`, `on_blocks(state, changes)` with
  `BlockChange` per block, and `root=` / `on_root=` to focus one block and its children. Documents hold up to 2,000
  blocks. Columns survive `blocks_to_markdown` and back.
- `TreeItem(icon=, has_children=, loading=)`: an icon per item and children loaded on demand.
- `Workspace(keep_alive=True)` keeps inactive documents mounted, so scroll and caret survive a tab switch.
- `FileUpload`, `FileDrop` and `ChatInput` take `read=True, max_read=`: in `--web` the page uploads the file and the
  handler gets a real path, as in native mode.
- `App(workers=4)`; file dialogs have their own threads. `ardor.testing.capture(app, path, page=, theme=, before=)`
  and `--page NAME`. `keys=` and `Tester.press` accept `Cmd`, `Win`, `Control` and `Option`.
- `GridColumn(format="money", align=)` and `DataField(format="number" | "money" | "percent")` for rollups and
  formulas, which now align as numbers.

Changed:

- `Whiteboard` sends only the fields that changed, so a board with images no longer hits the 1 MB web limit on
  each move.
- `BlockEditor` sends only the blocks that changed. Esc selects the block, so leaving the editor by keyboard is Esc,
  Esc, Tab. Ctrl+K in `BlockEditor` and `MarkdownEditor` opens the link prompt only, not the app's palette.
- `MarkdownEditor` live mode is a rich editor: proportional font, headings at their size, lists, tasks and code drawn
  as they look, and the markers shown only on the caret's line. It has its own undo (200 steps).

Fixed:

- An `async def` handler no longer overwrites what an event wrote between its start and its first `await`.
- `on_toggle` and `on_pick` of a `Tree` run on the state that owns the handler.
- A message's text selection survives when another prop of the chat changes.
- `--dev` warns when the folder has no project file to watch.
- `/media` in `--web` answers byte ranges, so audio and video can seek.
- `Popover` and `DropdownMenu` update their `aria-label` after creation.
- `SortableList` no longer scrolls the page when an item is dropped with the pointer.

## 0.0.37 (2026-12-21)

New:

- `Whiteboard`: connectors (a line or arrow attaches its ends to shapes and follows them), the shape types `frame`,
  `image` (paste or drop), `markdown`, `file` (`on_open=`) and `embed` (`Whiteboard(shapes, *children)` puts any
  component on the board), groups (Ctrl+G), layers with lock and hide, and a layers panel. `snap_connectors(shapes)`
  for boards written in code.
- Whiteboard export: `shapes_to_svg`, `shapes_to_canvas` / `canvas_to_shapes` (JSON Canvas 1.0; `canvas_losses`
  lists what the format cannot hold) and `shapes_to_png` / `shapes_to_pdf`, which need Qt (native mode on Linux)
  and raise `RuntimeError` elsewhere.
- `BlockEditor`: toggle, table, image and columns blocks, strikethrough and colour, page links (`[[`) and mentions
  (`@`) with `pages=`, `mentions=`, `on_open_page=` and `previews=` (a card on hover). `block_links` and
  `block_outline` read a document.
- `Outline`, `Backlinks`, `backlinks`, `link_graph` and `markdown_outline`. `Markdown` headings now carry an `id`.
- `DataView`: the same rows as table, board, list, gallery or calendar, with shared search, filter, sort and group.
  `DataField` types `relation`, `rollup` and `formula`; a formula is a function or a text such as `hours * rate`,
  run by a closed evaluator (`formula_error` says why a text is not valid).
- `EventCalendar` (month and week, draggable events), `Gantt` and `Workspace` (document tabs in split panes).
- `MarkdownEditor`: Markdown source with live, source, split and preview views.
- `NoteHeader`, `Properties`, `EmojiPicker`, `TagList`, `SearchResults`, `text_stats`, `search_documents`,
  `search_snippets` and `count_tags`. `Breadcrumb` items take a menu. `DataGrid(on_open=)`.

Changed:

- The showcase is organized in folders (`components/`, `shell/`, `data/`, one page per file) and the `admin` and
  `projects` examples are packages: `uv run python -m examples.admin`.
- A whiteboard image `src` that points to a local file is accepted from the page only when the board already has it.

## 0.0.36 (2026-12-20)

Fixed:

- Linux (Qt): the app could abort with "Cannot make QOpenGLContext current in a different thread" some time after a
  window closed (an extra window or the DevTools inspector). pywebview left the closed window to Python's garbage
  collector, which could free it outside the GUI thread; it is now deleted by Qt right after it closes.

## 0.0.35 (2026-12-20)

New, for LLM chats:

- `ChatInput(target, *controls)`: components in the composer's bottom row (model and effort `Select`, a `Toggle`).
- `ChatInput(commands=, mentions=, on_command=, on_mention_query=)`: a list opens above the field on `/` (start of
  the text) and `@` (start or after a space), filtered as you type, with the keyboard.
- `ChatUsage(used, total)`: context ring with "12.4k of 200k tokens (6%)".
- `ChatMessage(meta=)` (model, tokens, time), `pending="Searching…"` (a status line instead of the dots),
  `streaming=True` (caret), `version=(2, 3)` with `on_version`, and `attachments=`.
- `ChatSources((title, url), ...)`: numbered source chips.
- `ChatTool(status="waiting", on_approve=, on_deny=)`: Allow and Deny before a tool runs.
- Showcase: the "Assistant" page puts it all together on a fake model.
- `Kanban(on_open=)`: a click or Enter on a card calls the handler with the card.

Fixed:

- `Kanban`: dropping a card with the mouse no longer scrolls the page.

## 0.0.34 (2026-12-20)

New:

- `--dev`: page errors (uncaught, rejected promises, `console.error`) also go to the Python terminal, with the
  stack. Works in the native window and on `--web`.

Changed:

- Linux (Qt): the mouse wheel scrolls smoothly instead of jumping in steps.

## 0.0.33 (2026-12-20)

New:

- `NavItem(badge=)`: a count or short text beside the label; a dot on the icon when the sidebar is collapsed.
- `window("hide")` and `window("show")`: with `keep_open()`, closing can hide the window instead.
- `media_url(path)` and `App(media=[folder, ...])`: a page can load a local file (`<audio>`, `<video>`, `Image`)
  from the allowed folders only. On `--web` the URL carries the run's token; there is no `Range` support.
- `ChatMessage(markdown=False)`: the body as plain text.
- Cut text (`Text(truncate=True)`, the description of `Item`) shows the whole text on hover.

Fixed:

- Icon-only `Button` and `Toggle`: the `aria-label` now follows the tooltip when it changes.

## 0.0.32 (2026-12-20)

New:

- `CommandPalette(on_query=, on_submit=, submit_label=)`: the typed text reaches Python, and Enter with no match
  can submit it.
- `MenuItem(key=)`: a stable event key instead of the position.
- `open_path` and `reveal_path` effects: open a file or its folder with the system.
- `focus_window()` effect and `keep_open()` inside `App(on_close=)` to cancel closing.
- `Scroll(on_scroll=)` and `Log(on_scroll=)` receive a `ScrollEvent(top, at_top, at_bottom)`.
- `App(toast_position=)`.
- `SidePanel`: one panel resized by its inner edge, in pixels.
- `Resizable(stack_below=)`: panels stack below a width.
- `Appearance(labels=)`, `Switch(aria_label=)`, `Code(tokens=)`.

Changed:

- Everything is in English: docs, examples, showcase, built-in labels, error messages and comments.
  Month and weekday names are English; date order (day/month/year), `format="money"` and the `cpf`, `cnpj`
  and `cep` masks did not change.
- Mermaid and Leaflet ship inside `pyardor`. The `mermaid`, `map` and `all` extras and the `ardor-mermaid` and
  `ardor-leaflet` packages are gone; `vendor.require` too.
- Buttons, inputs and selects have no shadow; the outline button uses the input border color.
- `Tabs` leaves no gap under the list when the panel is empty.
- Showcase: the fixed pages are `home` and `settings`; `SHOWCASE_OPEN` takes `themes`, `shortcuts` or `palette`.
- Examples: `painel.py` is now `panel.py`.

Fixed:

- `Appearance`: the checked option showed two focus rings.

## 0.0.31 (2026-12-20)

New:

- `BlockEditor`: block text editor (paragraph, headings, lists, task, quote, code, notice,
  divider), with a `/` menu, markdown shortcuts, drag to reorder and `blocks_to_markdown` /
  `markdown_to_blocks`.
- `DataGrid`: editable grid with a type per column (`GridColumn`: text, number, checkbox, select, multi,
  date, link), spreadsheet keyboard, range, TSV copy and paste; each edit arrives validated in `GridEdit`.
- `Whiteboard`: infinite board with shapes, arrows, pencil, text, notes, pan, zoom and undo.
- `FlowEditor`: nodes joined by cables (`FlowNode`, `FlowEdge`, `FlowChange`), minimap, keyboard linking,
  `palette=` to create nodes and `auto_layout`.
- `Graph`: force graph on canvas (`GraphNode`), with a keyboard list beside it.
- `ardor-demo`: the showcase now ships inside the package (`ardor.showcase`);
  `uvx --from "pyardor[qt]" ardor-demo` opens it without cloning. `uv run ardor-demo` runs it in the repository.
  `uv run python examples/showcase` no longer exists.
- A component type can define `removed(el)` in JS: it runs before the node leaves the page.
- On PyPI the package is called `pyardor` (`ardor` is not accepted there): `pip install 'pyardor[qt]'`. The import
  is still `import ardor`.
- Mermaid and Leaflet are no longer separate packages or extras: they ship inside the package
  (`src/ardor/libs/`) and load only when a `Mermaid` or `Map` appears.
- Publish CI: a version tag builds and publishes `pyardor` to PyPI by Trusted Publishing
  (`.github/workflows/publish.yml`).

Fixed:

- `Select` and `Combobox` mark the chosen option with a check (in multi mode you could not see what was
  chosen); the placeholder goes away when there are chips.
- `SortableList` drags by pointer: native drag froze the Qt window.
- `Calendar` and `DatePicker`: month and year use the lib's Select, not the system `<select>`.
- `Empty` inside `Card` does not draw the dashed frame.
- In web mode, a change the server refuses or that does not arrive shows a notice instead of vanishing.

## 0.0.30 (2026-12-20)

Closes what the 0.0.29 audit had left out.

New:

- `async` handler on a list item (`on_click=item.save`): writes at each `await` and finds the item again by
  identity if the list changes midway; if the item leaves the list, the handler stops with an error.
- `Input(mask=)` accepts a tuple of masks, from shortest to longest; `phone` now accepts landline and mobile,
  and there is the `cpf_cnpj` shortcut.
- `Drawer(content=)`: width of the content column (`sm`, `md`, `lg`, `xl`, `full`).
- `TreeTable` without `expanded` bound to a field opens and closes by itself on the page.
- `Diff` says in the header when only the line endings changed (CRLF and LF, or the break at the end of the file).

Security:

- Dropped file: the native transport only delivers a path that the system passed in a real drag; a
  `drop` forged by a script in the page, with any path it wanted, is ignored.
- `Image` and `Avatar` refuse `src` on `localhost`, on the internal network or with a scheme other than `http(s)`,
  `file:` or `data:image/…` (`trusted=True` allows it); the remote image goes without `Referer`.

## 0.0.29 (2026-12-20)

Independent review and audit of what came in since 0.0.25.

New:

- `Kanban(filter=)`: hides cards without removing them from the data; the move's `index` counts across the whole column.

Security:

- `highlight` (used by `Code`, `Diff` and `Markdown` code blocks) returns without highlighting for a line above
  2 thousand characters: a huge line with an unclosed quote froze the session for seconds.
- `Diff`: `difflib` with `autojunk` above 2 thousand lines and intra-line marks only up to 200 characters per line
  (8 thousand repeated lines took 17 s; now 0.03 s).
- `--dev` no longer turns on the DevTools by itself (they open a debug port on localhost): use `ARDOR_DEVTOOLS=1`.
- A list of choices coming from the page that is larger than the options is refused.

Fixed:

- `FileUpload` and `ChatInput`: a system file with `\` or an invisible character in its name froze the screen on the
  next draw; so did a state list with more than 10 files. `accept` is case-insensitive.
- `TimePicker`: `on_change` receives an already validated `time` (before, the raw text); a `step` that does not divide 60
  disabled hours; a value refused by Python goes back to the previous one on screen.
- `Input(mask=)`: a value stored without punctuation is put into the mask when shown (before, it raised `ValueError`);
  Delete before a literal erases the next digit.
- `Tour`: Esc and arrows work after clicking the background; removed from the tree while open, it releases its listeners.
- `TreeTable`: with the selection on a collapsed row the table is still reachable by Tab.
- `TransferList`: a move refused by Python goes back on screen; a repeated `value` does not duplicate an item.
- `Diff`: opening a fold does not lose focus. `Kanban`: a non-text id raises `ValueError`; a long word
  wraps inside the card. Submenu: the timer is cancelled when the menu closes.

## 0.0.28 (2026-12-20)

New:

- `TreeTable` (`TreeRow`): table with tree rows, with the `Table` columns and the tree grid keyboard.
- Example `examples/projects.py`: project manager with `Kanban`, `TransferList`, `Diff`, `FileUpload`,
  `TimePicker`, mask and `Tour`.

Fixed (found while building the example):

- `Kanban`: the columns shrink before the board scrolls sideways (four columns fit in 1280 px).
- `AvatarGroup`: the initials are no longer covered by the neighbor; the "+N" gets focus and shows the tooltip.
- `TransferList`: the two panels have the same height and a long title does not break the line.
- `DatePicker` and `TimePicker` no longer overflow the cell in a narrow `Grid`.
- File size in MB with one decimal ("1.4 MB" instead of "1 MB").

## 0.0.27 (2026-12-19)

New:

- `TimePicker`: time typed (`hh:mm`) or chosen in scrollable columns; `step=`, `min=`/`max=`, `hour12=`,
  `seconds=`, `clearable=`. The state stores `datetime.time`.
- `Input(mask=)`: typing mask (`0` digit, `A` letter, `*` any) and the shortcuts `cpf`, `cnpj`,
  `phone`, `cep` and `date`; `unmask(text)` returns only letters and digits.
- `Diff`: difference between two texts, unified or side by side, with syntax highlighting, the changed part
  marked inside the line and equal blocks folded. Computed in Python with `difflib`.
- `AvatarGroup`: overlapping avatars; those beyond `max=` become "+N" with the names in the tooltip.

Fixed:

- `Kanban`: scrolling the page in the middle of a drag no longer misaligns the card's drop.

## 0.0.26 (2026-12-19)

New:

- `FileUpload`: dashed drop-or-choose area for files, with the list of chosen ones; `accept=`,
  `max_size=` and `multiple=` checked in Python.
- `TransferList`: two lists with check, search on each side and move between them; full keyboard.
- `Kanban` (`KanbanColumn`, `KanbanCard`, `KanbanMove`): cards dragged within a column and between columns,
  by mouse or keyboard, with a screen reader announcement.
- `Tour` (`TourStep`): guided step by step that cuts out the step's element and puts a bubble beside it.
- `Drawer` gained `size=` (maximum height) and `dismissable=False`, like `Dialog` and `Sheet`.

Fixed:

- A submenu no longer closes when the mouse goes diagonally toward it across other items.
- A `ChatInput` attachment name with `/`, `\`, `..` or a control character is refused.

## 0.0.25 (2026-12-19)

New:

- `--headless` and `--screenshot` on Windows (off-screen window, screenshot through WebView2) and on macOS (transparent
  window, screenshot through WKWebView). Before, Linux only.
- CI on GitHub Actions: lint, types, `bandit`, `pip-audit`, pytest on Linux, Windows and macOS (Python 3.14 and
  3.15) and the window tests on all three.

Fixed:

- `--web` took seconds to start on macOS (reverse DNS lookup by the HTTP server).
- Windows: the dropped-file listener failed to register when WebView2 was not responding yet.

## 0.0.24 (2026-12-19)

Security (audit):

- **Critical, native window:** the page reached `os.system` through the pywebview bridge (chained `getattr` on the
  `js_api` object, with no block on `_`). The bridge is now three functions exposed by exact name, with no object to
  walk.
- An outside link (`Html`, `Element`) no longer navigates inside the app window, where the destination site would receive the
  bridge; it opens in the system browser. `<form action>` does not submit.
- `Markdown`: header and link regexes with cubic and quadratic cost froze the app with 2 KB of text; now
  linear.
- `Html`: a value inside an unquoted tag (`class=item-{x}`, `href = {x}`, `<div {x}>`) raises
  `ValueError`; there the escape did not prevent creating attributes.
- `Input`, `InputGroup` and `Switch` bound to a field refuse a value of the wrong type coming from the page.
- Clipboard only for the app itself (local file).
- `--web`: refuses a `Host` that is not 127.0.0.1/localhost (DNS rebinding), `nosniff` and
  `frame-ancestors 'none'` on the static files, a per-connection timeout, negative `Content-Length` and non-ASCII token
  handled.
- `bandit` and `pip-audit` in the `dev` group.

## 0.0.23 (2026-12-19)

New:

- `ChatInput`: attachments (`attachments=`, `on_attach=`, `on_remove=`) with a clip, image paste and file drag;
  sends with an attachment and empty text.
- `ChatMessage`: ready-made actions `on_copy=`, `on_retry=`, `on_edit=` (the user's message becomes a field) and
  `on_feedback=` with `feedback=`.
- `Chat`: button to go back to the end; a new user message always goes to the end.
- `ChatThinking` (collapsible reasoning), `ChatTool` (tool call with status, input and output) and
  `ChatSuggestions` (suggestion chips).

Fixed:

- Outside Linux the native window imported Qt when loading the page; the network and clipboard
  permission now runs only on Qt.
- Light theme: border of unchecked (and disabled) checkbox and radio is visible; a focused menu item has no
  double outline.

## 0.0.22 (2026-12-19)

New:

- Menus (`DropdownMenu`, `ContextMenu`, `Menubar`): `MenuSub` (submenu), `MenuCheck` (check without closing the menu),
  `MenuRadio` (single choice) and jump to an item by typing its letter.
- `DataTable`: the column menu lists its values with checkboxes (one or several; `TableState.picks`) and
  shows the sort order as two icons beside the search. Moving a column is just a drag: the header has a dotted
  handle, the column follows the pointer and the neighbors slide. The "move" items left the menu.
- `Table`: `facets=`, `picks=` and `on_picks=`.
- `Tooltip`: positioned by the page (not clipped, flips sideways when there is no room), `align=`, `delay=`, Esc closes.
- `Dialog` and `Sheet`: `size=` and `dismissable=False`.
- `Input`: eye on the password, `clearable=`, `icon_right=`, `readonly=`, `max_length=`, `autocomplete=`.
  `InputGroup(debounce=)`.
- `RadioGroup`: `orientation="horizontal"` and a description per option. `ToggleGroup`: arrows, Home and End.
- `Slider`: `show_value=` (value over the thumb) and `orientation="vertical"`.
- `Select` and `Combobox`: groups with a label, disabled option, a list that follows `options`. `Select(size=,
  max_height=)`; `Combobox(allow_create=, loading=)`.
- `Calendar` and `DatePicker`: `mode="range"`, month and year selectors, a "Today" button, `first_day=`; `DatePicker`
  accepts typing `dd/mm/yyyy`. `ColorPicker`: field to type the hex.
- `Tabs`: tab with an icon, disabled tab, `orientation="vertical"`, `variant="line"`.
- `Stepper`: `on_change=` (clickable steps), `orientation="vertical"`, `error=`.
- `Carousel`: dots, drag, `autoplay=`. `Timeline`: icon and tone per event.
- `List`: `disabled=`, PageUp/PageDown and search by letter.

Fixed:

- Dragging a table column used native drag and drop, suspected of freezing the window on Wayland; it now uses
  pointer events.
- `Calendar` and `DatePicker` validate `min`/`max` in Python.

## 0.0.21 (2026-12-19)

New:

- Chat: `Chat` (scrolls and follows the end, unless the person scrolls up to read), `ChatMessage` (roles `user`,
  `assistant` and `system`, Markdown with code block, avatar, name, time, `pending=`, actions below) and
  `ChatInput` (Enter sends, Shift+Enter breaks the line, `loading=` swaps send for stop with `on_stop=`).
- `DataTable`: holding and dragging a header moves the column; the header opens a menu with ascending and
  descending order, search only in that column, move and hide. `TableState` gains `order` and `filters`.
- `Table`: `order=`, `on_reorder=`, `filters=`, `on_filter=` and `on_hide=` (the same header, with the state in
  the app's hands).
- `Popover` and `DropdownMenu`: `side=` and `align=`; with no room on the requested side the panel flips to the opposite.
- `Accordion(single=True)`: opening a section closes the others.
- `Alert(on_close=)`: close button.
- `Progress(label=, show_value=)`: a name for the screen reader and the percentage beside it.
- `Tags`: a comma and pasting text with commas create tags; typed text becomes a tag when leaving the field.

Fixed:

- `Avatar`: an image that fails to load falls back to the initials.
- `Rating`: the left arrow reaches zero.
- `Log`: does not pull to the end when the person scrolled up to read.
- Fields: help and error are tied to the control by `aria-describedby`.

## 0.0.20 (2026-12-19)

New:

- `Tooltip(side=)`: `top` (default), `bottom`, `left` or `right`.
- `navigate(1)` redoes what `navigate(-1)` went back from; the mouse side buttons (back and forward) walk
  the page history.
- Syntax highlighting: bash marks the command and the options; python and js mark calls and named arguments;
  a keyword gets its own color.
- Everything clickable shows the hand cursor; thin scrollbar, in the theme color.

Fixed:

- Text in the native window could not be selected or copied (pywebview turns selection off by default).
- The copy button did not copy in the native window and raised a pywebview error with PySide6: the clipboard
  permission request is now answered by the lib.
- `Map` without tiles and a blank image by URL in the native window: Qt blocked the network for a local page.
- Toast: the tone goes in a colored icon, with no stripe on the left border.
- `Tooltip` uses the `--popover` colors, with a border, in light and dark.
- `prompt()`: the field uses the standard `Input` box; an `Input` inside a `Dialog` does not get a double border.
- `CommandPalette` with a maximum height of 26rem and a shorter search field.
- Disabled is visible on `Input`, `Number`, `TextArea`, `DatePicker`, `Slider` (track) and `SortableList`;
  unchecked `Checkbox` and `Radio` have a background in dark.
- Inline code in the title of `Alert`, `Banner` and other descriptions gets the code background.
- Language label aligned with the copy button in the code block.
- Showcase: demos of `Popover` (the control changes a visible layer) and `JsComponent` (centered).

## 0.0.19 (2026-12-19)

New:

- Enter and exit transitions (fade, zoom, slide) on `Dialog`, `Sheet`, `Drawer`, `Popover`, menus,
  `HoverCard`, `Tooltip`, `Select`, `Combobox`, `CommandPalette`, toast, `Alert` and `Banner`; animated height on
  `Accordion` and `Collapsible`; fade when switching tab and page; `Sidebar` with animated width. Variables
  `--duration-fast`, `--duration-base`, `--duration-slow` and `--ease-out`. A custom JS type leaves animated with
  `leave: true`.
- Syntax highlighting: richer python (decorator, function name, constants, f-string) and html, css, toml,
  yaml and sql. `true`, `false` and `None` move from class `tk-k` to `tk-b`.
- Showcase: 35 demos now really work (the state changes, the result shows up).
- In dev mode, a patch for a node that does not exist warns in the console.

Fixed:

- `Table` and `DataTable`: the rows go to the edge; no loose dividers in the header.
- Links in `Alert`, `Banner` and other descriptions use the primary color.
- `Page(height=)` works inside a `Column`; `DatePicker` trigger aligned left; `Pagination` ellipsis
  centered; `Combobox` with the `Select` arrow; disabled `Tags` fades; `Toolbar` follows the parent's
  alignment; `InputGroup` at the height of `Input`; `Fieldset` spacing; outline button in dark.
- The active sidebar item is no longer behind the pinned footer.
- The Qt `qt.qpa.wayland.textinput` warning is silenced.

## 0.0.18 (2026-12-19)

API break:

- `Sidebar(on_toggle=)` and the internal button are gone: put `SidebarTrigger(S.collapsed)` in the header.

New:

- Several windows on the same state: `App(windows={...})`, `open_window`, `close_window`, `window_open`.
- Frameless window: `App(frameless=True)` and `TitleBar`; `window("toggle_maximize")`.
- `SidebarTrigger`; the collapsed bar shows the logo; `SidebarFooter` is pinned to the end.
- `Kbd("Ctrl+K")` draws one chip per key with "+", also in menus, palette and `SearchButton`.
- `Popover(open=, variant=, size=)`.
- Showcase: themes and shortcuts become floating panels; Shortcuts and Settings at the end of the bar.

Fixed:

- After opening a `DataTable`, every following page was empty: the rows used the nodes' `data-id`
  attribute and the cleanup deleted live nodes.
- `Page` goes back to the top when switching page.
- Patches go out before the actions (`navigate`, `open_window`), in the right order.
- The showcase `raw` page opens.

## 0.0.17 (2026-12-19)

API break:

- `Split` removed: use `Resizable(a, b, sizes=(68, 32), minimum=..., orientation=...)`.
- `ItemActions`, `ItemContent`, `ItemDescription`, `ItemMedia` and `ItemTitle` are no longer public:
  `Item(title=, description=, media=, actions=)` covers it.

New:

- `Fit({0: narrow, 720: wide})`: switches the arrangement by the container's own width.
- `--dev` reloads on save, keeping the state when the `State` fields did not change.
- Dropping a file on `FileDrop` (native); `Tester.drop`.
- Inline Markdown in the title and description of `Empty`, `PageHeader`, `Dialog`, `Sheet`, `Drawer` and `Item`.

Fixed:

- `Input` and `TextArea`: a late echo from Python no longer rewrites the field during very fast typing.
- Leak of ~0.3 KB per message in the native transport (pywebview's `evaluate_js` keeps a callback
  per call); it now uses `run_js`.

## 0.0.16 (2026-12-19)

- `Button(to=)` navigates to a page (`to=-1` goes back).
- `ThemeToggle(on_change=)`: runs after switching the theme and receives "light" or "dark".
- `Appearance(on_change=)` receives the already validated `Look` (before, the raw dict from the page).

## 0.0.15 (2026-12-19)

- `Separator(orientation="vertical")`, `Avatar(size=)`, `ToggleGroup(required=True)`.
- Descriptions accept inline Markdown (code, bold, italic, http/https/mailto link) in `Alert`,
  `Switch`, `Card`, `Fieldset`, `InputGroup` and form fields. Text without markup comes out the same.
- The sidebar scrolls to the active item.
- `width=`/`height=` as digit-only text (`"18"`) count as a number.
- Showcase: navigation by `to=`, theme with a single source, own page for the `alert` effect.

## 0.0.14 (2026-12-19)

- Lib showcase in `examples/showcase`: 127 pages (all components and effects), demos with Preview and
  Code, properties table, Ctrl+K, live theme.
- `current_page()` works inside a handler.
- `Markdown` without extra margin at the start and end.
- Big renderer and chart files split by topic, with no behavior change.

## 0.0.13 (2026-12-19)

- Declared pages: `App(pages=, layout=, start=)`, `Outlet`, `navigate`, `current_page`; `to=` on `NavItem`,
  `Link`, `MenuItem`, `NavLink` and `Breadcrumb`. `admin.py` uses it.
- `async` handler works in sub-states.
- `debounce=` on `Input` and `TextArea`.
- Wide charts: text and stroke stay at normal size instead of growing with the width.

## 0.0.12 (2026-12-19)

- `LineChart`, `AreaChart` and `BarChart` with `aspect=` (width:height): a shorter chart in a wide card.
- `Header` without a title: the actions take the row and `Spacer()` pushes the rest to the right.
- `Appearance(heading=False)` removes the panel title.
- `Skeleton` visible in the light theme.
- `Mermaid` diagrams with the theme's colors and font, in light and dark.

## 0.0.11 (2026-12-19)

- `Banner`, `Fieldset`, `DescriptionList`, `RelativeTime` and `FileDrop` (click opens the file dialog).
- Fixed the native scenario of the input gallery, broken by the 0.0.10 tabs.

## 0.0.10 (2026-12-19)

- Example `admin.py`: complete store dashboard (overview, orders, customers, report, settings).
- Examples polished by screenshot in both themes; galleries split into tabs; `logs.py` ignores the lib's options.
- New screenshots in `docs/img` (`admin`, `datatable`, `charts`).

## 0.0.9 (2026-12-19)

- `Mermaid` and `Map` (+ `Marker`), with the libs in extra packages: `ardor[mermaid]`, `ardor[map]`, `ardor[all]`.
  The base package carries neither mermaid nor Leaflet; the lib loads only when the component appears.
- The ` ```mermaid ` block of `Markdown` becomes a diagram.
- The repository becomes a uv workspace with `packages/ardor-mermaid` and `packages/ardor-leaflet`.

## 0.0.8 (2026-12-19)

- `DataTable` + `TableState`: shadcn's ready-made table (filter, column menu, sorting, checkbox
  selection, pagination, row actions); filter and sorting run in Python.
- `TableColumn` with `format=` (number, money, percent, date, datetime or a function), `align=` and `badge=`;
  resizable columns; example `datatable.py`.

## 0.0.7 (2026-12-19)

- Charts in the shadcn style: `AreaChart`, `PieChart` (with `donut=`) and `RadialChart` are new; `LineChart` and
  `BarChart` with several series, `legend=`, tooltip, `horizontal=` and `stacked=`; colors `--chart-1..5`;
  example `charts.py`.
- `ButtonGroup`, `InputGroup`, `Item` + `ItemGroup` and `Resizable`.
- Effects `choose` and `cancel` (`background` returns the task's key); `App(on_close=, confirm_close=)`.
- Native tests run without appearing on screen (`ARDOR_SHOW=1` shows the windows).

## 0.0.6 (2026-12-19)

- Headless mode: `--headless` runs the native window without showing it and `--screenshot FILE.png` saves a screenshot and
  closes (Linux with Qt); `--size WxH`; `tools/screenshots.py` redoes the README screenshots.
- `Markdown`: safe subset, converted in Python (headings, lists, quote, http/https/mailto links,
  code blocks).
- `Code(lang=)` with syntax highlighting for python, js, json and bash, and a copy button.
- README with architecture (mermaid), decisions, project status and future plans; screenshots of the examples.

## 0.0.5 (2026-12-18)

- Final name: the lib goes from `leve` to `ardor` (package, imports, `ARDOR_NO_BROWSER`, the
  `X-Ardor-Token` header, `ardor.css`).
- `LICENSE` file (MIT) and this changelog.

## 0.0.4 (2026-12-18)

- App frame: `Appearance`/`Look` (mode, base color, accent, radius, scale, animations), `SearchButton`,
  `CommandPalette` with groups, `Shortcuts`, `Fab`, `SortableList`, `Select` with `dot:<tone>`.
- Sidebar with logo, `SidebarGroup` and `SidebarFooter`; accents with AA contrast in both modes.
- `ThemeToggle` (moon/sun) and all the examples with it in the header; tasks with checkbox and filter.

## 0.0.3 (2026-12-18)

- `Calendar`, `DatePicker` with popover, `Drawer`, `HoverCard`, `Menubar`, `NavigationMenu` and `Carousel`.
- Compact mode (`App(density="compact")`) and dense dashboard parts: `Card` with `icon=`/`meta=`, `CardAction`,
  status dots in `Badge`/`Stat`, `info=` hint on every field, `PageHeader`.
- Example `painel.py`.

## 0.0.2 (2026-12-18)

- Look faithful to shadcn/ui (measurements, focus, drawn checkbox/radio/slider, Lucide icons in place of
  characters) and spacing fixes.
- Keyboard in the shadcn pattern (Ctrl+K, focus in the modal, shortcuts outside fields), Geist font and a packaging
  recipe for Linux.
- Sidebar collapsible to icon mode and example `logs.py`.

## 0.0.1 (2026-12-17)

- MVP: frozen state with a draft per event, view with `yield`/`with`, diff by key, async handlers.
- Transports: pywebview native window (no port) and a browser mode with the stdlib (`--web`).
- 74 components with the shadcn look, own HTML with t-strings, theme with a contrast warning and Lucide icons.
- `Tester` to test apps without a window and end-to-end tests in the native window (`pytest -m native`).
