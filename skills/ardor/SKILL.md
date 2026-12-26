---
name: ardor
description: Build a desktop app in Python with ardor (PyPI `pyardor`), the UI lib with the shadcn look - State, view, handlers, effects, pages, the component map and how to check the app headless. Use when writing or changing an app that imports `ardor`, or when choosing an ardor component for a screen.
---

# ardor

Install `pyardor`; the import is `ardor`. Python 3.14+.
Everything comes from `from ardor import ...`. Exact signatures: the docstring
(`uv run python -c "import ardor; help(ardor.DataView)"`) or the showcase page
(`uv run demo`, Code tab). Do not guess a prop: read it.

## The model

```python
from ardor import App, Button, Column, Field, Input, Row, State, Text, toast


class Todo(State):  # frozen; each event runs a handler on a draft
    tasks: tuple[str, ...] = ()
    entry: Field = Field()

    def add(self) -> None:
        if not self.entry.value.strip():
            toast("Write something first", tone="warning")
            return
        self.tasks += (self.entry.value.strip(),)
        self.entry = Field()

    def remove(self, task: str) -> None:
        self.tasks = tuple(t for t in self.tasks if t != task)


def view(s: Todo):  # runs on every change; a diff by key sends only what changed
    with Column(gap=4, pad=6):
        with Row(gap=2):
            yield Input(s.entry, key="entry", on_submit=Todo.add, grow=True)
            yield Button("Add", on_click=Todo.add, variant="primary")
        for task in s.tasks:
            with Row(key=task, justify="between"):
                yield Text(task)
                yield Button(icon="trash-2", on_click=Todo.remove, value=task, variant="ghost")


if __name__ == "__main__":
    App(Todo(), view, title="Tasks").run()
```

- **State**: immutable values only (tuples, not lists). Nested `State` is fine.
- **View**: `yield` components; `with X():` opens a container; `yield sub_view(s)`
  composes. Give `key=` to every item of a list and to anything a handler,
  `focus()` or a test refers to.
- **Handlers**: a method of the class (`on_click=Todo.add`), with `value=item`
  for a list item, or the item's own method (`on_change=task.toggle`). Never a
  lambda that closes over the state. The value of the event comes in a parameter
  without a default (`def pick(self, value)`). `async def` works; heavy work goes
  to `background(fn, *args, on_done=...)`.
- **Bound controls**: `Switch(Todo.dark)` (class field), `Input(s.entry)`
  (`Field`), or a plain value plus `on_change=`. A handler that stores nothing
  refuses the change: the control goes back to the value of the app.
- **Effects**, only inside a handler: `toast`, `confirm`, `prompt`, `alert`,
  `background`, `every`, `copy`, `focus`, `scroll_to`, `navigate`, `open_file`,
  `save_file`, `pick_folder`, `open_url`, `export_page`, `set_keys`, `block_goto`, `set_theme`, `open_window`,
  `window`, `quit_app`.
- **Pages**: `App(state, pages={"home": home, ...}, layout=shell)`; the shell
  yields `AppShell` with `NavItem("Home", to="home")` and `Outlet()`.
- Everything the page sends is validated in Python. A handler gets clean data;
  do not re-parse it, and do not build HTML from user text (`Html(t"...")`
  escapes `{...}`).

## Picking a component

| Need                          | Use                                                                                                                                                                                                                                                                                                                                                              |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frame of the app              | `AppShell` + `SidebarInset`, `BottomNav` (phone), `Menubar`, `Sidebar(menu=)`, `Header`, `StatusBar`, `TitleBar`                                                                                                                                                                                                                                                 |
| Layout                        | `Row`, `Column`, `Grid`, `Page`, `PageHeader`, `Resizable`, `Tabs`                                                                                                                                                                                                                                                                                               |
| Text and status               | `Text`, `Heading`, `Card`, `Stat`, `Badge`, `Alert`, `Markdown` (`markdown_escape` for text a user typed), `Code`, `Empty`, `Skeleton`                                                                                                                                                                                                                           |
| Fields                        | `Input`, `TextArea`, `Number`, `Select`, `Combobox`, `Switch`, `Checkbox`, `DatePicker`, `Form`                                                                                                                                                                                                                                                                  |
| A table of records            | `DataTable` (ready-made: filter, sort, paging), `Table` (virtual), `DataGrid` (editable cells)                                                                                                                                                                                                                                                                   |
| One dataset, several views    | `DataView` + `DataField` + `ViewSpec` (8 view kinds); relations, rollups, formulas (`formula_error`)                                                                                                                                                                                                                                                             |
| Dates and plans               | `Calendar`, `EventCalendar`, `Gantt`, `Timeline`                                                                                                                                                                                                                                                                                                                 |
| Boards and canvases           | `Kanban`, `Sortable` (any children, by drag), `Whiteboard` (`on_select`, `on_view`, `on_edit`, `whiteboard_goto`), `FlowEditor` (free wires), `FlowSteps` (ordered steps), `Graph`                                                                                                                                                                               |
| Code, terminal, QR            | `CodeEditor` (`code_goto`), `Terminal` (`terminal_write`), `QRCode`                                                                                                                                                                                                                                                                                              |
| Push from a thread, streaming | `App.post(handler, value)`, `send(key, name, data)`, `chat_append(key, delta)`                                                                                                                                                                                                                                                                                   |
| Writing                       | `BlockEditor`, `MarkdownEditor`, `Outline`, `Backlinks`, `NoteHeader`, `Properties`                                                                                                                                                                                                                                                                              |
| Documents side by side        | `Workspace` + `WorkspaceTab` + `WorkspaceLayout`                                                                                                                                                                                                                                                                                                                 |
| Overlays                      | `Dialog`, `Sheet`, `Drawer`, `Popover`, `DropdownMenu`, `ContextMenu`, `CommandPalette`                                                                                                                                                                                                                                                                          |
| Chat and LLM                  | `Chat`, `ChatMessage`, `ChatInput`, `ChatTool`, `ChatUsage`, `ChatSources`                                                                                                                                                                                                                                                                                       |
| Charts                        | `LineChart`, `AreaChart`, `BarChart`, `PieChart`, `RadialChart`, `Sparkline`; `format="money"`, `"percent"` or a function                                                                                                                                                                                                                                        |
| A PDF with selection, marks   | `PdfView`, `PdfHighlight`, `pdf_goto`, `pdf_find`                                                                                                                                                                                                                                                                                                                |
| An audio file, its waveform   | `AudioPlayer("call.wav", channels=("Agent", "Customer"))`                                                                                                                                                                                                                                                                                                        |
| Language, money, dates        | `App(locale=, labels=)`, `Locale`, `format_money`, `format_date`, `set_locale`                                                                                                                                                                                                                                                                                   |
| Kept between runs             | `App(store="name" or Path)`, `app.prefs` (small), `app.data` (16 MiB); theme and locale saved                                                                                                                                                                                                                                                                    |
| App parts in a `BlockEditor`  | `Block(id, "view")` + child with `key=id`; `slash=`/`on_slash=`, `actions=`/`on_action=`, `group_actions=`/`on_group_action=` (several blocks), `text_actions=`/`on_text_action=` (selected text). A pasted page becomes blocks; Ctrl+Shift+V pastes the text only; a pasted `page:`/`mention:` link stays only when the document or `pages=`/`mentions=` has it |
| Record a shortcut             | `KeyCapture(s.key)`, then `set_keys({s.key.value: handler})`                                                                                                                                                                                                                                                                                                     |
| Language servers              | `LanguageServers()` runs the installed ones: `CodeEditor(..., **servers.hooks(path, text, Doc.problems))`; `LanguageServer([cmd, ...])` for one of your own                                                                                                                                                                                                      |
| Notification and tray icon    | `notify(title, text)` (`actions=[("Answer", handler)]`, `stay=True`), `dismiss_notification(key)`, `App(tray=Tray(...))`                                                                                                                                                                                                                                         |
| Something the lib lacks       | `Html` (t-string), `Element`, `JsComponent`, `App(css=, js=)`                                                                                                                                                                                                                                                                                                    |

A component the lib has beats one built from `Html`. The full list with one
line each is the Components table in the lib's README.

## Layout of an app

One file while it reads top to bottom: docstring with the run command, data,
`State`, small view functions, `view`, `App(...).run()` under `__main__`.

**More than one page: read [references/app.md](references/app.md) before
writing the shell.** It has the files of a bigger app, the frame (`AppShell`:
menu bar on top, sidebar, header with back, forward and search, content in a
rounded panel, status bar), one table of commands feeding menus, palette and
shortcuts, what a page is made of, and what keeps it fluid.

## Checking the work

Never open a window on the user's screen unless asked.

```python
from ardor.testing import Tester

t = Tester(App(Todo(), view))
t.type("entry", "Bread")  # by key= or by text
t.click("Add")
assert t.state.tasks == ("Bread",)
```

- Look at it: `uv run python app.py --screenshot out.png --size 1280x800`
  (headless), then read the PNG. Check light and dark.
- `--web` serves it in the browser on 127.0.0.1; `--dev` reloads on save and
  sends page errors to the terminal.

## Limits to know

- Web mode: one user per process, no login, request body up to 1 MB.
- `shapes_to_png` / `shapes_to_pdf` need Qt (native mode on Linux).
- `Input` sends every key unless it gets `debounce=`.
