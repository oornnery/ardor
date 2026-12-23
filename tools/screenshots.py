"""Regenerates the PNGs in assets/images with `--screenshot` (headless native window, Linux/Qt only).

uv run python tools/screenshots.py                 # everything, into assets/images
uv run python tools/screenshots.py logs todo       # only some
uv run python tools/screenshots.py --out /tmp/img  # into another folder
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SIZE = "1100x720"
PACKAGES = {"admin", "projects"}  # run with `-m examples.<name>`; the rest are single files
SIZES = {"todo": "720x300", "admin": "1280x800"}  # the rest use DEFAULT_SIZE
NAMES = ["admin", "dashboard", "panel", "logs", "datatable", "charts", "gallery_layout", "gallery_inputs", "todo"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", choices=NAMES, default=[], metavar="example")
    parser.add_argument("--out", type=Path, default=ROOT / "assets" / "images")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    failed = []
    for name in args.names or NAMES:
        target = args.out / f"{name}.png"
        run = ["-m", f"examples.{name}"] if name in PACKAGES else [str(ROOT / "examples" / f"{name}.py")]
        cmd = [sys.executable, *run, "--screenshot", str(target)]
        cmd += ["--size", SIZES.get(name, DEFAULT_SIZE)]
        done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=90, check=False)  # noqa: S603
        ok = done.returncode == 0 and target.exists()
        print(f"{'ok  ' if ok else 'FAIL'} {target}")
        if not ok:
            failed.append(name)
            print(done.stderr[-1000:], file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
