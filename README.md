# ardor

[![lint](https://img.shields.io/github/actions/workflow/status/oornnery/ardor/lint.yml?branch=master&label=lint)](https://github.com/oornnery/ardor/actions/workflows/lint.yml)
[![test](https://img.shields.io/github/actions/workflow/status/oornnery/ardor/test.yml?branch=master&label=test)](https://github.com/oornnery/ardor/actions/workflows/test.yml)
[![release](https://img.shields.io/github/v/release/oornnery/ardor)](https://github.com/oornnery/ardor/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/pyardor)](https://pypi.org/project/pyardor/)
[![Python](https://img.shields.io/pypi/pyversions/pyardor)](https://pypi.org/project/pyardor/)
[![PyPI downloads](https://img.shields.io/pypi/dm/pyardor)](https://pypistats.org/packages/pyardor)
[![license](https://img.shields.io/github/license/oornnery/ardor)](https://github.com/oornnery/ardor/blob/master/LICENSE)

Desktop UI in Python with the shadcn look. The window is pywebview's, with no server and no port, and the same
app also opens in the browser with `--web`. You write the state and the view in Python and the lib does the rest:
events arrive as handlers, the screen changes by diff.

![Ardor component showcase in the dark theme: sidebar with all components, search and the Kanban page with preview and code](assets/images/showcase.png)

## Install

```bash
pip install pyardor
```

With uv: `uv add pyardor`. The import is `import ardor`. Needs Python 3.14+ (t-strings, PEP 750). The window is WebView2
on Windows, WKWebView on macOS and Qt WebEngine on Linux, where Qt is installed along (glibc 2.34 or newer on x86_64, 2.39 on ARM64).

The showcase shows each component with preview, variations and code. To open it without cloning the repository:

```bash
uvx --from pyardor demo
```

In the repository: `uv run demo` (`--web` opens in the browser).

## A first app

```python
from ardor import App, Button, Column, Row, State, Switch, Text, toast


class Counter(State):
    count: int = 0
    dark: bool = False

    def inc(self) -> None:
        self.count += 1  # inside a handler the state accepts assignment

    def reset(self) -> None:
        self.count = 0
        toast("Reset")  # effects are plain functions


def view(s: Counter):
    with Column(align="center", gap=4):
        yield Text(str(s.count), size="xl")
        with Row():
            yield Button("Reset", on_click=Counter.reset, variant="ghost")
            yield Button(icon="plus", on_click=Counter.inc, tooltip="Increase")
        yield Switch(Counter.dark, "Dark")  # bound to the field: reads and writes by itself


App(Counter(), view, title="Counter").run()  # --web opens in the browser
```

## How it works

- **State**: a `State` is a frozen dataclass. Each event gets a draft, runs the handler and freezes it again.
  Outside a handler, `s.set(field=value)` returns a copy. An error in the handler discards the draft.
- **View**: a function that takes the state and `yield`s components; `with Row():` opens a container.
  `yield sub_view(x)` also works. The whole view runs on every change and a diff by `key=` sends only what
  changed. `lazy(fn, *args)` reuses an expensive subtree.
- **Handlers**: `on_click=Dash.save` (a method of the class). For list items, `on_click=Dash.remove, value=item`
  or the item's own method, `on_change=item.toggle`. An `async def` handler writes the state at each `await`; with
  `cancellable(key)` on its first line, `cancel(key)` stops it.
  The handler gets the value of the event in a parameter without a default: `def pick(self, value)`. One with a default
  (`value="none"`) would never be filled, so `on_change=` raises a `TypeError` that names it.
- **Controls with a value**: `Switch(Dash.dark)` binds to a class field, `Input(s.name)` to a `Field`, or
  `Slider(50, on_change=Dash.set_volume)`. A handler that stores nothing refuses the change: the control goes back to
  the value of the app (a text or number field when the person leaves it).
- **Effects** (inside handlers): `toast`, `confirm`, `prompt`, `choose`, `alert`, `background`, `cancel`, `every`, `stop_every`,
  `set_theme`, `copy`, `focus`, `scroll_to`, `open_file`, `save_file`, `pick_folder`, `set_title`, `window`, `open_window`, `close_window`, `window_open`,
  `quit_app`, `send`, `chat_append`, `chat_append_end`, `terminal_write`, `terminal_clear`, `terminal_focus`, `code_goto`,
  `code_select`, `code_focus`, `export_png`.
- **Your HTML/CSS/JS**: `Html(t"<p>{name}</p>")` escapes everything that comes from `{...}` and only accepts a
  Python function in `onclick=`; `App(css=[...], js=[...])`; `JsComponent` registers a new type in the renderer,
  and `send(key, name, data)` reaches its `receive(el, name, data)`
  (`examples/custom_html.py`). User CSS lives in `@layer user` and beats the lib's without `!important`.
- **Theme**: shadcn tokens (`theme.py`), `theme="light" | "dark" | "system"`, `tokens={...}` to change
  colors; contrast below AA becomes a warning in the log.

## Architecture

State, logic and diff stay in Python. The WebView only draws: it gets the tree once, then only the
patches, and sends events back. Only JSON passes between the two, and switching mode (native window or browser)
means switching the transport.

```mermaid
flowchart TB
  subgraph py["Python process"]
    direction LR
    session["Session<br/>queue, one event at a time"] --> handler["handler<br/>on the State draft"]
    handler --> state["new State<br/>frozen"] --> view["view(state)<br/>yield and with"]
    view --> diff["diff by key<br/>tree.py"]
  end
  subgraph tr["Transport: JSON only"]
    direction LR
    native["native: pywebview<br/>js_api + evaluate_js, no port"]
    web["--web: stdlib only<br/>SSE + POST, 127.0.0.1 + token"]
  end
  subgraph wv["WebView"]
    direction LR
    core["renderer.js<br/>mounts and applies patches"] --> kinds["kinds/<br/>one file or folder per group"]
    kinds -.-> css["ardor.css<br/>theme variables"]
  end
  py -- "mount and patch" --> tr
  tr -- "mount and patch" --> wv
  wv -- "ready, event, rows" --> tr
  tr -- "ready, event, rows" --> py
```

The life of an event, from the click to the DOM change:

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant JS as renderer.js
  participant T as Transport
  participant S as Session
  participant H as Handler
  U->>JS: click
  JS->>T: event(id, click, data)
  T->>S: enters the queue, one event at a time
  S->>H: calls the handler on a State draft
  H-->>S: finishes, or raises and the draft is discarded
  S->>S: freezes the State, runs the view, diffs against the previous tree
  S->>T: one batch of patches and effects
  T->>JS: UI.receive(batch)
  JS->>U: DOM updated
```

| Part       | Where                   | What it does                                                                                                                         |
| ---------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| State      | `state.py`              | frozen `State`, draft per event, `Field`, `Switch(Dash.dark)` binding                                                                |
| Tree       | `tree.py`               | `Node`, building with `yield`/`with`, `lazy()`, diff by key that produces the patches                                                |
| Session    | `session/`              | event queue, handlers (sync and `async`), timers, `background()`                                                                     |
| Effects    | `effects/`              | `toast`, `confirm`, `open_file`... found through the current event in a `ContextVar`                                                 |
| App        | `app.py`                | `App`, `Menu`, `JsComponent`, `run()` and the flags `--web`, `--dev`, `--smoke`, `--headless`, `--screenshot`                        |
| Transports | `transport/`            | `native.py` (pywebview, no port), `web.py` (stdlib, SSE + POST) and `phone.py` (`web.py` inside an Android app)                      |
| Components | `components/`           | one Python file per group, a folder when a group has several; each component has a pair in `frontend/src/kinds/` and `frontend/css/` |
| Renderer   | `frontend/` → `static/` | JS and CSS without a framework; `tools/build.py` joins the files, no Node                                                            |
| Tests      | `testing.py`            | `Tester`: the whole app without a window, with a fake transport                                                                      |

**Protocol.** The first message is `mount`, with the whole tree; after that only `patch` batches. The tree
patches are `set` (changes a prop), `insert`, `remove`, `order` (reorders keyed children) and `replace` (the type
changed). Effects go in the same batch: `toast`, `dialog`, `theme`, `focus`, `scroll`, `copy`. From JS to
Python there are three calls: `ready`, `event` (no reply, the change comes back as a patch) and `rows`, the only
one that replies, with a slice of a virtual table.

**Threads.** Events are handled one at a time on a thread of their own (`ardor-worker`), in the order they
arrive. `async def` handlers run on a separate `asyncio` loop and write the state at each `await`.
`background()` uses a pool of threads (`App(workers=4)`); the file dialogs have their own.
`App.post(handler, value)` queues a handler from any other thread or loop. The result of any of them comes back
through the same queue, so the state is never written by two threads at once.

## Components

All of them come from `from ardor import ...` (351 names).

| Group               | Components                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Layout              | `AppShell` + `SidebarInset` (the frame: menu bar, sidebar and status bar around a rounded content panel; in a narrow window the sidebar is a drawer), `BottomNav` (the main pages at the bottom of a narrow `AppShell`, as in a phone app), `Row`, `Column`, `Grid` (`narrow=` is its columns on a phone), `Span`, `Stack`, `Center`, `Spacer`, `Page`, `PageHeader` (title, description, actions and "‹ back"), `Sidebar` (`icon=`, `subtitle=`; `menu=` turns the brand into a menu; collapsed shows only the logo) + `SidebarGroup`/`SidebarFooter` (pinned to the bottom), `SidebarTrigger` (the collapse button, in the header), `NavItem`, `Fit` (`Fit({0: narrow, 720: wide})` switches the arrangement by container width), `Scroll`, `Tabs`, `Accordion`, `Collapsible`, `Separator`, `Header`, `StatusBar`, `Toolbar`, `Breadcrumb`, `AspectRatio`, `Carousel`, `NavigationMenu` + `NavGroup`/`NavLink`                                                                                                                                                                                                                                                                                                                                                |
| Content             | `Text` (`mono=`), `Heading`, `Card` (`icon=`, `meta=`) + `CardAction`/`CardFooter`, `Stat` (`size="sm"`, `dot=`), `Badge` (`dot=`), `Icon` (1951 Lucide icons), `Avatar`, `Image`, `Link`, `Kbd`, `Code` (`lang=` highlights python, js, json and bash; copy button), `Markdown` (safe subset, done in Python), `Empty`, `Skeleton`, `Alert`, `Progress`, `Spinner`, `Timeline`, `Stepper`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Input               | `Button`, `Input`, `TextArea`, `Number`, `Switch`, `Checkbox`, `RadioGroup`, `Slider` (value or range), `Toggle`, `ToggleGroup`, `Form`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Choice              | `Select`, `Combobox` (with search, `multi=`), `Tags`, `Calendar`, `DatePicker` (popover with the calendar), `ColorPicker`, `InputOTP`, `Rating`, `SortableList` (drag or ↑/↓ to sort; "+" adds what was left out)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Data                | `DataTable` + `TableState` (shadcn's ready-made table: filter, per-column menu with sort and search, draggable columns, sorting, checkbox selection, pagination and row actions, in one call), `Table` + `TableColumn` (virtual, sorting, selection; `format=`, `align=`, `badge=`, resizable columns), `List`, `Pagination`, `Log`, `Tree` + `TreeItem`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Chat                | `Chat` (scrolling conversation that follows the end), `ChatMessage` (roles `user`, `assistant` and `system`, Markdown text, avatar, time, `pending=` with the three dots, actions below), `ChatInput` (Enter sends, Shift+Enter breaks the line, `loading=` swaps send for stop; `*controls` for model and effort pickers; `/` commands and `@` mentions), `ChatThinking`, `ChatTool` (with Allow/Deny), `ChatSuggestions`, `ChatSources`, `ChatUsage` (context ring); `ChatMessage` also takes `meta=`, a `pending=` status text, `streaming=`, `version=` and `attachments=`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Overlay             | `Dialog`, `Sheet`, `Drawer` (drag to close), `Popover`, `Tooltip`, `HoverCard`, `DropdownMenu`, `ContextMenu`, `Menubar` + `MenubarMenu`, `CommandPalette` (opens with Ctrl+K, groups and key footer), `MenuItem`, `MenuSeparator`, `MenuLabel` (group title)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Frame               | `TitleBar` (title bar for a frameless window: drag by the title, minimize, maximize and close), `ThemeToggle` (the moon/sun in the corner; `ThemeToggle(S.dark)` also writes the field), `SearchButton` (header field that opens the palette), `Fab` (round button in the corner), `Shortcuts` (list of shortcuts by group), `Appearance` (mode, base color, accent, radius, scale and animations, bound to a `Look`)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Editors and boards  | `BlockEditor` (block text: `/` menu, markdown shortcuts, drag, toggle, table, image and columns blocks, a formatting bar on selection, app entries in the bar and in the `/` and block menus, pasted web pages and documents turned into blocks, `view` blocks drawn by the app, undo and redo, `[[` page links and `@` mentions, `blocks_to_markdown`), `DataGrid` (editable grid with a type per column, spreadsheet keyboard, TSV copy and paste), `Sortable` (any children, reordered by drag or keyboard, also between containers), `FlowSteps` (an ordered flow with repeat and if/else blocks), `Whiteboard` (infinite board: shapes, connectors that follow the shapes, pencil, text, notes, frames, images, Markdown, file cards, any component embedded, groups, layers, zoom, undo, events for selection, view and edits, `whiteboard_goto`; export with `shapes_to_svg`, `shapes_to_png`, `shapes_to_pdf` and `shapes_to_canvas`), `FlowEditor` (nodes joined by cables, minimap, `auto_layout`, `palette=`), `Graph` (force graph on canvas, up to thousands of nodes)                                                                                                                                                                              |
| Notes and databases | `DataView` (the same rows as table, board, list, gallery or calendar, with shared search, filter, sort and group; `DataField` types include `relation`, `rollup` and `formula`, checked by `formula_error`), `EventCalendar` (month and week, draggable events), `Gantt` + `GanttTask`, `Workspace` (document tabs in split panes) + `open_doc`/`close_doc`/`split`, `MarkdownEditor` (live, source, split and preview), `Outline` + `markdown_outline`/`block_outline`, `Backlinks` + `backlinks`/`link_graph`/`block_links`, `NoteHeader` (cover, emoji icon, editable title), `Properties` + `Property`, `EmojiPicker`, `TagList` + `count_tags`, `SearchResults` + `search_documents`/`search_snippets`, `text_stats`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| Extras              | `AudioPlayer` (an audio file with a waveform per channel, seek and a mute for each), `QRCode` (drawn in Python as SVG; `wifi_qr`), `Banner` (notice strip with close), `Fieldset` (group of fields with a legend; `disabled=` turns the children off), `DescriptionList` (label and value pairs), `RelativeTime` ("3 min ago", computed in Python), `FileDrop` (area that opens the file dialog on click and accepts a dropped file; native only), `FileUpload` (dashed drop-or-choose area, file list, `accept=`, `max_size=`, `multiple=`), `TransferList` (two lists with check, search and move), `Kanban` + `KanbanColumn`/`KanbanCard`/`KanbanMove` (cards dragged between columns, by mouse or keyboard), `Tour` + `TourStep` (step by step that cuts out the element and puts a bubble beside it), `TimePicker` (time typed or in scrollable columns; `step=`, `min=`/`max=`, `hour12=`, `seconds=`; stores `datetime.time`), `Input(mask=)` (`"000.000.000-00"` or `cpf`, `cnpj`, `phone`, `cep`, `date`) with `unmask()`, `Diff` (unified or side-by-side code diff, computed with `difflib`), `AvatarGroup` (overlapping avatars with "+N"), `TreeTable` + `TreeRow` (table with tree rows: indent and arrow in the first column, tree grid keyboard) |
| Groups              | `ButtonGroup` (joined buttons), `InputGroup` (field with icon, text, button or `Kbd` on the same border), `Item` + `ItemGroup` (row with media, title, description and actions), `SidePanel` (one panel resized by its inner edge), `Resizable` (N panels with draggable dividers)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| Charts              | `Sparkline`, `LineChart`, `AreaChart`, `BarChart` (`horizontal=`, `stacked=`), `PieChart` (`donut=`), `RadialChart`, with values as number, money or percent (`format=`): SVG generated in Python, colors `--chart-1..5`, `legend=`, tooltip on mouse and keyboard                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| Bundled JS libs     | `Mermaid` (diagrams; the ` ```mermaid ` block of `Markdown` too), `Map` + `Marker` (Leaflet with OpenStreetMap, click on the map and on markers), `Terminal` (xterm.js; `terminal_write` streams output past the state), `CodeEditor` (CodeMirror 6 with 40 languages, suggestions, Vim keys, diagnostics, go to line and hover, completion and definition hooks; `LanguageServers` runs the language servers and linters installed on the machine behind them), `PdfView` (pdf.js: pages, zoom, search, text selection and highlights)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Your own            | `Html` (t-strings), `Element`, `JsComponent`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |

Every field accepts `info="..."`, which puts an ⓘ with the hint beside the label; `Switch(..., description=)` becomes
the settings row (text on the left, switch on the right). `App(density="compact")` shrinks heights, gaps and the
base text (14 → 13px) for dense screens.

`Select`/`Combobox` options accept a third item: an icon or `"dot:<tone>"` (status dot). shadcn's
AlertDialog is the effect `confirm(text, handler, title=, yes=, destructive=True)`. `Appearance(S.look)`
applies instantly while it is on screen; keeping the choice between runs is up to the app. The base colors are the
neutral theme with each one's hue (an approximation), and the scale does not touch fixed px sizes.

The native window menu uses the same items: `App(menu=[Menu("File", [MenuItem("Open", Dash.open,
shortcut="ctrl+o"), MenuSeparator()])])`; the `shortcut` becomes an app shortcut.

Effects beyond the dialogs: `open_path(path)` and `reveal_path(path)` hand a file or its folder to the system,
`focus_window()` brings the window forward, `window("hide")` and `window("show")` hide and show it,
`media_url(path)` gives a page a local file from the folders in `App(media=[...])`, `notify(title, text)` shows a system notification (`actions=[("Answer", handler)]` adds buttons, `stay=True` keeps it until it is answered, `dismiss_notification(key)` takes it away; `App(tray=Tray(...))` adds a tray icon on Linux and Windows), `export_chart(key)` saves a chart as PNG or SVG, `set_locale(locale)` switches language and formats, and `keep_open()` inside `App(on_close=)` cancels closing.
`CommandPalette(on_query=, on_submit=)` sends the typed text to Python; `Scroll(on_scroll=)` and
`Log(on_scroll=)` receive a `ScrollEvent`; `App(toast_position=)` moves the toasts.

Mermaid, Leaflet, xterm.js, CodeMirror and pdf.js ship inside the package (`src/ardor/libs/`) and load only when their
component appears on screen. xterm.js adds about 72 KB to the wheel, CodeMirror about 450 KB and pdf.js about 520 KB. There is nothing extra to install. The map fetches its images from OpenStreetMap over the network.

## Pages

An app with several screens declares the pages and the frame; the current page lives in the session, with no field in the `State`:

```python
def shell(s):
    with AppShell():
        with Sidebar(title="Shop"):
            yield NavItem("Home", to="home")  # active by itself, no handler
            yield NavItem("Orders", to="orders")
        with SidebarInset(), Page():
            yield Outlet()  # where the page goes


App(Shop(), pages={"home": home, "orders": orders}, layout=shell).run()
```

In a handler, `navigate("orders")` switches page, `navigate(-1)` goes back and `navigate(1)` redoes (the mouse side
buttons do the same). In the view, `current_page()` tells where you are. `to=` works on `NavItem`, `Button`, `Link`,
`MenuItem` and `NavLink`; on `Breadcrumb`, `to=True`. `App(state, view)` stays the same.

## Multiple windows

```python
App(Notes(), view, windows={"inspector": inspector_view}, frameless=True).run()


def toggle(self):  # in a handler
    close_window("inspector") if window_open("inspector") else open_window("inspector", title="Inspector")
```

The windows show the same `State`: a change updates all of them. Toast, dialog, focus and copy go to the window
the event came from; the theme goes to all; timer, `background` and menu talk to the main one. Closing the main
one closes all. With `frameless=True`, put a `TitleBar` at the top. With `--web` there is one window only and the
`TitleBar` becomes a bar with the title. Dragging the real window has no automated test yet.

## Examples

```bash
uv run python examples/counter.py
uv run python examples/todo.py --web
```

| Example                                     | Shows                                                                                                                                                                                                                            |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ardor.showcase` (in `src/ardor/showcase/`) | the lib showcase, in the style of the shadcn site: one page per component, demos with Preview and Code tabs, properties table, search with Ctrl+K, live theme customization, Themes, Shortcuts and Settings pages. `uv run demo` |
| `admin/` (`python -m examples.admin`)       | Aurora, a complete store dashboard to use as a starting point: overview with metrics and charts, orders in a `DataTable`, customers with a validated form, Markdown report with a diagram, appearance settings, Ctrl+K           |
| `projects/` (`python -m examples.projects`) | Pillar, a project manager: `Kanban` board with filter and new task in a `Drawer`, team with `TransferList` and masked fields, code review with `Diff`, attachments with `FileUpload` and a welcome `Tour`                        |
| `pocket/` (`python -m examples.pocket`)     | Pocket, an expense tracker made for a phone: bottom bar, form in a `Drawer`, filters, budgets, undo. `examples/android` makes its APK                                                                                            |
| `dashboard.py`                              | Pinger: collapsible sidebar, cards, charts, table, dialog, native menu, Ctrl+K, periodic check                                                                                                                                   |
| `windows.py`                                | frameless window with `TitleBar` and a second window (inspector) on the same state                                                                                                                                               |
| `logs.py`                                   | log reader: opens a file, filters by level and text, follows the growing file, Ctrl+K (no JS or Html)                                                                                                                            |
| `counter.py`                                | the minimum: buttons, text, `ThemeToggle`                                                                                                                                                                                        |
| `todo.py`                                   | `Field`, `Checkbox` with the item handler, filter in `ToggleGroup`, `confirm`, keyboard shortcut                                                                                                                                 |
| `background.py`                             | `background` with progress, `async` handler, `every`                                                                                                                                                                             |
| `custom_html.py`                            | t-strings, `JsComponent`, own CSS                                                                                                                                                                                                |
| `gallery_layout.py`                         | all the layout, content, overlay and chart components                                                                                                                                                                            |
| `gallery_inputs.py`                         | all the input and data ones, with a 50k-row table                                                                                                                                                                                |
| `datatable.py`                              | `DataTable` with 5k orders: filter, columns, selection, pagination, Badge per status and actions menu                                                                                                                            |
| `embeds.py`                                 | Mermaid diagram, Markdown with a mermaid block and a map with markers                                                                                                                                                            |
| `charts.py`                                 | charts-only dashboard: area, line, bars, pie, donut and radial                                                                                                                                                                   |
| `panel.py`                                  | dense dashboard in compact mode: cards with action, mini stats, status pills, form with ⓘ hints, sidebar with group and footer, search, grouped palette, appearance panel, shortcuts (Ctrl+/), sortable list                     |

|                                                                                                                                          |                                                                                                                             |
| ---------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| ![Dense dashboard in the dark theme and compact mode, with stats and a server list](assets/images/panel.png) `panel.py`                  | ![Log reader with search, level filter and a table of lines](assets/images/logs.png) `logs.py`                              |
| ![Layout gallery with tabs, alert, stats, badges and cards](assets/images/gallery_layout.png) `gallery_layout.py`                        | ![Input gallery with fields, select, slider, calendar and pagination](assets/images/gallery_inputs.png) `gallery_inputs.py` |
| ![Task list with checkbox and an All, Pending and Done filter](assets/images/todo.png) `todo.py`                                         | ![Store dashboard with sidebar, four metric cards, area chart and recent activity](assets/images/admin.png) `admin/`        |
| ![Orders table with filter, selection, status in Badge and pagination](assets/images/datatable.png) `datatable.py`                       | ![Chart dashboard: area, line, bars, pie, donut and radial](assets/images/charts.png) `charts.py`                           |
| ![Project manager in the dark theme: four-column Kanban board with cards, assignee and due date](assets/images/projects.png) `projects/` | ![Server dashboard: sidebar, stat cards and cards with a latency chart](assets/images/dashboard.png) `dashboard.py`         |

![Pocket on Android: home, budgets, the form for an expense over the keyboard, and the list in the dark theme](assets/images/pocket_android.png)

Command-line flags on any app: `--web`, `--port N`, `--dev` (full errors on screen, page errors in the terminal, and reload on save: watches the project's `.py` files, keeps the state when
the `State` fields did not change, restarts with a notice when they did, and stays on the previous version if the saved
file has an error; the window DevTools only open with `ARDOR_DEVTOOLS=1`, because they open a debug port on localhost),
`--smoke SECONDS` (opens, checks that it mounted and closes), `--headless` (native window that does not appear on screen; with
`--web`, does not open the browser), `--screenshot FILE.png` (opens without showing, saves a screenshot and closes) and
`--size WxH`. Headless and screenshots run on Linux and Windows. The screenshots in this README come from
`uv run python tools/screenshots.py`.

## Testing an app

```python
from ardor.testing import Tester

t = Tester(App(Todo(), view))
t.type("entry", "Bread")  # by key= or by text
t.click("Add")
assert t.state.tasks[-1].title == "Bread"
```

## Packaging

With PyInstaller, `--collect-data ardor` brings the renderer along:

```bash
pyinstaller --windowed --name my-app --collect-data ardor my_app.py
```

On Linux the folder weighs about 670 MB (Qt WebEngine, the embedded Chromium); on Windows a one-file `.exe` is
about 17 MB, because it uses the system WebView2. [`docs/packaging.md`](docs/packaging.md) has the recipes:
PyInstaller, AppImage, Briefcase, wheel-only installs and the system packages a CI job needs.

## Skill for AI agents

[skills/ardor/](skills/ardor/SKILL.md) is an [Agent Skill](https://agentskills.io): it teaches an agent such as Claude Code to write ardor apps, with the model (state, view, handlers, effects), the component map and how to check an app without opening a window. The agent loads it by itself when a task mentions ardor or a desktop UI in Python.

Install it with [`skills`](https://github.com/vercel-labs/skills), which finds it in this repository and links it to the agents you pick (Claude Code, Codex, Cursor and others):

```bash
npx skills add oornnery/ardor        # this project
npx skills add oornnery/ardor -g     # your user: every project
```

`-a claude-code` picks the agent without asking. Without Node, copy the folder yourself: `skills/ardor/` goes to `~/.claude/skills/` (every project) or to `.claude/skills/` in one project. In the Claude app, zip the `ardor` folder and upload the zip where you manage skills.

The skill writes code for the library, so install it too (`pip install pyardor`) where that code will run.

## Font

The default stack starts with Geist, shadcn's font, and falls back to the system font when it is not installed.
To ship the font with the app, use `@font-face` in `css=` and, if you want another one, change the token:
`App(..., tokens={"font_sans": "Inter, system-ui, sans-serif"})` (there is also `font_mono`).

## Development

```bash
uv sync && npm install
uv run python tools/build.py      # joins frontend/ into src/ardor/static/
uv run task fmt                   # formats Python, Markdown and frontend/, then builds
uv run task check                 # lint, types, boundaries, security and tests; what CI runs
uv run task native -s             # native window that does not appear on screen; ARDOR_SHOW=1 shows the windows
```

How the code is laid out and how to write a component: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Performance

Measured in the native window (pywebview 6.2 + Qt WebEngine, Linux), from the click to the DOM change, 150 clicks
(`tests/native_driver.py`):

| Scenario                                           | p50   | p95      |
| -------------------------------------------------- | ----- | -------- |
| counter (swaps a text)                             | 3 ms  | 5 ms     |
| dashboard switching tabs (remounts cards or table) | 11 ms | 12–15 ms |

Memory (RSS of the process and of the Qt WebEngine children) and startup with 500 servers, compared with
the Pinga variants measured on the same machine (`pinga/tools/measure.py`, 2 rounds each):

| App                                               | RSS        | open and close |
| ------------------------------------------------- | ---------- | -------------- |
| ardor, Table tab (32 nodes; the table is virtual) | 571 MB     | 0.5 s          |
| ardor, Cards tab (3,532 nodes, 500 sparklines)    | 616 MB     | 0.6 s          |
| Pinga V1 (pywebview + hand-written HTML)          | 737–750 MB | 0.9–1.9 s      |
| Pinga V4 (FastAPI + embedded browser)             | 828–833 MB | 3.2 s          |

Pinga reads the 500 servers from a SQLite and ardor generates them in memory, so the startup difference
is partly that; the memory one is not.

Renderer with the whole catalog: `renderer.js` 158 KB (36 KB gzip) and `ardor.css` 77 KB (13 KB gzip).

## Decisions

The full design, with the heavy alternatives and the prototype measurements, is in
[`docs/design.md`](docs/design.md). The ones that shape the lib:

| Decision                                                                                       | Why                                                                                                                                             |
| ---------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| State and logic only in Python: frozen `State`, draft per event, view that `yield`s            | plain `if` and `for` in the view, no `cond`/`foreach`; touching the state outside a handler raises an error; it can be tested without a window  |
| The whole view runs on every change and Python diffs by key                                    | simpler than per-field reactivity and measured 0.6 ms for ~300 nodes and 7 ms for ~3000; `lazy()` cuts expensive subtrees                       |
| Renderer in plain JS, no React, Preact or Solid                                                | the diff is already done in Python; a VDOM or signals in JS would redo the same work                                                            |
| Native window with no port: pywebview's `js_api` and `evaluate_js`                             | nothing listens on the network; NiceGUI, for example, keeps a server even in native mode                                                        |
| Web mode with the stdlib only (SSE + POST), on 127.0.0.1 with a per-run token                  | the design planned a WebSocket with Starlette in a `pyardor[web]` extra; for a local user the stdlib is enough and there is one less dependency |
| `Select`, `Combobox`, menus and the palette in own JS, on native `<dialog>` and `popover`      | the design planned Zag.js and Floating UI; they were left out to have one less dependency, and the MVP did not need the full state machines     |
| Frontend with no Node step: `tools/build.py` only joins `frontend/` into `static/`             | users of the lib do not need Node (the design planned TypeScript with esbuild); Node only serves Biome and the icon updates                     |
| Theme in CSS variables with shadcn's names, generated in Python, with an AA contrast check     | the lib's components and the user's CSS read the same variables                                                                                 |
| Own HTML with t-strings (PEP 750), escaped by context                                          | text, attribute, `on*=` and URL escaped without the user having to remember; this is why the lib needs Python 3.14                              |
| Big tables outside the tree: JS asks Python for slices                                         | 50k rows with ~130 nodes in the DOM; slice in 3.1 ms p50 in the prototype                                                                       |
| Effects as plain functions (`toast()`, `confirm()`), no `self` and no `return`                 | they work the same in a `State` method or in a plain function                                                                                   |
| One event at a time; `async def` writes the state at each `await`; an error discards the draft | guaranteed order and a state never half-written; if two `async` handlers write the same field, the last one wins                                |
| List item handler through the item itself: `on_change=item.toggle`, besides `value=item`       | the item is found by identity, with no lambda or index                                                                                          |

## Project status

Version 0.0.51. On PyPI the package is called `pyardor` (`pip install pyardor`); the import is `ardor`. History by version in [`CHANGELOG.md`](CHANGELOG.md).

### What exists

- **Core**: `State` with draft, view with `yield`/`with`, diff by key, `lazy()`, sync and
  `async` handlers, `background()`, `every()` and the effects listed in [How it works](#how-it-works).
- **349 public names**: all the components of the design's MVP and v1 phases and much of the "later" phase
  (Calendar, DatePicker, Drawer, HoverCard, Menubar, Carousel, Tree, Log, charts), plus pieces the
  design left for the future, such as `SortableList`.
- **Notes and databases**: a block editor and a Markdown editor, outline, backlinks and a link graph, page header with
  properties, and `DataView` (table, board, list, gallery, calendar, timeline, form, chart) with relations, rollups and formulas; `Gantt`,
  `EventCalendar` and `Workspace`. See the "Notes and databases" row in [Components](#components).
- **Language and formats**: `App(locale="pt-BR", labels={...})` with `Locale`, `format_number`, `format_money`,
  `format_date` and `parse_number`; every text of the library comes from one catalogue (English and pt-BR ship).
- **Two modes**: native window (pywebview, no port) and browser (`--web`), with the same app code.
- **Android**: an APK made with Briefcase from the same app code. See [Android](docs/packaging.md#android).
- **Desktop**: several windows on the same state (`App(windows=...)`, `open_window`), frameless window
  (`App(frameless=True)` + `TitleBar`), native menu with shortcuts, file dialogs, window control (`window()`), confirm on close, app
  keyboard shortcuts (`keys=`).
- **Animations**: shadcn-style enter and exit on dialogs, panels, menus, tooltips, lists and notices;
  animated height on `Accordion` and `Collapsible`; they turn off in `Appearance` and with `prefers-reduced-motion`.
- **Syntax highlighting** in `Code` and `Markdown`: python, js, json, bash, html, css, toml, yaml and sql.
- **Theme**: light, dark and system; own tokens; live `Appearance`; compact mode; Geist.
- **Escape hatches**: `Html`, `Element`, `JsComponent`, `css=`/`js=` with the user CSS in
  `@layer user`.
- **Tests**: `Tester` without a window, 2945 tests in the default run and 118 in the native window (headless by default), which also measure fast typing
  (30 keys in a row, correct text and cursor, no late echo), memory (2000 clicks: +94 KB in Python,
  stable DOM) and
  latency.
- **Packaging** recipes for PyInstaller, AppImage and Briefcase, and 16 examples, six of them real apps (`showcase/`, `admin/`, `projects/`, `pocket/`,
  `dashboard.py` and `logs.py`).

### Limits

- The window is Qt WebEngine on Linux, WebView2 on Windows and WKWebView on macOS.
- `Tray` and system notifications run on Linux (Qt) and Windows; on macOS `notify` shows a toast.
  Buttons of a notification show on Linux only.
- On Android there is no file dialog, no tray and no second window, and `notify` shows a toast.
- `export_page` writes PNG, in native mode.
- `shapes_to_pdf` draws with Qt, so it needs native mode on Linux; `export_png` works everywhere.
- Web mode serves one user per process, on 127.0.0.1, with no login.
- `Input` sends every key to Python unless it gets `debounce=`; the virtual table has fixed-height rows.
- A `Whiteboard` image is capped at about 641 KB; files a `read=True` component receives in web mode stay on disk
  until the app closes, 500 MB at most per run.
- The `MarkdownEditor` live mode and the `BlockEditor` lose their undo when the text changes from Python; `Terminal` keeps Tab.

Open work is tracked in the [issues](https://github.com/oornnery/ardor/issues). Two plans are written down:
[web mode for many users](docs/rfc/0001-web-mode-for-many-users.md) and [Android and iOS](docs/rfc/0002-android-and-ios.md).

The long list of ideas for later (code editor, terminal, PDF view, form generators...)
is in appendix B of the [design](docs/design.md#appendix-b-full-catalog-map).

How to write a component: [`CONTRIBUTING.md`](src/ardor/showcase/CONTRIBUTING.md).

The showcase and the two example apps (`examples/admin/`, `examples/projects/`) are laid out as a reference for a
real project: `state.py`, `data.py`, `components/` for shared pieces and `pages/` with one page per file. See
[`examples/README.md`](examples/README.md).
