"""`uvx --from "pyardor[qt]" ardor-demo` or `uv run python -m ardor.showcase` (`--web`, `--screenshot a.png`)."""

import sys

from .app import build_app

USAGE = """ardor-demo: the ardor component showcase.

  ardor-demo                               opens the window
  ardor-demo --web [--port N]              opens in the browser
  ardor-demo --screenshot a.png [--size LxA]   screenshot, no window

SHOWCASE_PAGE=<page> and SHOWCASE_THEME=light|dark pick where it starts."""


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(USAGE)  # without this, `--help` would open the window
        return
    build_app().run()


if __name__ == "__main__":
    main()
