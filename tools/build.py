"""Monta o renderizador em src/ardor/static/ a partir de frontend/. Sem Node: só junta os arquivos.

    uv run python tools/build.py           # gera
    uv run python tools/build.py --check   # falha se static/ estiver desatualizado (para as checagens)

Ordem do JS: núcleo (00-*), efeitos (10-*), componentes (kinds/*, em ordem alfabética), transporte (90-*).
Os ícones saem de node_modules/lucide-static (`npm install`); sem ele, o icons.json atual é mantido.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "frontend"
STATIC = ROOT / "src" / "ardor" / "static"
LUCIDE = ROOT / "node_modules" / "lucide-static"
_SVG_BODY = re.compile(r"<svg[^>]*>(.*)</svg>", re.DOTALL)


def _js() -> str:
    src = FRONT / "src"
    parts = [
        *sorted(src.glob("0*.js")),
        *sorted(src.glob("1*.js")),
        *sorted((src / "kinds").glob("*.js")),
        *sorted(src.glob("9*.js")),
    ]
    banner = "// Gerado por tools/build.py a partir de frontend/src. Não edite aqui.\n"
    return banner + "\n".join(f"// ---- {p.relative_to(FRONT)}\n{p.read_text(encoding='utf-8')}" for p in parts)


def _css_collisions() -> list[str]:
    """Classe base (`.ui-x {`) definida em dois arquivos: um componente herdaria o estilo do outro."""
    owners: dict[str, set[str]] = {}
    for path in sorted((FRONT / "css").glob("*.css")):
        for name in re.findall(r"^\s*\.(ui-[\w-]+)\s*\{", path.read_text(encoding="utf-8"), re.MULTILINE):
            owners.setdefault(name, set()).add(path.name)
    return [f".{name} em {', '.join(sorted(files))}" for name, files in owners.items() if len(files) > 1]


def _css() -> str:
    banner = "/* Gerado por tools/build.py a partir de frontend/css. Não edite aqui. */\n"
    return banner + "\n".join(p.read_text(encoding="utf-8") for p in sorted((FRONT / "css").glob("*.css")))


def _icons() -> str | None:
    if not (LUCIDE / "icons").is_dir():
        return None
    icons = {}
    for svg in sorted((LUCIDE / "icons").glob("*.svg")):
        match = _SVG_BODY.search(svg.read_text(encoding="utf-8"))
        if match:
            icons[svg.stem] = " ".join(match[1].split())
    return json.dumps(icons, separators=(",", ":"), sort_keys=True)


def outputs() -> dict[str, str]:
    files = {
        "renderer.js": _js(),
        "ardor.css": _css(),
        "index.html": (FRONT / "index.html").read_text(encoding="utf-8"),
    }
    icons = _icons()
    if icons is not None:
        files["icons.json"] = icons
        files["LUCIDE-LICENSE.txt"] = (LUCIDE / "LICENSE").read_text(encoding="utf-8")
    return files


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="só confere se static/ está atualizado")
    args = parser.parse_args()
    collisions = _css_collisions()
    if collisions:
        print("classe CSS definida em mais de um arquivo:", *collisions, sep="\n  ")
        return 1
    stale = []
    for name, content in outputs().items():
        target = STATIC / name
        current = target.read_text(encoding="utf-8") if target.exists() else None
        if current == content:
            continue
        if args.check:
            stale.append(name)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            print(f"gerado: {target.relative_to(ROOT)} ({len(content.encode()) // 1024} KB)")
    if stale:
        print(f"desatualizado em src/ardor/static: {', '.join(stale)}. Rode: uv run python tools/build.py")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
