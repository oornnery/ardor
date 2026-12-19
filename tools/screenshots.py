"""Regenera os PNGs de docs/img com `--screenshot` (janela nativa sem tela, só Linux/Qt).

uv run python tools/screenshots.py                 # tudo, em docs/img
uv run python tools/screenshots.py logs todo       # só alguns
uv run python tools/screenshots.py --out /tmp/img  # em outra pasta
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SIZE = "1100x720"
SIZES = {"todo": "720x300", "admin": "1280x800"}  # o resto usa DEFAULT_SIZE
NAMES = ["admin", "dashboard", "painel", "logs", "datatable", "charts", "gallery_layout", "gallery_inputs", "todo"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", choices=NAMES, default=[], metavar="exemplo")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "img")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    failed = []
    for name in args.names or NAMES:
        target = args.out / f"{name}.png"
        cmd = [sys.executable, str(ROOT / "examples" / f"{name}.py"), "--screenshot", str(target)]
        cmd += ["--size", SIZES.get(name, DEFAULT_SIZE)]
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=90, check=False)  # noqa: S603
        ok = done.returncode == 0 and target.exists()
        print(f"{'ok  ' if ok else 'FAIL'} {target}")
        if not ok:
            failed.append(name)
            print(done.stderr[-1000:], file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
