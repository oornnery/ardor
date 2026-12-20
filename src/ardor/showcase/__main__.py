"""`uv run python examples/showcase` (ou `--web`, `--screenshot arquivo.png --size 1280x900`)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # a pasta examples/, para achar o pacote

from showcase.app import build_app

if __name__ == "__main__":
    build_app().run()
