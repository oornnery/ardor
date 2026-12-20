"""`uvx --from "pyardor[qt]" ardor-demo` ou `uv run python -m ardor.showcase` (`--web`, `--screenshot a.png`)."""

import sys

from .app import build_app

USAGE = """ardor-demo: a vitrine de componentes do ardor.

  ardor-demo                               abre a janela
  ardor-demo --web [--port N]              abre no navegador
  ardor-demo --screenshot a.png [--size LxA]   fotografa sem abrir janela

SHOWCASE_PAGE=<página> e SHOWCASE_THEME=light|dark escolhem onde começa."""


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(USAGE)  # sem isto, `--help` abriria a janela
        return
    build_app().run()


if __name__ == "__main__":
    main()
