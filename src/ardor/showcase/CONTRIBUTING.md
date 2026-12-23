# How the showcase is organized

The showcase is also the reference for structuring an ardor app. One component, one page, one file.

```text
showcase/
  __main__.py        entry point only
  app.py             build_app(): state, shell, pages, windows and shortcuts
  state.py           root State: the frame, plus one sub-state per group
  commands.py        COMMANDS: one table for the menubar, brand menu, palette, shortcuts dialog and App(keys=...)
  registry.py        GROUPS, COVERED, @docs: the list of what exists and what is left to write
  components/        the showcase's own reusable pieces: demo, page, props table, intro, prose, theme handlers
  shell/             the app frame: AppShell with menubar, sidebar, header and status bar; the floating panels
  data/              sample data with no UI, shared by pages: media, repeatable random numbers
  pages/
    home.py, settings.py      the fixed pages
    <group>/                  one package per registry group
      __init__.py             imports the page modules: registering happens on import
      state.py                the group's sub-state(s)
      samples.py              sample data of the group, when it has some
      <component>.py          one page: its demo views and the @docs page function
```

## Add a page

1. Find the group in `registry.py` (`GROUPS`). A new group: add it there, create `pages/<group>/`, list its modules
   in `pages/__init__.py` and in its own `__init__.py`, and add its sub-state to `Showcase` in `state.py`.
2. Create `pages/<group>/<component>.py` (snake case: `ButtonGroup` is `button_group.py`) with the demos as small
   views. The preview draws them; the Code tab shows their body:

   ```python
   def sizes(s):
       with Row():
           yield Button("Small", size="sm")
           yield Button("Large", size="lg")


   @docs("actions", "Button")
   def button(s):
       yield page("Button", "Triggers an action.", demo(sizes, "Sizes"), props={"size": "Height."})
   ```

3. Add the module to the group's `__init__.py`.

## Where things go

- Used by one page: in that page's file.
- Used by two or more pages of a group: in the group (`samples.py` for data, `state.py` for state).
- Used by pages of different groups, or by the frame: `components/` (UI pieces and style constants) or `data/`
  (sample data). Never import one page from another.
- A demo's state lives in the group's sub-state (`s.inputs.name`, `Input(s.inputs.name)`), never in a loose variable.
  Handlers are named on that `State` class.

## Rules

- Library components only: no `Html`, no JS.
- The first demo is the main example; the rest are variations (sizes, tones, states, disabled). 3 to 6 demos per
  page. `demo(fn, width=22)` sets the width of the field stage.
- `props` maps a parameter to its description; type and default come from the signature.
- Sub-parts (`CardAction`, `MenuItem`...) go on their parent's page: `page(..., also=("CardAction",))`, and
  the registry's `COVERED`. `tests/showcase/test_showcase.py` fails if a public name is left out.
- Text and names in English, plain and short. Descriptions accept `code` in Markdown.
- Functions up to 50 lines, files well under 400.
- A link to another page uses `to=` (`NavItem`, `Link`, `MenuItem`, `Breadcrumb(to=True)`); the current page is
  `current_page()`, with no state field.
- Light/dark mode lives only in `Showcase.look.mode`: a demo that changes the theme uses `set_app_mode`
  (`components/theme.py`) as the handler, never `set_theme` directly.

## Screenshots

Headless, never opens a window:

```bash
SHOWCASE_PAGE=button SHOWCASE_THEME=dark SHOWCASE_TAB=code \
  uv run ardor-demo --screenshot /tmp/button.png --size 1280x900
```

`SHOWCASE_PAGE` is the slug (`button-group`, `text-area`), `SHOWCASE_TAB` is `preview` or `code`,
`SHOWCASE_COLLAPSED=1` starts with the sidebar collapsed and `SHOWCASE_OPEN=themes|shortcuts|palette` opens the
floating panel. Use a taller size (`1280x2800`) to see the whole page.
