# How to write showcase pages

One page per component, in one module per group at `pages/<group>.py`. The groups and the names each one covers
are in `registry.py` (`GROUPS`): it is the list of what is left to write.

1. If the group is new, create `pages/<group>.py`, import it in `pages/__init__.py` and add its sub-state to
   `state.py` (`inputs: InputsState = InputsState()`). The demo state lives in a `State` in the module itself.
2. Write each example as a small view. The preview draws it; the Code tab shows its body:

   ```python
   def sizes(s):
       with Row():
           yield Button("Small", size="sm")
           yield Button("Large", size="lg")


   @docs("actions", "Button")
   def button(s):
       yield page("Button", "Triggers an action.", demo(sizes, "Sizes"), props={"size": "Height."})
   ```

3. Rules: library components only (no `Html`, no JS); a demo's state goes in the group's sub-state
   (`s.inputs.name`, `Input(s.inputs.name)`), never in a loose variable; handlers are named on that `State`; the
   first demo is the main example and the others are variations (sizes, tones, states, disabled); 3 to 6 demos
   per page. `demo(fn, width=22)` sets the width of the field stage. `props` maps a parameter to its description;
   type and default come from the signature. Text and names in English; descriptions accept `code` in Markdown.
4. Sub-parts (`CardAction`, `MenuItem`...) go on their parent's page: `page(..., also=("CardAction",))` and the
   registry's `COVERED` list. `tests/test_showcase.py` fails if a public name is left out of the groups.

Taking a screenshot (never opens a window):

```bash
SHOWCASE_PAGE=button SHOWCASE_THEME=dark SHOWCASE_TAB=code \
  uv run ardor-demo --screenshot /tmp/button.png --size 1280x900
```

`SHOWCASE_COLLAPSED=1` starts with the sidebar collapsed and `SHOWCASE_OPEN=themes|shortcuts|palette` opens the
floating panel. `SHOWCASE_PAGE` is the slug (`button-group`, `text-area`...), `SHOWCASE_TAB` is `preview` or
`code`. Use a taller size (`1280x2800`) to see the whole page.

Navigation and theme: a link to another page uses `to=` (`NavItem`, `Link`, `MenuItem`, `Breadcrumb(to=True)`);
the current page is `current_page()`, with no state field. Light/dark mode lives only in `Showcase.look.mode`: a
demo that changes the theme uses `set_app_mode` (in `kit.py`) as the handler, never `set_theme` directly.
