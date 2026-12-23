"""`uv run python -m examples.pocket [--web] [--dev] [--screenshot FILE.png --size 390x844]`."""

from .app import build_app

if __name__ == "__main__":
    build_app().run()
