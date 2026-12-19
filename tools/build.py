"""Monta o renderizador em src/ardor/static/ a partir de frontend/. Sem Node: só junta os arquivos.

    uv run python tools/build.py           # gera
    uv run python tools/build.py --check   # falha se static/ estiver desatualizado (para as checagens)

Ordem do JS: núcleo (00-*), efeitos (10-*), componentes (kinds/*, em ordem alfabética), transporte (90-*).
Os ícones saem de node_modules/lucide-static (`npm install`); mermaid e leaflet saem de node_modules para
packages/ardor-mermaid e packages/ardor-leaflet (extras opcionais). Sem node_modules, o que já existe é mantido.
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
NODE = ROOT / "node_modules"
PACKAGES = ROOT / "packages"
_LEAFLET_IMAGES = ("layers.png", "layers-2x.png", "marker-icon.png", "marker-icon-2x.png", "marker-shadow.png")
# arquivo em packages/ -> origem em node_modules (extras opcionais: ardor[mermaid] e ardor[map])
_VENDOR = {
    "ardor-mermaid/src/ardor_mermaid/mermaid.min.js": "mermaid/dist/mermaid.min.js",
    "ardor-mermaid/LICENSE": "mermaid/LICENSE",
    "ardor-leaflet/src/ardor_leaflet/leaflet.js": "leaflet/dist/leaflet.js",
    "ardor-leaflet/src/ardor_leaflet/leaflet.css": "leaflet/dist/leaflet.css",
    "ardor-leaflet/LICENSE": "leaflet/LICENSE",
    **{f"ardor-leaflet/src/ardor_leaflet/images/{n}": f"leaflet/dist/images/{n}" for n in _LEAFLET_IMAGES},
}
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


def _vendor() -> dict[Path, bytes]:
    """Libs JS de terceiros, copiadas para os pacotes extras. O css do leaflet vai na camada `base`: o do tema ganha."""
    files = {}
    for target, origin in _VENDOR.items():
        source = NODE / origin
        if source.is_file():
            data = source.read_bytes()
            files[PACKAGES / target] = b"@layer base{" + data + b"}" if target.endswith("leaflet.css") else data
    return files


def outputs() -> dict[Path, bytes]:
    files = {
        "renderer.js": _js(),
        "ardor.css": _css(),
        "index.html": (FRONT / "index.html").read_text(encoding="utf-8"),
    }
    icons = _icons()
    if icons is not None:
        files["icons.json"] = icons
        files["LUCIDE-LICENSE.txt"] = (LUCIDE / "LICENSE").read_text(encoding="utf-8")
    return {STATIC / name: text.encode() for name, text in files.items()} | _vendor()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="só confere se static/ está atualizado")
    args = parser.parse_args()
    collisions = _css_collisions()
    if collisions:
        print("classe CSS definida em mais de um arquivo:", *collisions, sep="\n  ")
        return 1
    stale = []
    for target, content in outputs().items():
        current = target.read_bytes() if target.exists() else None
        if current == content:
            continue
        if args.check:
            stale.append(str(target.relative_to(ROOT)))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            print(f"gerado: {target.relative_to(ROOT)} ({len(content) // 1024} KB)")
    if stale:
        print(f"desatualizado: {', '.join(stale)}. Rode: uv run python tools/build.py")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
