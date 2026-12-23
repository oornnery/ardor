# Light desktop UI lib with the shadcn look: design

Original design, from before the code. The library exists now: the current state and the decisions
that changed are in the [README](../README.md#project-status). This text stays as a record of the why.

What was **measured** came from prototypes (`prototypes/ui-lib/`) that did not enter this repository; the links
to them were removed. What comes from documentation has a link. What is a guess is marked **ASSUMPTION**.

Name: `ardor` (free on PyPI on 2026-12-18). The provisional name was `leve`, which already exists on PyPI (a text
search lib).

**Map:** 0 summary · 1 what already exists · 2 API · 3 t-strings · 4 user HTML/CSS/JS · 5 protocol ·
6 state, errors and async · 7 structure and MVP · 8 frontend and web engines · 9 modes (native, browser, phone)
· 10 quality · 11 what not to do · 12 phases · 13 risks and metrics · appendix A: the three styles ·
appendix B: full catalog.

## 0. Summary of the proposed decisions

| #   | Decision                                                                                                                                                                                   | Why                                                                                                                                    |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | V1 transport: `js_api` (JS → Python) and `evaluate_js` (Python → JS), no server and no port                                                                                                | Measured in the spike: click → patch on screen in **8.9 ms p50 / 10.4 ms p95**                                                         |
| 2   | State and logic only in Python, in the **C + B** style (section 2): a frozen `State` class, handlers as methods that write to a draft, a `view` that `yield`s. `State` replaces `reactive` | `if`/`for` in the view work without `refreshable`/`cond`/`foreach`; hidden mutation raises an error; it can be tested without a window |
| 3   | The whole view runs on every change; Python compares it with the previous one (by key) and sends only the patches                                                                          | Measured: **0.6 ms** for ~300 nodes, 7 ms for ~3000. `lazy()` cuts subtrees that did not change                                        |
| 4   | Renderer in **plain JS**, compiled and bundled in the lib. No Preact and no Solid in the core                                                                                              | Python already did the diff: a VDOM or signals in JS would redo the same work. Spike: 14 KB without gzip, against 142 KB gzip for V4   |
| 5   | Complex components on what the browser already has (`<dialog>`, `popover`) + vanilla Zag.js (accessible behavior) + Floating UI (position)                                                 | Radix and Base UI only partly run on `preact/compat`; see section 8                                                                    |
| 6   | Theme = CSS variables with shadcn's names (`--primary`, `--radius`...), generated from `theme=` in Python                                                                                  | Components and user CSS read the same variables                                                                                        |
| 7   | Own HTML with t-strings (PEP 750), with automatic escaping by context                                                                                                                      | Prototype passed: text, attribute, `on*=` and URL                                                                                      |
| 8   | Big tables stay outside the tree: JS asks Python for slices                                                                                                                                | Measured: 50k rows, slice in **3.1 ms p50**, ~130 nodes in the DOM                                                                     |
| 9   | Names as classes: `Button`, `Column`, `Card`. tuitela does not change (it keeps `Col`)                                                                                                     | one way to write; same family of names as tuitela                                                                                      |
| 10  | Effects as plain functions: `toast()`, `confirm()`, `background()`, no `self` and no `return`                                                                                              | they work the same in a `State` method or in a plain function                                                                          |
| 11  | Booleans: `not` on a button or shortcut; the received value on a `Switch`/`Checkbox`; `Switch(Dash.dark)` binds by itself                                                                  | avoids the state ending up opposite to the screen with repeated clicks                                                                 |
| 12  | An error in a handler discards the draft: the state stays intact                                                                                                                           | comes free from the draft (section 6)                                                                                                  |
| 13  | `async def` handlers are accepted                                                                                                                                                          | network and database calls without freezing the screen (section 6)                                                                     |
| 14  | Modes: native with no port (default), browser over a local WebSocket, phone through WebView + WebSocket inside the app                                                                     | same JSON protocol; only the transport changes (section 9)                                                                             |
| 15  | Desktop: native menu, window control and file dialogs come from pywebview; tray and notification are left for later                                                                        | pywebview 6.2.1 has the first ones and not the last                                                                                    |

## 1. What already exists (researched on 2026-12-16)

|                     | NiceGUI 4.2                                                                                 | Reflex 0.12                                                       | Flet 1.1                                                                        |
| ------------------- | ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Design              | Vue + Quasar                                                                                | React + Radix, compiled                                           | Flutter                                                                         |
| Transport           | FastAPI + socket.io; `native=True` uses pywebview, **but keeps a server on port 8000–8999** | FastAPI (8000) + React app (3000), WebSocket                      | WebSocket to the Flutter client                                                 |
| State               | objects + bindings (re-read every 0.1 s) and `@ui.refreshable`                              | `class State(rx.State)`, only "dirty" vars go to the client       | imperative (`page.add`, `update`) or declarative (`@ft.component`, `use_state`) |
| Reactive `if`/`for` | needs `refreshable`                                                                         | needs `rx.cond` / `rx.foreach` (the view becomes a JS expression) | declarative mode solves it                                                      |
| Own HTML            | `ui.html` (DOMPurify), `ui.element`, `add_head_html`, `add_css`                             | wrap a React/npm component                                        | none; `WebView` does not work on Windows/Linux                                  |
| Big table           | QTable / AG Grid, virtualization **not documented**                                         | Grid.js, no documented virtualization                             | `DataTable` virtualizes (fixed-height rows)                                     |
| Phone               | web only                                                                                    | web only                                                          | yes                                                                             |

Sources: [NiceGUI deploy/native](https://nicegui.io/documentation/section_configuration_deployment),
[NiceGUI llms.txt](https://nicegui.io/llms.txt), [NiceGUI table](https://nicegui.io/documentation/table),
[Reflex how it works](https://reflex.dev/docs/advanced-onboarding/how-reflex-works.md),
[Reflex state](https://reflex.dev/docs/state/overview.md),
[Reflex data table](https://reflex.dev/docs/library/tables-and-data-grids/data-table.md),
[Flet declarative](https://flet.dev/docs/cookbook/declarative-vs-imperative),
[Flet DataTable](https://flet.dev/docs/controls/datatable), [Flet WebView](https://flet.dev/docs/controls/webview).

**`ardor`'s space:** shadcn look, **no open port**, plain Python in the API and diff in Python.
None of the three combines these four points.

What to take from each:

- **NiceGUI**: `with` for nesting, `ui.html`/`ui.element` as an escape hatch, `js_handler` (a handler that
  runs only in JS, with no trip to Python) for hover and animation.
- **Reflex**: state in a class with computed properties, and sending only what changed.
- **Flet**: table virtualization with fixed-height rows, components with their own state (`@ft.component`).
- **tuitela**: immutable `Model`, `.set()`, named callbacks with `value=` instead of lambdas, widgets that take
  the state directly (`Input(m.name)`) and bind by themselves, `lazy()` to avoid redoing what did not change, a `Tester`
  that runs the whole app without a screen.

## 2. The API: State + view (C + B style)

We compared three styles with the same dashboard; the full code of each is in
[appendix A](#appendix-a-the-three-styles-with-the-same-dashboard).

| Style                            | Inspiration              | State                                      | Do `if`/`for` in the view update the screen? | Result                   |
| -------------------------------- | ------------------------ | ------------------------------------------ | -------------------------------------------- | ------------------------ |
| A. `with` + `reactive()`         | NiceGUI                  | loose values, each one wrapped             | no, needs `refreshable`                      | discarded                |
| B. mutable class + view          | Reflex, declarative Flet | one class; the lib watches each assignment | yes (here the view is not compiled to JS)    | the ergonomics were kept |
| C. immutable `Model` + functions | tuitela                  | a single value, `.set()`                   | yes                                          | it is the base           |

The base is C because the screen's structure is also reactive with no extra mechanism. The cost was measured in
`diff_bench.py`: redoing the whole view and comparing takes 0.04 ms (13 nodes),
**0.60 ms (313 nodes)** and 7.2 ms (3013 nodes). It fits in a frame (16 ms) with room up to about a thousand nodes; big tables and lists
stay out of the tree (section 5), and `lazy(card, host)` reuses subtrees.

**`State` replaces `reactive`.** In style A, each value that changes is wrapped separately
(`reactive(...)`) and the screen subscribes to each one. Here there is no `reactive`: the whole state is **a single object**, the
view reads its fields, and the lib finds out what changed after each handler, with nothing marked.

```python
from ardor import App, Button, Card, Field, IconButton, Input, State, Switch, Table, Text


class Dash(State):  # fields as in a dataclass; the object is frozen
    hosts: tuple[Host, ...] = ()
    query: Field = Field()
    name: Field = Field()
    dark: bool = True

    @property  # computed: B's @ui.computed becomes a plain property
    def visible(self) -> tuple[Host, ...]:
        return tuple(h for h in self.hosts if self.query.value in h.name)

    def add(self):  # handler as a method, same as B
        if self.name.value.strip():
            self.hosts += (Host(self.name.value.strip()),)
            self.name = Field()

    def remove(self, host_id: int):  # context arrives through value=, no lambda
        self.hosts = tuple(h for h in self.hosts if h.id != host_id)

    def toggle_dark(self):  # event with no value (button, shortcut): flips
        self.dark = not self.dark


def view(s: Dash):  # C's view: yield, with, plain if/for
    with Card(title="New server"):
        yield Input(s.name, placeholder="srv-01", on_submit=Dash.add)  # binds to the Field by itself
        yield Button("Add", on_click=Dash.add, variant="primary")
    yield Switch(Dash.dark, "Dark")  # binds to the field by itself: no handler
    yield IconButton("moon", on_click=Dash.toggle_dark)  # same field, through a button
    yield Input(s.query, placeholder="Filter")
    if not s.visible:
        yield Text("No servers", muted=True)
    for h in s.visible[:5]:
        yield Button("Remove", on_click=Dash.remove, value=h.id, variant="ghost")
    yield Table(s.visible, columns=COLUMNS)


App(Dash(hosts=load_hosts()), view, theme="dark").run()
```

**How it works underneath:**

1. Each event calls the method on a **draft**: a copy where assignment is allowed. When it finishes, the lib
   freezes the draft as the new state (the idea of Immer, from JS).
2. Outside a handler, `s.dark = ...` raises an error. The fields are tuples, so `self.hosts.append(...)` fails
   right away, instead of passing silently as in Reflex.
3. The view runs again, the diff compares the new tree with the previous one, and only the patches go to the screen.
4. Testing without a window: the old state does not change, so before and after can be compared. A sketch:
   `s2 = Dash().apply(Dash.add)`. **ASSUMPTION**: the name `apply` is still open.
5. Whoever prefers can write as in tuitela: a handler can return `self.set(...)` instead of assigning.
   Both ways end in the same state.

**Booleans: flip or receive the value?**

| Who triggers                        | How to write                                                                                                     | Why                                                                                                                                                                                                         |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| button, icon or shortcut (`ctrl+d`) | `toggle_dark`, with `self.dark = not self.dark`                                                                  | the event carries no value, only "it happened"                                                                                                                                                              |
| `Switch`, `Checkbox`                | `Switch(Dash.dark, ...)`, or a handler that **receives** the value: `def set_dark(self, dark): self.dark = dark` | the control says the new value. With two fast clicks, each event says "on" or "off" and the state ends equal to the screen. With `not`, a repeated event leaves the state opposite to what the switch shows |

**Binding through the class field** (`Switch(Dash.dark)`):

- tuitela finds a widget's state by object identity (`Input(m.name)` finds the `Field`). With `bool`,
  `int` and `str` this does not work, because every `True` is the same object. That is why, there, `Switch`, `Slider` and
  `Tabs` need `on_change`.
- Here, `Dash.dark` on the **class** is the field's descriptor. It tells the lib where to read (`s.dark`) and where to write, and the
  simple case needs no handler.
- An `on_change=` is still possible when more than writing is needed (save, validate).
- **ASSUMPTION**: not prototyped. Still to see how it looks with sub-states (`Dash.settings.dark`) and with
  lists.

**Rules inherited from tuitela:**

- No lambdas. The context goes through `value=`, as in `Button(..., on_click=Dash.remove, value=h.id)`, which
  calls `remove(self, h.id)`. For more than one value, `functools.partial` with named arguments.
- Handlers are named methods; the shortcut shown in the footer uses the first line of the docstring.

**Decided:**

- **Names:** classes, as in tuitela: `Button`, `Card`, `Switch`.
- **Effects:** plain functions, called from inside any handler: `toast("Saved")`, `confirm(...)`,
  `background(...)`. They work the same in a `State` method or in a plain function, and there is no `self.` or `return`.
  It is Textual's `notify`, with no need for `self`.

```python
from ardor import background, confirm, toast


class Dash(State):
    def save(self):
        self.saved = self.draft
        toast("Saved", tone="success")

    def delete(self, host_id: int):
        confirm("Delete the server?", on_yes=Dash.really_delete, value=host_id)

    def really_delete(self, host_id: int):
        self.hosts = tuple(h for h in self.hosts if h.id != host_id)

    def check_all(self):
        self.checking = True
        background(check_hosts, self.hosts, on_done=Dash.checked)  # runs in a thread; the result comes back as an event

    def checked(self, results: tuple[Result, ...]):
        self.results, self.checking = results, False
```

How it works:

- During a handler, the lib keeps the running event in a `contextvars.ContextVar`. `toast()` puts the notice
  in that event's queue, and it goes out in the same batch of patches.
- Called outside a handler (in a loose thread), it raises an error with a clear message. For background
  work there is `background()`, which returns the result as a new event.
- **ASSUMPTION**: not prototyped yet.

## 3. Own HTML with t-strings (PEP 750)

A Python 3.14 t-string does not become a `str`: it becomes a `Template`, with the fixed parts (`.strings`) separate from the
values (`.interpolations`). Checked on 3.14.10. Each `Interpolation` has `value`, `expression`, `conversion`
and `format_spec`. The fixed part was written in the code and is trusted; what comes from `{...}` is data and is escaped
according to where it lands.

Prototype: `tstring_html.py` (with a self-check, passed).

```python
from ardor import Html


def host_card(h: Host, on_remove):
    tone = "success" if h.online else "destructive"
    return Html(t"""
      <div class={["card", tone]} title={h.name}>
        <strong>{h.name}</strong> <span>{h.latency_ms:.0f} ms</span>
        <button onclick={on_remove}>Remove</button>
      </div>""")
```

| Where the value lands                         | What happens                                                                                                                                               |
| --------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| text between tags                             | `html.escape`: `<script>` becomes text                                                                                                                     |
| attribute value                               | quoted and escaped; `True`/`False`/`None` turn the attribute on or off; a list in `class`, a dict in `style`                                               |
| `on*=`                                        | accepts **only a Python function**. It becomes `data-on-click="h1"`, and the click arrives as `event(id, "h1")`. Text is refused (it would be injected JS) |
| `href`/`src`                                  | refuses `javascript:` and `data:` (except image)                                                                                                           |
| t-string inside a t-string, or a list of them | it is trusted structure and goes in without escaping                                                                                                       |
| `raw("...")`                                  | the only way to skip escaping, easy to find in a code review                                                                                               |

The `Html` node is replaced whole when it changes (through `innerHTML`). It suits small pieces; a big dynamic part
should become a component.

Limit: the escape decides by the text before the `{}`, and does not understand `<script>` or `<style>` with values inside.

## 4. User HTML, CSS and JS without breaking the theme

**For the whole app:**

```python
App(
    Dash(),
    view,
    theme={"primary": "oklch(0.6 0.2 260)", "radius": "0.5rem"},  # becomes --primary and --radius
    css=["styles/app.css", ":root { --sidebar-width: 18rem }"],  # a path = file; otherwise it is inline CSS
    js=["js/plausible-local.js"],
    head=t"<meta name=description content={DESC}>",
)
```

**Per component:**

- `Element("div", classes="...", style={...}, children...)` is the generic escape hatch.
- `Html(t"...")` is section 3.
- `JsComponent` is for whoever wants to write JS (a chart, an editor):

```python
class Chart(JsComponent):
    module = "js/chart.js"  # exports mount(el, props, emit), update(el, props), unmount(el)
    css = "js/chart.css"


yield Chart(points=s.history, on_pick=Dash.select_point)  # emit("pick", i) calls Dash.select_point(self, i)
```

**Rules to avoid breaking the theme:**

1. CSS goes in layers: `@layer tokens, base, components, user`. User CSS is last and wins
   without `!important`.
2. Everything that is color, radius and spacing uses the variables: `color: var(--muted-foreground)`. Changing the theme changes the
   user's CSS along with it.
3. Files are read from disk, starting at the app's folder; nothing comes from the network. A CSP in `index.html` blocks
   external scripts by default.
4. User JS is trusted (it is the app itself), but it can call any bridge method. That is why the
   handlers validate their input, as in V1.

**The Tailwind problem:**

- The renderer comes compiled, and Tailwind only generates the classes it saw at build. A `classes="mt-7"` written
  by the user would not exist.
- Proposal:
  - layout by props (`gap`, `pad`, `grow`, `cols`, `align`);
  - a small set of utilities already included in the package;
  - an optional `ardor css` command that runs Tailwind's standalone binary over the user's code.
- **ASSUMPTION**: Tailwind v4's standalone binary reads `.py` files as a source. Still to check.

## 5. Python ↔ JS protocol

Everything is JSON. There are only two directions, and only one call waits for a reply.

```text
JS → Python (js_api)                   Python → JS (evaluate_js)
  ready()                                 __ui.mount(tree, theme)
  event(id, name, data, seq)  ──────►     __ui.apply([patch, patch, ...])   (1 batch per event)
  rows(id, start, end, version) ◄────     returns {rows, version}           (the only call with a reply)
```

**Tree (mount):**

```json
{"v": 1, "root": {"id": 1, "t": "row", "k": null, "p": {"grow": 1}, "on": [],
  "c": [{"id": 2, "t": "button", "p": {"text": "Add", "variant": "primary"}, "on": ["click"]}]}}
```

- `id`: stable integer, given by Python. The diff reuses the id of the matched node.
- `k`: optional key to match list children (`key=host.id`). Without it, it matches by position.
- `on`: the events that have a handler. JS only sends what someone listens to, so a `mousemove` with no handler does not
  cross the bridge.

**Patches** (one list per batch, applied in order):

| Patch                                                                                | Use                                               |
| ------------------------------------------------------------------------------------ | ------------------------------------------------- |
| `["set", id, prop, value]`                                                           | change a prop (text, variant, a dialog's `open`)  |
| `["insert", parent, index, node]` / `["remove", id]` / `["move", parent, id, index]` | lists                                             |
| `["replace", id, node]`                                                              | the type changed                                  |
| `["call", id, method, args]`                                                         | imperative actions: `focus`, `scrollTo`, `select` |
| `["theme", {tokens}]` / `["toast", {...}]`                                           | the theme and notices                             |

**Batches:**

- The handler runs and the App does *one* flush, that is, one `evaluate_js`.
- What arrives from threads (Pinga's monitor, a long task) becomes a message in the queue. The App gathers everything and
  flushes at most once per frame (16 ms).

**Events:**

- `event` does not wait for a reply: the change comes back as a patch. The complete cycle of an event is in section 6.
- `seq` guarantees order when the bridge uses several threads. In the spike a lock was needed, because pywebview
  calls the `js_api` from different threads.
- `Input` is "uncontrolled": the browser keeps the text and cursor and sends `change`. Python only sends the
  value back when it differs from what JS sent, otherwise the cursor jumps. The spike already does this check.
- **ASSUMPTION**: sending on every key is acceptable, because a click takes 9 ms round trip. Fast typing
  is still to be measured.

**Big tables:**

- `Table(s.visible, columns=..., row_height=40)` does not put the rows in the tree.
- The tree carries only `count`, `version` and the columns. JS draws the visible rows plus 8 of slack and asks for the
  missing ones with `rows(id, start, end, version)`.
- Filter and sorting run in Python. When the data changes, `version` changes and JS drops the rows it had.
- Measured in the spike, with 50,000 rows: slice in **3.1 ms p50 / 6.2 ms p95**, ~130 nodes in the DOM, and the filter over
  the 50k in Python in 9 ms.
- Variable-height rows stay out of the MVP.

## 6. State, errors and async

**The cycle of an event:**

1. The event enters a queue. Events are handled one at a time, in order of arrival (`seq`).
2. The lib creates a draft of the current state and calls the handler on it.
3. The handler finishes: the draft is frozen as the new state.
4. The view runs again, and the diff computes the patches.
5. The patches and the event's effects (`toast`, `focus`...) go out in a single batch (one `evaluate_js`).

**Errors:**

| Where                                              | What happens                                                                                                                                                                                                                                                              |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| in the handler                                     | the draft is discarded and the state stays as it was. That event's effects are also discarded (no `toast("Saved")` comes out for something that did not save). In an `async def`, only the part after the last `await` is discarded: what was already frozen before stays |
| in the view                                        | the previous screen stays; nothing is applied halfway                                                                                                                                                                                                                     |
| in `background()`                                  | the error comes back as an event: `background(fn, on_done=..., on_error=Dash.failed)`. Without `on_error`, it falls to the default handling below                                                                                                                         |
| default handling, in development (`run(dev=True)`) | red toast with the message, and the full traceback in the terminal with the handler and the line                                                                                                                                                                          |
| default handling, in production                    | `logging` with the traceback, and a generic toast: "Something went wrong"                                                                                                                                                                                                 |

**`async def` handlers:**

```python
class Dash(State):
    async def check_all(self):
        self.checking = True
        results = await check_hosts(self.hosts)  # the screen already shows "checking" while it waits
        self.results, self.checking = results, False
```

- The lib runs an `asyncio` loop on a thread of its own, separate from the window.
- At each `await`, what the handler already changed is frozen and sent. That is why `checking = True` shows up right away.
- After the `await`, the handler continues on a new draft, made from the current state. Other events may have run
  while it waited.
- If two handlers write the same field, the last one wins. It is documented, with no lock.
- `background()` still exists for code that blocks (CPU, sync libraries): it runs in a thread.
- **ASSUMPTION**: freezing at each `await` is the simplest rule that shows progress. Still to validate in V12;
  the alternative is Reflex's `async with self:`, which makes it explicit.

## 7. Lib structure and MVP

```text
ardor/
  pyproject.toml          dependencies: pywebview; the web engine is the system's. No Node for users
  src/ardor/
    __init__.py           only re-exports the public API (short)
    app.py                App, run(), event queue, asyncio loop, batch flush, pages
    state.py              frozen State, draft per event, field descriptors, Field
    tree.py               Node, keys, lazy, diff → patches
    effects/              toast, confirm, background, every, copy, navigate... (the event's ContextVar)
    html.py               t-strings → safe HTML
    theme.py              tokens → CSS variables; light, dark and system; checks contrast
    icons.py              Lucide: only the icons used go to the page
    desktop.py            native menu, window control, file dialogs (pywebview)
    testing.py            Tester: runs the App without a window, clicks by id, checks state and patches
    transport/
      native.py           pywebview: js_api + evaluate_js (default, no port)
      web.py              local WebSocket (optional extra pyardor[web])
    components/
      layout.py           Row, Column, Grid, Center, Spacer, Page, Sidebar, Nav, Separator
      content.py          Text, Heading, Badge, Card, Stat, Icon
      form.py             Button, IconButton, Input, Select, Switch
      data.py             Table
      overlay.py          Dialog, Toast
    static/               compiled renderer (goes in the wheel)
  frontend/               renderer source (TypeScript, esbuild), only for those who develop the lib
  tests/  examples/
```

**MVP: 12 main components**, plus the small pieces and the effects listed after the table.

| Component               | Note                                                                                |
| ----------------------- | ----------------------------------------------------------------------------------- |
| `Row`, `Column`, `Grid` | props `gap`, `pad`, `grow`, `cols`, `align`                                         |
| `Text` (and `Heading`)  | `muted`, `weight`, `size`                                                           |
| `Button`                | shadcn variants: `primary`, `secondary`, `outline`, `ghost`, `destructive`; `icon=` |
| `Input`                 | binds to a `Field`; `on_submit`                                                     |
| `Select`                | list with keyboard and search; the hardest of the MVP                               |
| `Switch`                | binds to the field (`Switch(Dash.dark)`) or receives the value in `on_change`       |
| `Card`                  | `title`, `description`, footer                                                      |
| `Badge`                 | `tone`                                                                              |
| `Table`                 | virtual, sorting in Python, `on_pick`                                               |
| `Dialog`                | native `<dialog>`: trapped focus and `Esc` come from the browser                    |
| `Toast`                 | drawn by the lib; triggered by the `toast()` effect                                 |
| `Sidebar`               | with `Nav` and an active item                                                       |

**Small pieces, also in the MVP** (each one is little code): `Heading`, `Center`, `Spacer`, `Page`, `Nav`,
`Separator`, `Stat`, `Icon`, `IconButton`.

**Effects in the MVP:** `toast()`, `background()`, `set_theme()`.

The rest is in [appendix B](#appendix-b-full-catalog-map), with the phase of each item.

Icons: the Lucide set (the same as shadcn), as inline SVG with only the icons used. Pinga already does this
in `shared/icons/`.

## 8. Frontend: plain JS, Preact, Solid or Radix?

The central point: **Python decides what changed.** JS receives "change prop `text` of node 7" and applies it.

| Option                                  | What it gains                                                                                                                 | What it costs                                                                                                                                                          | Verdict                  |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------ |
| **Plain JS**                            | applies the patch straight to the element (`Map` id → element); the smallest bundle (spike: 14 KB **without** gzip, JS + CSS) | complex components by hand, or with Zag.js                                                                                                                             | **core**                 |
| **Preact 11**                           | JSX to write components; 5.2 KB gzip (+4.0 KB for `compat`)                                                                   | a VDOM that redoes in JS the diff Python already did                                                                                                                   | not in the core          |
| **Solid 2**                             | fine-grained reactivity, no VDOM                                                                                              | 9.6 KB + 17.5 KB gzip (`solid-js` + `@solidjs/web`); signals in JS duplicate Python's reactivity; shadcn only in community ports (solid-ui, shadcn-solid with Kobalte) | not worth it             |
| **Radix / Base UI via `preact/compat`** | the real shadcn components                                                                                                    | **no official support**, with open issues in Preact and Base UI                                                                                                        | no                       |
| **Vanilla Zag.js** (`@zag-js/vanilla`)  | state machines with ARIA and keyboard for select, combobox, menu, popover, no framework                                       | one more dependency per component; size still to be measured                                                                                                           | **for the complex ones** |

### 8.1 What the research found

- **shadcn today:** the default for a new project is **Base UI** since July 2026. Radix is still supported, and
  React Aria is the third option. Official support is React only; Vue, Svelte and Solid are community ports.
  ([changelog](https://ui.shadcn.com/docs/changelog/2026-07-base-ui-default), [CLI](https://ui.shadcn.com/docs/cli))
- **shadcn theme:** `:root` and `.dark` with colors in `oklch`; default `--radius` `0.625rem`.
  - Variables: `background`, `foreground`, `card`, `popover`, `primary`, `secondary`, `muted`, `accent` (each
    with `-foreground`), `destructive`, `border`, `input`, `ring`, `chart-1..5` and `sidebar-*`.
  - `ardor` uses exactly these names, so a theme made in shadcn's generator works pasted in.
  - ([theming](https://ui.shadcn.com/docs/theming))
- **Radix on Preact:**
  - Radix asks for `react` 16.8–19 and does not mention Preact.
  - In Preact's repository there are Slider issues still open and PRs closed without merge to adjust the timing
    of the effects Radix expects.
  - Base UI 1.9 accepts React 17–19, but has an open issue about a crash with `preact/compat`.
  - Conclusion: it partly works, and each update is a bet.
  - ([preact#3666](https://github.com/preactjs/preact/issues/3666), [base-ui#4670](https://github.com/mui/base-ui/issues/4670))
- **No framework:**
  - Native `<dialog>`: focus, inert background and `Esc` come from the browser; Baseline since 2022.
  - The `popover` attribute: top layer and close on outside click; Baseline since 2024.
  - `@floating-ui/dom` only positions.
  - `@zag-js/vanilla` (1.49) gives the accessible behavior.
  - The styleable `<select>` (`appearance: base-select`) is **not** an option: Firefox does not have it, and WebKit only has
    it in new versions.
  - ([dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog),
    [popover](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/popover),
    [zag vanilla](https://registry.npmjs.org/@zag-js/vanilla/latest),
    [base-select](https://caniuse.com/mdn-css_properties_appearance_base-select))
- **PEP 750:** status Final, in Python 3.14. The stdlib has no escape helper for t-strings: only
  `string.templatelib.convert` and the old `html.escape`. The PEP's `html()` is an example outside the stdlib.
  ([PEP 750](https://peps.python.org/pep-0750/), [templatelib](https://docs.python.org/3/library/string.templatelib.html))

**Proposal:**

- Core in plain JS.
- `Dialog` on `<dialog>`; `Toast` and `Popover` on `popover`.
- `Select`, `Combobox` and `DropdownMenu` with vanilla Zag.js + Floating UI.
- Everything styled with shadcn's classes and variables.
- **Caveat:** V12 must measure Zag's weight (**ASSUMPTION**: in the range of a few KB per component).

### 8.2 Web engines: what each system uses

The lib does not choose the engine: pywebview uses what the system has.

| System              | Engine                                | Version                            |
| ------------------- | ------------------------------------- | ---------------------------------- |
| Linux (as in Pinga) | Qt WebEngine (Chromium), from PySide6 | comes with PySide6: recent         |
| Linux with GTK      | WebKitGTK                             | **the distribution's**: may be old |
| Windows             | WebView2 (Chromium)                   | updated by the system itself       |
| macOS               | WKWebView (the same as Safari)        | **the installed macOS's**          |

The shadcn look uses new CSS and HTML features:

| Feature       | What for                                          | Safari (WKWebView) from |
| ------------- | ------------------------------------------------- | ----------------------- |
| `oklch()`     | the theme colors                                  | 15.4                    |
| `@layer`      | user CSS winning without `!important` (section 4) | 15.4                    |
| `<dialog>`    | `Dialog`, `Sheet`                                 | 15.4                    |
| `color-mix()` | hover tones and borders                           | 16.2                    |
| `popover`     | `Popover`, `Tooltip`, `Toast`                     | 17                      |

**ASSUMPTION**: the Safari versions are from memory; check caniuse before fixing them. Recent Chromium has
all of them.

**Proposal:**

- Minimum version: the engine must have `popover`. That means Safari 17 on macOS, an equivalent WebKitGTK
  on Linux, and any WebView2.
- On startup, the renderer tests the features (`CSS.supports`, `HTMLElement.prototype.togglePopover`). If any is
  missing, it shows a clear message saying what to update, instead of a broken screen.
- Plan B, if the minimum cuts off too many people: colors computed in Python (no `color-mix`) and positioning
  by Floating UI without `popover`. It costs more CSS and JS; only worth it if V12 shows it is needed.

## 9. Modes: native, browser and phone

The protocol in section 5 is only JSON. For the renderer, switching mode means swapping two functions: `send` (JS →
Python) and `apply` (Python → JS). `State`, the view and the components stay the same.

| Mode                                   | Transport                                                                                             | Port                     | Note                                                                                                      |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------- | ------------------------ | --------------------------------------------------------------------------------------------------------- |
| **native** (default)                   | pywebview's `js_api` + `evaluate_js`                                                                  | no                       | measured: 9 ms from click to screen                                                                       |
| **browser** (`App(...).run(web=True)`) | WebSocket on a local server                                                                           | yes, 127.0.0.1           | also serves to develop with hot reload; one `State` per tab                                               |
| **phone**                              | the same browser mode, inside a Briefcase app with `toga.WebView` pointing at 127.0.0.1 (the V7 path) | yes, only inside the app | `toga.WebView` has no `js_api`; V10's queue took 8 to 53 ms, so the WebSocket should win (**ASSUMPTION**) |

- Browser mode needs an optional dependency (`pyardor[web]`), because the stdlib has no WebSocket.
  **ASSUMPTION**: Starlette + uvicorn, as in V3/V7.
- With browser mode reachable by other people, things the native mode does not have come in: a state per user,
  login, CSRF and limits. Out of the MVP, which only listens on 127.0.0.1, with a token as in Pinga.
- NiceGUI does the opposite: always a server, even with `native=True`. Here native stays without a port.

**Phone with native widgets, like React Native:** out of scope. It would be a second renderer, one per
platform (it is what Toga does), and the shadcn look would be lost. The same protocol would allow a Toga
renderer in the future, but that is another lib.

**Distributing an app made with the lib:**

- Paths: PyInstaller (one executable) or Briefcase (an installer per system and phone). Both bundle
  Python, the lib and the renderer; the web engine is the system's.
- The weight comes from the engine on Linux: with Qt, PySide6 goes along. V7's package (Briefcase, Qt) came to **238 MB**
  (measured).
- On Windows and macOS, the WebView is the system's and does not go in the package. **ASSUMPTION**: the package ends up much smaller,
  but it was not measured.
- On Linux, using WebKitGTK instead of Qt would take PySide6 out of the package, but it is not installed here to test.

## 10. Quality: accessibility, development and theme

**Accessibility** (a rule for every component, not just the select's risk):

- Every interactive component works with the keyboard: `Tab`, `Enter`, `Space`, arrows and `Esc` where it makes sense.
- Focus always shows (`--ring`), and `Dialog` and `Sheet` return focus on close.
- Native elements (`<button>`, `<dialog>`, `<input>`) when they exist; in the others, `role` and `aria-*` come from Zag.
- `Input`, `Select` and `Switch` without a label produce a warning in development mode.
- `theme.py` checks the tokens' contrast (text on background, AA level) and warns when generating the theme.
- Animations respect `prefers-reduced-motion`.
- Test: the `Tester` navigates by keyboard only; in V12, a manual test with a screen reader.

**Development:**

- `run(dev=True)`: reloads on saving an app file; with `ARDOR_DEVTOOLS=1` it turns on the WebView's DevTools (pywebview's `debug=True`,
  which opens a debug port on localhost); shows errors as in section 6.
- Browser mode (`run(web=True)`) lets you use the DevTools of the browser you already use.
- Usage errors with a message that says what to do, for example: "`Switch` received `True`; pass the field
  (`Dash.dark`) or an `on_change=`".
- **ASSUMPTION**: on reload, the state starts from zero; keeping the state across reloads is left for later.

**Theme:**

- `theme="light"`, `"dark"` or **`"system"`**, which follows `prefers-color-scheme` and changes along when the system
  switches.
- `theme={...}` with own tokens, in shadcn's names (section 8.1).

## 11. What the lib will not do

> Revised on 2026-12-18: public sites with server-side rendering and SEO, a web server for many
> users, native widgets on the phone and the use of external JS and CSS libs became plans for the
> future (see the issues). Not requiring JS, CSS
> or Node from the lib's users still holds. The list below is the original.

- **Web server for many users.** Browser mode is local, for development and use on the machine itself;
  there is no login, scaling or deploy.
- **Native widgets on the phone** (like React Native). The phone uses a WebView (section 9).
- **Requiring JS, CSS or Node from users.** They exist as an escape hatch (sections 3 and 4), never as a
  requirement.
- **Public sites**: server-side rendering, SEO.
- **WebViews below the minimum** in section 8.2.
- **Everything at once.** The whole catalog (appendix B) comes in, but in phases (section 12): MVP, then v1,
  then the rest.
- **Compatibility with tuitela.** They are independent projects; the lib copies ideas, not required code.

## 12. Phases and when to stop

Goals proposed by me; adjust after V12.

| Phase              | Delivery                                                                      | To move on                                                                                                                                    | Rethink if                                                                                                                                                                                           |
| ------------------ | ----------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **V12** (in Pinga) | all of Pinga, made with the MVP                                               | click → screen < 16 ms p95; view + diff < 2 ms; frontend < 50 KB gzip; lines of Python ≤ V1's 274; dialog and select usable by keyboard alone | the Zag select fails with keyboard or screen reader, or goes over 30 KB gzip → test Preact + Base UI only on the complex components. View + diff > 5 ms in Pinga → evaluate per-component reactivity |
| **Lib MVP**        | installable package, the 12 + small pieces, `Tester`, examples, documentation | a second real app, not Pinga, made without writing JS                                                                                         | more than ~20% of the screen needed `Html` or `JsComponent` → the catalog does not cover real use                                                                                                    |
| **v1**             | browser mode, pages, native menu, the catalog's v1 items                      | app packaged and running on Linux and Windows                                                                                                 | the minimum WebView version (8.2) cuts off too many people → CSS plan B                                                                                                                              |
| **later**          | the rest of the catalog, on demand                                            | —                                                                                                                                             | —                                                                                                                                                                                                    |

## 13. Risks and what V12 must validate

**Spike numbers** (measured on this PC, Linux with Qt WebEngine, like the other variants):

|                                  | Spike                         | V1           | V4                                  |
| -------------------------------- | ----------------------------- | ------------ | ----------------------------------- |
| Click → patch on screen          | **8.9 ms p50 / 10.4 ms p95**  | not measured | not measured                        |
| Table slice (50k rows)           | 3.1 ms p50                    | none         | none                                |
| Memory (all processes)           | 552 MB                        | 695 MB¹      | 832 MB¹                             |
| Open until the screen is mounted | 1.0 s²                        | 1.4 s        | 3.1 s                               |
| Frontend                         | 14 KB without gzip (JS + CSS) | ~800 lines   | 443 KB JS (142 KB gzip) + 50 KB CSS |

¹ From `tools/measure.py` with 500 hosts. The spike does not load Pinga's core (SQLite, monitor), so the
fair comparison is left for V12.
² Measured from inside the script, not by `measure.py`. Not comparable yet.

**Risks:**

1. **Select and combobox accessibility without Radix.** Mitigation: vanilla Zag.js (state machines with ARIA),
   native `<dialog>` and `popover`, and a keyboard and screen reader test in V12.
2. **Phone.** In `toga.WebView` there is no `js_api`. The plan is browser mode (local WebSocket) inside the
   app (section 9), not V10's queue, which took **8 to 53 ms** per call (measured).
3. **Threads.** pywebview calls the `js_api` from several threads. The lib serializes events in a queue, and each
   `evaluate_js` must be safe outside the window's thread (**ASSUMPTION** for the Qt backend; the spike
   showed no error).
4. **A slow handler blocks the following events.** Heavy work goes to `async def` or `background()`
   (section 6). With `async`, two handlers may write the same field: the last one wins.
5. **Memory.** The WebView costs ~550 MB on Linux with Qt. On Windows (WebView2) and macOS (WKWebView) it was not
   measured.
6. **Precompiled Tailwind** (section 4).
7. **Maintenance:** each new component is Python + JS + CSS + tests.
8. **Draft and descriptors (section 2).** Copying the state on each event is a shallow copy (cheap), but a nested
   sub-state (`self.settings.dark = ...`) must also become a draft, and the error when assigning outside a
   handler must be clear. The `Switch(Dash.dark)` binding must work with sub-states and with list
   items.
9. **Different web engines** (section 8.2). An old macOS or WebKitGTK may not have `popover` or
   `color-mix`.
10. **Scope.** The catalog has about 90 items: months of work. The phases in section 12 and the list in section 11
    are there to hold that back.
11. **Package size on Linux:** 238 MB with Qt (section 9).

**V12 metrics** (the same Pinga app, measured like V1 and V4):

- memory with 500 hosts and open time, by `tools/measure.py`;
- click → patch p50/p95, and typing 30 fast keys (is the cursor stable?);
- view + diff per event in the real Pinga (goal: under 2 ms);
- table slice and scrolling with no gaps, with 50k hosts;
- frontend size (gzip), against V4's 142 KB;
- lines of Python in the app, against V1's 274 and V4's 411 + TSX;
- memory after 10 minutes of monitor events (leak of nodes in JS's `Map`);
- functionality: dialog and select usable by keyboard alone;
- C + B state: cost of the draft per event, assignment outside a handler raises an error, `Switch(Dash.dark)` with
  two fast clicks ends equal to the screen;
- `async`: the intermediate state shows on screen during the `await`;
- error in a handler: state intact and a toast in development mode;
- feature test on startup (section 8.2) with a clear message.

## Appendix A. The three styles with the same dashboard

The example has a sidebar, three cards, a filterable server table, a "new server" form and a dark
theme.

### A. `with` + reactive values (NiceGUI style)

```python
from ardor import ui, reactive

hosts = reactive(load_hosts())
query = reactive("")
dark = reactive(True)


def visible():
    return [h for h in hosts() if query() in h.name]


with ui.row(grow=True):
    with ui.sidebar():
        ui.text("Pinga", weight="bold")
        ui.nav("Dashboard", icon="layout-dashboard", active=True)
        ui.switch("Dark", value=dark)  # binds both ways
    with ui.page():
        ui.heading("Dashboard")
        with ui.grid(cols=3):
            ui.stat("Servers", lambda: len(visible()))
            ui.stat("Online", lambda: sum(h.online for h in visible()))
            ui.stat("Offline", lambda: sum(not h.online for h in visible()))
        with ui.card(title="New server"):
            name = ui.input("Name", placeholder="srv-01")
            ui.button("Add", variant="primary", on_click=lambda: hosts.set([*hosts(), Host(name.value)]))
        ui.input("Filter", value=query)
        ui.table(visible, columns=COLUMNS)

ui.run(theme=lambda: "dark" if dark() else "light")
```

- Good: short, anyone who knows NiceGUI reads it at once, and only the props with a `lambda` are recomputed.
- Bad: the structure is built once. An `if m.loading:` or a `for` that changes size does not update:
  it needs a separate `@ui.refreshable`. The lambdas hide dependencies, and testing requires building the tree.

### B. State as a mutable class + view function (Reflex, or Flet's declarative mode)

```python
from ardor import ui


class Dash(ui.State):
    hosts: list[Host] = []
    query: str = ""
    name: str = ""
    dark: bool = True

    @ui.computed
    def visible(self) -> list[Host]:
        return [h for h in self.hosts if self.query in h.name]

    def add(self):
        self.hosts = [*self.hosts, Host(self.name)]
        self.name = ""


def dashboard(s: Dash):
    return ui.row(
        ui.sidebar(
            ui.text("Pinga", weight="bold"),
            ui.nav("Dashboard", icon="layout-dashboard", active=True),
            ui.switch("Dark", value=s.dark, on_change=Dash.set_dark),
        ),
        ui.page(
            ui.heading("Dashboard"),
            ui.grid(ui.stat("Servers", len(s.visible)), ui.stat("Online", ...), ui.stat("Offline", ...), cols=3),
            ui.card(
                ui.input("Name", value=s.name, on_change=Dash.set_name),
                ui.button("Add", on_click=Dash.add, variant="primary"),
                title="New server",
            ),
            ui.input("Filter", value=s.query, on_change=Dash.set_query),
            ui.table(s.visible, columns=COLUMNS),
        ),
        grow=True,
    )


ui.run(Dash, dashboard, theme=lambda s: "dark" if s.dark else "light")
```

- Good: the state is in one place; whoever comes from Reflex feels at home. Since `ardor` does not compile the view to JS, here
  `s.visible` is a real value and `if`/`for` work (unlike Reflex).
- Bad: with mutable state, the lib has to watch each assignment to know what changed (a proxy), and
  `self.hosts.append(x)` without reassigning goes unnoticed.
  The auto-generated `set_dark`/`set_name` are magic.

### C. Immutable Model + functions + view that `yield`s (tuitela style)

```python
from ardor import App, Badge, Button, Card, Field, Grid, Heading, Input, Model, Nav, Page, Row, Sidebar
from ardor import Stat, Switch, Table, Text


class Dash(Model):
    hosts: tuple[Host, ...] = ()
    query: Field = Field()
    name: Field = Field()
    dark: bool = True

    @property
    def visible(self) -> tuple[Host, ...]:
        return tuple(h for h in self.hosts if self.query.value in h.name)


def add(m: Dash) -> Dash:
    if not m.name.value.strip():
        return m
    return m.set(hosts=(*m.hosts, Host(m.name.value.strip())), name=Field())


def set_dark(m: Dash, dark: bool) -> Dash:
    return m.set(dark=dark)


def view(m: Dash):
    with Row(grow=1):
        with Sidebar():
            yield Text("Pinga", weight="bold")
            yield Nav("Dashboard", icon="layout-dashboard", active=True)
            yield Switch(m.dark, "Dark", on_change=set_dark)
        with Page():
            yield Heading("Dashboard")
            with Grid(cols=3):
                yield Stat("Servers", len(m.visible))
                yield Stat("Online", sum(h.online for h in m.visible))
                yield Stat("Offline", sum(not h.online for h in m.visible))
            with Card(title="New server"):
                yield Input(m.name, placeholder="srv-01", on_submit=add)
                yield Button("Add", on_click=add, variant="primary")
            yield Input(m.query, placeholder="Filter")
            if not m.visible:
                yield Text("No servers", muted=True)
            yield Table(m.visible, columns=COLUMNS)


App(Dash(hosts=load_hosts()), view, theme="dark").run()
```

- Good:
  - One rule: the view is a function of the state. `if`, `for` and a "no servers" message work with nothing special.
  - `Input(m.query)` binds by itself (the App finds the `Field` by identity, as in tuitela): no `set_query`.
  - Each handler is a pure function `(m) -> m`, testable with an `assert`, and tuitela's `Tester` runs the whole app
    without a window.
  - It is the model you already maintain in tuitela, and parts such as `Model`, `Field` and the `Tester` can be
    reused or copied.
- Bad:
  - The view runs whole on every event. Measured in `diff_bench.py`:
    0.04 ms (13 nodes), **0.60 ms (313 nodes)**, 7.2 ms (3013 nodes). Big tables and lists stay out of the tree
    (section 5), and `lazy(card, host)` reuses a subtree when the arguments did not change.
  - It demands immutability discipline (tuples, `.set()`).

**Why the base is C:** it is the only one of the three where the screen's structure is also reactive with no extra mechanism, and
the cost was measured and fits in a frame (16 ms) with room up to about a thousand nodes. The final recommendation (section 2) keeps
that base and brings in B's ergonomics.

## Appendix B. Full catalog (map)

The names follow tuitela, which already has almost all of this for the terminal. The look comes from shadcn, and from NiceGUI and Flet
whatever they have extra. Phases:

- **MVP**: the 12 in section 7 and the small pieces.
- **v1**: what a real app asks for right after.
- **later**: the rest.
- **future**: ideas that come in later, after "later" (end of this appendix).

In the "base" column, "native" is the browser's HTML element, "Zag" is `@zag-js/vanilla` and "by hand" is the renderer's own
JS.

### Layout

| Component                  | What it does                                                                           | Phase   | Base                     |
| -------------------------- | -------------------------------------------------------------------------------------- | ------- | ------------------------ |
| `Row`, `Column`            | side by side / stacked; `gap`, `align`, `justify`, `grow`, `wrap`                      | MVP     | flexbox                  |
| `Grid`, `Span`             | column grid (`cols=3` or `"240px 1fr"`), `min_cell=` for responsive; `Span(x, cols=2)` | MVP     | CSS grid                 |
| `Stack`                    | layers one over another (badge over avatar)                                            | v1      | CSS grid                 |
| `Center`, `Spacer`         | center; push the rest to the end                                                       | MVP     | flexbox                  |
| `Page`                     | main area with scrolling and padding                                                   | MVP     | `<main>`                 |
| `Sidebar`, `Nav`           | collapsible sidebar, items with icon and active                                        | MVP     | by hand                  |
| `BottomNav`                | the main pages at the bottom of a narrow `AppShell`, as in a phone app                 | done    | `<nav>`                  |
| `Split`                    | two panels with a draggable divider. Left in 0.0.17: `Resizable` covers it             | removed | by hand (pointer events) |
| `Scroll`                   | area with its own scroll; `follow=` for logs                                           | v1      | `overflow`               |
| `Tabs`                     | tabs; `body=` the active page                                                          | v1      | Zag (`tabs`)             |
| `Accordion`, `Collapsible` | sections that open and close                                                           | v1      | native `<details>`       |
| `Separator`                | line, with an optional label                                                           | MVP     | `<hr>`                   |
| `Fit`                      | picks the child by width (`Fit({0: narrow, 900: wide})`)                               | done    | `ResizeObserver`         |

### Content

| Component         | What it does                                                       | Phase | Base                                                       |
| ----------------- | ------------------------------------------------------------------ | ----- | ---------------------------------------------------------- |
| `Text`, `Heading` | text with `muted`, `weight`, `size`, `truncate`                    | MVP   | `<p>`, `<h1>`…                                             |
| `Card`            | card with `title`, `description`, actions in the footer            | MVP   | `<section>`                                                |
| `Stat`            | big number with a label and variation (`+4%`)                      | MVP   | by hand                                                    |
| `Badge`           | label with `tone`                                                  | MVP   | `<span>`                                                   |
| `Icon`            | Lucide icon, only the used ones go in the package                  | MVP   | inline SVG                                                 |
| `Avatar`          | image or initials                                                  | v1    | `<img>`                                                    |
| `Image`           | local or `data:` image; `fit=`                                     | v1    | `<img>`                                                    |
| `Link`            | external link (opens in the system browser) or internal navigation | v1    | `<a>` + bridge                                             |
| `Kbd`             | key (`ctrl+k`)                                                     | v1    | `<kbd>`                                                    |
| `Code`            | code block with highlighting                                       | later | **ASSUMPTION**: Shiki or highlight.js, loaded only if used |
| `Markdown`        | markdown text, with escaping                                       | later | parser in Python → `Html`                                  |
| `Empty`           | empty state with icon, text and action                             | v1    | by hand                                                    |
| `Skeleton`        | "loading" block                                                    | v1    | CSS                                                        |

### Input

| Component              | What it does                                                           | Phase | Base                          |
| ---------------------- | ---------------------------------------------------------------------- | ----- | ----------------------------- |
| `Button`, `IconButton` | shadcn variants, `icon=`, `loading=`                                   | MVP   | `<button>`                    |
| `Input`                | binds to a `Field`; `password`, `prefix`, `suffix`, `on_submit`        | MVP   | `<input>`                     |
| `TextArea`             | several lines, `auto_grow`                                             | v1    | `<textarea>`                  |
| `Number`               | number with step, minimum and maximum                                  | v1    | `<input type=number>`         |
| `Switch`               | binds to the field (`Switch(Dash.dark)`) or `on_change`                | MVP   | `<button role=switch>`        |
| `Checkbox`             | same as `Switch`, with a mixed state                                   | v1    | `<input type=checkbox>`       |
| `RadioGroup`           | one option among a few                                                 | v1    | Zag (`radio-group`)           |
| `Slider`               | value or range (`(10, 80)`); `step`, `marks`                           | v1    | Zag (`slider`)                |
| `Select`               | one option from a list, with keyboard                                  | MVP   | Zag (`select`) + Floating UI  |
| `Combobox`             | select with search, `multi=True`, options coming from Python on demand | v1    | Zag (`combobox`)              |
| `Tags`                 | editable list of labels                                                | later | Zag (`tags-input`)            |
| `DatePicker`           | date or range                                                          | later | Zag (`date-picker`)           |
| `ColorPicker`          | color                                                                  | later | Zag (`color-picker`)          |
| `FileDrop`             | drag files; returns local paths                                        | later | pywebview bridge              |
| `Form`                 | joins fields with validation and submit; errors per field              | v1    | by hand, validation in Python |

### Data

| Component                                      | What it does                                               | Phase | Base                                                          |
| ---------------------------------------------- | ---------------------------------------------------------- | ----- | ------------------------------------------------------------- |
| `Table`                                        | virtual, slices from Python, sorting, selection, `on_pick` | MVP   | by hand (section 5)                                           |
| `List`                                         | virtual list of items with one component per row           | v1    | same as `Table`                                               |
| `Tree`                                         | tree with expand, selection and on-demand loading          | later | Zag (`tree-view`)                                             |
| `Pagination`                                   | pages                                                      | v1    | by hand                                                       |
| `Log`                                          | lines that arrive and scroll by themselves                 | later | same as `List`                                                |
| `Chart` (`LineChart`, `BarChart`, `Sparkline`) | simple SVG charts                                          | later | SVG generated in Python; a `JsComponent` for the complex ones |

### Feedback and overlay

| Component                     | What it does                                | Phase | Base                           |
| ----------------------------- | ------------------------------------------- | ----- | ------------------------------ |
| `Dialog`                      | modal window; `open` in the state           | MVP   | native `<dialog>`              |
| `Sheet`                       | panel that slides from the edge             | v1    | `<dialog>` + CSS               |
| `Popover`                     | box attached to an element                  | v1    | native `popover` + Floating UI |
| `Tooltip`                     | hint on mouse hover                         | v1    | `popover="hint"` + Floating UI |
| `DropdownMenu`, `ContextMenu` | menus with shortcuts and submenus           | v1    | Zag (`menu`)                   |
| `CommandPalette`              | `ctrl+k` with fuzzy search                  | later | Zag (`combobox`)               |
| `Alert`                       | fixed notice on the page with `tone`        | v1    | by hand                        |
| `Progress`, `Spinner`         | bar (with or without a value) and indicator | v1    | `<progress>` / CSS             |
| `Toast`                       | temporary notice (effect, below)            | MVP   | `popover="manual"`             |

**More from shadcn and desktop apps** (what was not above yet)

| Component               | What it does                                                                    | Phase | Base                 |
| ----------------------- | ------------------------------------------------------------------------------- | ----- | -------------------- |
| `Header`, `StatusBar`   | top bar with title and actions; status bar at the bottom (counters, connection) | v1    | by hand              |
| `Toolbar`               | row of `IconButton` with separators and tooltip                                 | v1    | by hand              |
| `Menubar`               | "File / Edit" menu drawn on the page (when the window is frameless)             | later | Zag (`menu`)         |
| `Breadcrumb`            | path of the current page                                                        | v1    | `<nav>`              |
| `Toggle`, `ToggleGroup` | button that stays pressed; a "segmented control" style group (list / grid)      | v1    | Zag (`toggle-group`) |
| `HoverCard`             | card on hovering over a name                                                    | later | `popover="hint"`     |
| `Stepper`               | steps of a wizard (1 → 2 → 3)                                                   | later | by hand              |
| `Timeline`              | events in order (history of checks)                                             | later | by hand              |
| `Calendar`              | calendar fixed on the page (`DatePicker` uses it)                               | later | Zag (`date-picker`)  |
| `InputOTP`              | 6-digit code                                                                    | later | Zag (`pin-input`)    |
| `Rating`                | stars                                                                           | later | Zag (`rating-group`) |
| `Carousel`              | items in sequence with arrows                                                   | later | Zag (`carousel`)     |
| `AspectRatio`           | box that keeps the proportion (video, image)                                    | later | CSS `aspect-ratio`   |
| `Resizable`             | group of several resizable panels (`Split` generalized, like shadcn's)          | done  | by hand              |

**Desktop** (comes from pywebview, checked on the installed 6.2.1: `create_window`, `webview.menu`, `Window` methods)

| Feature                        | How it looks in the lib                                                                                          | Phase | Base                                                                                                    |
| ------------------------------ | ---------------------------------------------------------------------------------------------------------------- | ----- | ------------------------------------------------------------------------------------------------------- |
| Native window menu             | `App(..., menu=[Menu("File", [Action("Open", Dash.open, key="ctrl+o"), Separator()])])`                          | v1    | `webview.menu.Menu`, `MenuAction`, `MenuSeparator`                                                      |
| Several windows                | `window(view, state=..., title=...)` as an effect; each window with its own view and the same `State` or its own | later | `create_window`                                                                                         |
| Frameless window               | `App(frameless=True)` + `TitleBar()` with a drag area and minimize, maximize and close buttons                   | later | `frameless`, `DRAG_REGION_SELECTOR`, `minimize`, `maximize`                                             |
| Window control                 | effects `minimize()`, `maximize()`, `fullscreen()`, `on_top()`, `set_title()`, `resize()`                        | v1    | `Window` methods                                                                                        |
| Confirm on close               | `App(confirm_close=True)` or `on_close=Dash.before_close`                                                        | v1    | `confirm_close`                                                                                         |
| File dialogs                   | `open_file`, `save_file`, `pick_folder` (already in the effects)                                                 | v1    | `create_file_dialog`                                                                                    |
| Dragging files onto the window | `FileDrop(on_drop=Dash.import_files)` receives paths                                                             | later | bridge; **ASSUMPTION**: the file's full path arrives through pywebview                                  |
| Screens                        | `screens()` to open the window on the right monitor                                                              | later | `webview.screens`                                                                                       |
| System tray                    | `Tray(icon, menu=[...])`                                                                                         | later | **pywebview does not have it**; **ASSUMPTION**: Qt's `QSystemTrayIcon`, already installed, or `pystray` |
| System notification            | `notify(title, text)` (different from `toast`, which stays inside the window)                                    | later | **pywebview does not have it**; **ASSUMPTION**: Qt or the WebView's Notification API                    |

**Effects** (functions called from inside a handler; see section 2)

| Function                                                  | What it does                                                                      | Phase |
| --------------------------------------------------------- | --------------------------------------------------------------------------------- | ----- |
| `toast(text, tone=)`                                      | temporary notice                                                                  | MVP   |
| `confirm`, `prompt`, `choose`, `alert`                    | ready-made questions; the answer comes back in a method (`on_yes=`, `on_answer=`) | v1    |
| `background(fn, *args, on_done=, on_progress=)`, `cancel` | work in a thread; result and progress come back as events                         | MVP   |
| `every(seconds, method)`                                  | timer                                                                             | v1    |
| `open_file`, `save_file`, `pick_folder`                   | native system dialogs (from pywebview)                                            | v1    |
| `copy(text)`                                              | clipboard                                                                         | v1    |
| `focus(id)`, `scroll_to(id)`                              | imperative actions (the `call` patch)                                             | v1    |
| `navigate(route)`                                         | switch page (section below)                                                       | v1    |
| `set_theme(mode)`                                         | light, dark or system                                                             | MVP   |

### App and structure

- `App(state, view, theme=, css=, js=, title=, size=)`; `App.run(web=False)`.
- `State`, `Field`; `lazy(fn, *args)` to reuse subtrees; `key=` on any component.
- Pages (v1): `App(..., pages={"/": dashboard, "/servers": servers})`. The route lives in the `State`
  (`self.route`), so switching page is just another state change. There is no separate router.
- Shortcuts (v1): `App(..., keys={"ctrl+k": Dash.open_palette})`, shown in the `CommandPalette`.
- Escape hatches: `Html(t"...")`, `Element("div", ...)` and `JsComponent` (sections 3 and 4).
- Tests: `Tester(App(...))` with `click`, `type`, `press` and `assert_state`, without a window.

**Decided:** here it is `Column`, as in Flet and NiceGUI. tuitela keeps `Col`: the two projects
are independent, and this lib changes nothing there.

**Ideas for the future** ("future" phase: they come in later, with no deadline)

Layout

| Component      | What it does                                                                  | Base                         |
| -------------- | ----------------------------------------------------------------------------- | ---------------------------- |
| `Wrap`         | items that wrap lines (labels, small cards)                                   | flexbox `wrap`               |
| `Dock`         | fixed edges (top, bottom, sides) around the body, like tuitela's `Dock`       | CSS grid                     |
| `Container`    | centered maximum width (reading pages, forms)                                 | CSS                          |
| `Sticky`       | something that sticks to the top when scrolling (section header)              | `position: sticky`           |
| `Masonry`      | grid of different heights (gallery, notes)                                    | CSS grid / by hand           |
| `DockLayout`   | panels the user drags, groups into tabs and splits, like in VS Code           | by hand (the biggest of all) |
| `MasterDetail` | list on the left and detail on the right; becomes a single screen when narrow | `Resizable` + `Fit`          |

Content and visualization

| Component                   | What it does                                           | Base                       |
| --------------------------- | ------------------------------------------------------ | -------------------------- |
| `RelativeTime`              | "3 min ago", updated in JS with no trip to Python      | `Intl.RelativeTimeFormat`  |
| `Number`/`Money` (display)  | number, currency and percentage in the locale's format | `Intl.NumberFormat`        |
| `Highlight`                 | marks the searched part inside a text                  | `<mark>`                   |
| `Descriptions`              | list of "label: value" (details of a server)           | `<dl>`                     |
| `PropertyGrid`              | editable property inspector, typical of a desktop app  | by hand                    |
| `JsonView`, `Pretty`        | any Python value as an expandable tree                 | `Tree`                     |
| `Traceback`                 | a formatted exception, with the code of each frame     | `Code`                     |
| `Diff`                      | difference between two texts, side by side or inline   | diff in Python (`difflib`) |
| `QRCode`                    | QR of a text                                           | SVG generated in Python    |
| `Video`, `Audio`            | local media                                            | `<video>`, `<audio>`       |
| `Gauge`, `Donut`, `Heatmap` | more charts                                            | SVG generated in Python    |
| `Clock`, `Countdown`        | clock and countdown                                    | local JS                   |

Input

| Component                       | What it does                                                    | Base                            |
| ------------------------------- | --------------------------------------------------------------- | ------------------------------- |
| `Search`                        | search with suggestions coming from Python and a shortcut (`/`) | `Combobox`                      |
| `TimePicker`, `DateRangePicker` | time; date range                                                | Zag (`date-picker`)             |
| `MaskedInput`                   | phone, CPF, card                                                | by hand                         |
| `PasswordStrength`              | password strength while typing                                  | by hand                         |
| `Editable`                      | text that becomes a field on click (rename)                     | Zag (`editable`)                |
| `KeyValueEditor`                | editable key → value rows (environment variables)               | by hand                         |
| `TransferList`                  | move items between two lists                                    | by hand                         |
| `Cascader`                      | choice in levels (country → state → city)                       | by hand                         |
| `FilterBuilder`                 | build filters ("status is online and latency > 100")            | by hand                         |
| `ShortcutRecorder`              | record a key combination to configure shortcuts                 | by hand                         |
| `CodeEditor`                    | code editor                                                     | `JsComponent` (e.g. CodeMirror) |
| `RichText`                      | formatted text                                                  | `JsComponent` (e.g. TipTap)     |
| `SignaturePad`, `Drawing`       | draw with mouse or pen                                          | `<canvas>`                      |
| `ImageCrop`                     | crop an image                                                   | by hand                         |

Data and apps

| Component               | What it does                                         | Base                          |
| ----------------------- | ---------------------------------------------------- | ----------------------------- |
| `DataGrid`              | table with cell editing, fixed and resizable columns | extends `Table`               |
| `TreeTable`             | table with rows that expand                          | `Table` + `Tree`              |
| `SortableList`          | reorder by dragging                                  | by hand (pointer events)      |
| `Sortable`              | reorder any children, between containers and nested  | by hand (pointer events)      |
| `Kanban`                | columns with draggable cards                         | `SortableList`                |
| `FlowSteps`             | a script as an ordered list of steps and blocks      | the drag of `Sortable`        |
| `Scheduler`             | schedule by day and week with events                 | by hand                       |
| `Gantt`                 | timeline of tasks                                    | by hand                       |
| `Gallery`               | grid of images with a viewer                         | `Grid` + `Dialog`             |
| `FileExplorer`          | folder tree + list of local files                    | `Tree` + `Table`              |
| `Terminal`              | a shell inside the window                            | `JsComponent` (e.g. xterm.js) |
| `PdfView`               | view a PDF                                           | `JsComponent` (e.g. pdf.js)   |
| `NodeEditor`, `Diagram` | nodes joined by wires; diagrams                      | SVG / by hand                 |
| `Inbox`                 | notification center inside the app                   | `List` + `Popover`            |

Chat and AI

| Component       | What it does                                                            | Base                               |
| --------------- | ----------------------------------------------------------------------- | ---------------------------------- |
| `Chat`          | list of messages with scrolling that follows the end                    | `List`                             |
| `StreamingText` | text that arrives bit by bit (a model's reply) without redoing the rest | new `append` patch in the protocol |
| `ChatInput`     | box with attachments, `Enter` sends, `shift+Enter` breaks the line      | `TextArea`                         |
| `MarkdownLive`  | markdown rendered while it arrives                                      | `Markdown` + `StreamingText`       |

Feedback and help

| Component        | What it does                                                                          | Base              |
| ---------------- | ------------------------------------------------------------------------------------- | ----------------- |
| `Banner`         | fixed strip at the top (offline mode, update available)                               | by hand           |
| `LoadingOverlay` | covers an area while it loads                                                         | CSS               |
| `UndoToast`      | toast with "undo" that goes back to the previous state (easy: the state is immutable) | `toast` + history |
| `Tour`           | step by step pointing at parts of the screen the first time                           | Zag (`tour`)      |
| `FieldError`     | error message attached to the field                                                   | by hand           |

Desktop and system

| Feature          | What it does                                          | Base                                 |
| ---------------- | ----------------------------------------------------- | ------------------------------------ |
| `Splash`         | opening screen while the app loads                    | frameless window                     |
| `SingleInstance` | opening the app again focuses the already open window | file lock / local socket             |
| `DeepLink`       | open the app through a link (`pinga://server/42`)     | system registration                  |
| `WindowState`    | remembers the window's size and position              | config file                          |
| `RecentFiles`    | "recently opened" in the menu                         | native menu                          |
| `Print`          | print the screen or a report                          | `window.print()`                     |
| `AutoUpdate`     | warns and installs new versions                       | **ASSUMPTION**: depends on packaging |
| `GlobalShortcut` | shortcut that works with the window hidden            | depends on the system                |
| `i18n`           | translated texts, dates and numbers in the locale     | `gettext` + `Intl`                   |

Generators (build screens from a type)

| Feature                    | What it does                                                                             | Base                        |
| -------------------------- | ---------------------------------------------------------------------------------------- | --------------------------- |
| `SettingsPage(MySettings)` | settings screen from a `State` or dataclass: each field's type becomes the right control | field introspection         |
| `Crud(Host)`               | table + form + delete dialog from a type                                                 | `Table` + `Form` + `Dialog` |
| `AutoForm(Host)`           | form with validation from the annotations                                                | `Form`                      |
| `ThemePicker`, `About`     | pick a theme; "about" window                                                             | ready-made                  |
