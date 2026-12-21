"""`uv run python -m examples.projects [--web] [--dev] [--screenshot FILE.png --size 1280x800]`."""

from .app import build_app

if __name__ == "__main__":
    build_app().run()
