# A whole app: files, frame, commands, pages, feel

A working app with this structure, whole and running: `src/ardor/showcase/` in the lib's repository (`uvx
--from pyardor demo`). A smaller one: `examples/admin/`.

## Files

Group by subject, not by type. A folder per feature, short names inside, that do not repeat the folder's.

```text
myapp/
  __main__.py     build_app().run()
  app.py          build_app(): services, App(...), pages=, layout=shell, keys=app_keys()
  state.py        root State: the frame (sidebar, dialogs) plus one sub-state per feature
  commands.py     COMMANDS: what the app can do, once
  shell/          frame.py, sidebar.py, header.py, menubar.py, status.py, panels.py
  components/     pieces used on two pages or more
  orders/         state.py, views.py, store.py (files, network, database; no UI)
  customers/      state.py, views.py, store.py
```

Each layer knows only the ones below it: `views` read the state, `state` calls `store`, `store` knows nothing of ardor.

## The frame

`AppShell` puts the bars and the sidebar on one background and the content in a rounded panel. Children find their
place by what they are; do not build this from `Row`, `Column` and CSS.

```python
from ardor import (
    AppShell,
    Breadcrumb,
    Button,
    Header,
    Menubar,
    MenubarMenu,
    MenuSeparator,
    NavItem,
    Outlet,
    Page,
    SearchButton,
    Separator,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SidebarInset,
    SidebarTrigger,
    Spacer,
    StatusBar,
    Text,
    ThemeToggle,
    current_page,
)

PAGES = {"home": ("Home", "house"), "orders": ("Orders", "package"), "customers": ("Customers", "users")}


def shell(s: Shop):
    with AppShell():
        yield Menubar(  # a row of its own at the top of the window, above the sidebar and the header
            MenubarMenu("File", [item("new"), MenuSeparator(), item("quit")]),
            MenubarMenu("View", [item("sidebar")]),
            MenubarMenu("Go", [item("search"), MenuSeparator(), item("back"), item("forward")]),
            MenubarMenu("Help", [item("shortcuts")]),
        )
        with Sidebar(title="Shop", subtitle="v1.4.0", icon="box", collapsed=s.collapsed, menu=[item("shortcuts")]):
            with SidebarGroup("Platform"):
                for page, (title, icon) in PAGES.items():
                    yield NavItem(title, icon=icon, to=page, key=page)  # marks itself as the current page
            with SidebarFooter():
                yield NavItem("Shortcuts", icon="keyboard", on_click=Shop.open_shortcuts)
        with SidebarInset():
            with Header():
                yield SidebarTrigger(Shop.collapsed)
                yield Separator(orientation="vertical", height=4)
                for name in ("back", "forward"):
                    c = COMMANDS[name]
                    yield Button(icon=c.icon, variant="ghost", size="sm", tooltip=c.title, on_click=c.handler, key=name)
                yield Breadcrumb([(PAGES[current_page()][0], current_page())], to=True)
                yield Spacer()
                yield SearchButton("Search or run a command...")
                yield Spacer()
                yield ThemeToggle()
            with Page():
                yield Outlet()  # the current page; it scrolls, the header stays
        with StatusBar():
            yield Text("3 orders open")
            yield Spacer()
            yield Text("Synced")
    yield from panels(s)  # palette, dialogs, sheets: outside the frame
```

### The same app on a phone

Below 48rem `AppShell` rearranges itself. Add a `BottomNav` as its last child: the wide window never shows it.

```python
with BottomNav():  # two to five
    yield NavItem("Home", icon="house", to="home")
    yield NavItem("Orders", icon="package", to="orders", badge=s.pending or None)
    yield SidebarTrigger(Shop.collapsed, text="More", icon="menu")  # the sidebar, as a drawer
```

- `Grid(cols=4, narrow=2)`: the columns on a phone. `Fit({0: one_pane, 720: two_panes})`: another arrangement by width,
  for a list with its detail.
- A `Dialog` rises from the bottom; a `Table` and the tabs scroll sideways; a drag starts after the finger rests on it.
- The main action of a page is a `Fab`, which stays above the bar. Nothing may depend on hover or on a shortcut alone.
- On Android the same `App(...).run()` goes into an APK: `docs/packaging.md#android` and `examples/android` in the
  repository. There, no file dialog, tray or second window.
- See it with `--screenshot FILE.png --size 390x844`, and copy a whole screen from the Templates pages of the showcase.

What goes where:

| Place         | Holds                                                                                          |
| ------------- | ---------------------------------------------------------------------------------------------- |
| Menu bar      | Every command, by subject: File, View, Go, Help. Shortcuts shown beside the names               |
| Sidebar brand | Name, version, and a menu with what belongs to the app: settings, shortcuts, about, account     |
| Sidebar       | The places of the app, in groups of up to about seven. Settings and help in `SidebarFooter`      |
| Header        | Sidebar trigger, back, forward, where I am, search in the middle, live state, theme              |
| Panel         | The page, and nothing of the frame                                                              |
| Status bar    | Quiet facts: connection, counts, cursor position. Nothing the user must act on                  |

Back and forward are `navigate(-1)` and `navigate(1)` in a handler; the mouse side buttons already do the same.

## One table of commands

The menu bar, the brand menu, the palette, the shortcuts dialog and `App(keys=)` read the same table, so a command has
one name, one icon and one key.

```python
@dataclass(frozen=True, slots=True)
class Command:
    title: str
    icon: str
    handler: Callable[..., Any]
    keys: str | None = None


COMMANDS = {
    "search": Command("Search", "search", Shop.open_palette, "Ctrl+K"),  # CommandPalette opens itself with this key
    "new": Command("New order", "plus", Shop.new_order, "Ctrl+N"),
    "sidebar": Command("Toggle the sidebar", "panel-left", Shop.toggle_sidebar, "Ctrl+B"),
    "back": Command("Back", "arrow-left", Shop.go_back),
    "forward": Command("Forward", "arrow-right", Shop.go_forward),
    "shortcuts": Command("Shortcuts", "keyboard", Shop.open_shortcuts, "Ctrl+/"),
    "quit": Command("Quit", "log-out", Shop.quit, "Ctrl+Q"),
}


def item(name: str) -> MenuItem:
    c = COMMANDS[name]
    return MenuItem(c.title, c.handler, icon=c.icon, shortcut=c.keys, key=name)


def app_keys():
    return {c.keys: c.handler for name, c in COMMANDS.items() if c.keys and name != "search"}


def panels(s: Shop):
    pages = [MenuItem(title, to=page, icon=icon) for page, (title, icon) in PAGES.items()]
    commands = [item(name) for name in COMMANDS if name != "search"]
    yield CommandPalette(open=Shop.palette, items=[MenuLabel("Go to"), *pages, MenuLabel("Commands"), *commands])
    with Dialog(open=Shop.shortcuts, title="Shortcuts"):
        yield Shortcuts({"General": [(c.keys, c.title) for c in COMMANDS.values() if c.keys]})
```

## A page

- Top: `PageHeader(title, description, actions...)`. One `variant="primary"` button per screen; the rest are `outline`
  or `ghost`.
- A list and its detail: `Resizable` with `stack_below=`, sizes kept in the state. Above the list, one row with search,
  filter and count.
- Records: `DataTable`; several views of the same rows: `DataView`. Details of a row in a `Sheet`, a decision in a
  `Dialog`, a small choice in a `Popover`.
- No data yet: `Empty` says what will show up there and has the button that makes the first one. Loading: `Skeleton` in
  the shape of the content.
- An action answers where it happened: the row changes, the button shows `loading`. `toast` is for what finished out of
  sight. Destroying something goes through `confirm`, or runs at once with an Undo in the toast.

## Look

- Theme tokens only (`--primary`, `--muted-foreground`), never a fixed colour, so every theme and dark mode work.
- `App(density="compact")` suits a desktop tool used all day.
- Spacing: `gap=2` between controls, `gap=3` between blocks of a card, `gap=4` between cards and columns.
- An icon-only button has a `tooltip`. Colour says state and always comes with a word (`Badge("Paid", tone="success")`).
- Selection is a neutral fill, never a stripe on the side. Monospace for what is copied: ids, paths, numbers to dial.

## Fluid

- The view runs on every event, so it only reads. Files, network and heavy sums go in a handler, through
  `background(fn, *args, on_done=...)`; a costly pure function gets `functools.cache`.
- Pass the same tuple when the rows did not change: lists and tables compare by identity first, and a list rebuilt on
  every render is compared row by row.
- Give `key=` to list items: without it, inserting at the top redraws all of them.
- Long lists: `List`, `Table`, `DataTable` and `DataGrid` draw only what is on screen.
- `lazy(view, *args)` reuses a heavy part of the screen while its arguments stay the same.
- `Page` already animates the change of page and goes back to the top. Do not add another entrance: what is seen dozens
  of times a day stays under 200 ms, or does not move.
- `debounce=` on an input whose handler is slow.
- Every pointer path has a key: Ctrl+K, Ctrl+B, Esc closes, Enter confirms, arrows walk lists.

Check the result in four screenshots: light, dark, sidebar collapsed, and the smallest window size the app allows.
