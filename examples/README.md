# Examples

Run a single file with `uv run python examples/<name>.py` and a package with `uv run python -m examples.<name>`.
Every example takes `--web` (browser), `--dev` (reload on save) and `--screenshot FILE.png --size WxH` (headless).

| Example                                   | Shows                                                                        | Run                                         |
| ----------------------------------------- | ---------------------------------------------------------------------------- | ------------------------------------------- |
| [counter.py](counter.py)                  | The smallest app: buttons, text, the theme moon and a toast                  | `uv run python examples/counter.py`         |
| [todo.py](todo.py)                        | A field bound to an input, per-item handlers, a filter and a confirmation    | `uv run python examples/todo.py`            |
| [background.py](background.py)            | Heavy work without freezing the UI: `background`, `async` and `every`        | `uv run python examples/background.py`      |
| [custom_html.py](custom_html.py)          | Your own HTML, CSS and JS: t-strings and a `JsComponent`                     | `uv run python examples/custom_html.py`     |
| [charts.py](charts.py)                    | Area, bar, line, pie, donut and radial charts                                | `uv run python examples/charts.py`          |
| [datatable.py](datatable.py)              | `DataTable` with 5,000 rows: filter, sorting, selection and paging           | `uv run python examples/datatable.py`       |
| [embeds.py](embeds.py)                    | A Mermaid diagram and a Leaflet map                                          | `uv run python examples/embeds.py`          |
| [windows.py](windows.py)                  | Two frameless windows sharing one state                                      | `uv run python examples/windows.py`         |
| [gallery_inputs.py](gallery_inputs.py)    | Every input control, a virtual table, a list, a tree and a log               | `uv run python examples/gallery_inputs.py`  |
| [gallery_layout.py](gallery_layout.py)    | Layout, content, overlay and chart components                                | `uv run python examples/gallery_layout.py`  |
| [panel.py](panel.py)                      | A dense panel in compact mode: settings rows, hints and shortcuts            | `uv run python examples/panel.py`           |
| [dashboard.py](dashboard.py)              | A server monitor: sidebar, cards, sparkline, table, dialog and a timer       | `uv run python examples/dashboard.py`       |
| [logs.py](logs.py)                        | A log reader that follows the file as it grows                               | `uv run python examples/logs.py [app.log]`  |
| [admin/](admin/__init__.py)               | Aurora, a store admin: five pages, table, charts, forms and overlays         | `uv run python -m examples.admin`           |
| [projects/](projects/__init__.py)         | Pillar, a project manager: board, team, review and attachments               | `uv run python -m examples.projects`        |
| [pocket/](pocket/__init__.py)             | Pocket, an expense tracker for a phone: bottom bar, drawer form, undo        | `uv run python -m examples.pocket`          |
| [android/](android/pyproject.toml)        | Pocket as an Android app: the Briefcase project that makes the APK           | see [Android](../docs/packaging.md#android) |

The showcase (`uv run demo`) lives in `src/ardor/showcase`.

## A single file

Small examples are one file that reads top to bottom: the docstring with the run command, constants and data,
the `State`, small view functions, the main `view` and `App(...).run()` under `if __name__ == "__main__":`.
Keep a function under 50 lines; when it grows, split it into named pieces.

## How the two apps are organized

`admin/` and `projects/` are what a real app looks like: a package with one job per file.

```text
examples/admin/
  __init__.py      the package docstring
  __main__.py      `python -m examples.admin`: builds the app and runs it
  app.py           build_app(): state, PAGES, layout, theme, keys; reads the ADMIN_* variables
  state.py         the State class: fields and handlers
  data.py          sample data and pure helpers; no UI, no State
  screens.py       the pages (title, icon, description) and how the sidebar groups them
  layout.py        shell(): the frame around every page, plus the overlays
  components/      pieces used by more than one place, one file each
  pages/           one file per page: overview.py, orders.py, customers.py, report.py, settings.py
```

`projects/` has the same layout with `board.py`, `team.py`, `review.py` and `files.py` as pages.

Why this split:

- **data**: no UI, so tests and other code can use it without a window.
- **state**: one place that says what the app remembers and what can change it. A page never changes state
  by itself: it points a button at a handler (`on_click=Admin.show_order`).
- **components**: a piece used by two places lives once (`person_item` in the admin: activity feed, customer list
  and sidebar footer). A helper used by one page stays in that page's file.
- **pages**: a page is a function `(state) -> components`. `app.py` lists them in `PAGES`, and the router and the
  sidebar need nothing else.
- **layout**: the frame (sidebar, header, status bar) and the overlays (sheet, dialog, palette) that sit above
  every page.
- **app.py** is the only file that reads the environment and the command line, so the rest stays testable:
  `build_app()` returns an `App` that tests mount with `Tester(build_app())`.

Imports go one way: `data` <- `state` <- `components` and `pages` <- `layout` <- `app`.
