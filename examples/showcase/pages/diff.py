"""Diff: diferença entre dois textos."""

from __future__ import annotations

from ardor import Column, Diff, Field, State, TextArea, ToggleGroup

from ..kit import demo, page
from ..registry import docs

BEFORE = """import json


def load(path):
    with open(path) as f:
        data = json.load(f)
    print("lido", path)
    return data


def total(items):
    result = 0
    for item in items:
        result += item["price"]
    return result


def main():
    items = load("pedidos.json")
    print(total(items))


if __name__ == "__main__":
    main()
"""
AFTER = """import json
from pathlib import Path


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text())


def total(items):
    result = 0
    for item in items:
        result += item["price"] * item.get("qty", 1)
    return result


def main():
    items = load(Path("pedidos.json"))
    print(total(items))


if __name__ == "__main__":
    main()
"""


class DiffState(State):
    mode: str = "unified"
    wrap: bool = False
    text: Field = Field("Primeira linha\nSegunda linha\nTerceira linha\n")


def diff_unified(s):
    yield Diff(BEFORE, AFTER, language="python", filename="pedidos.py")


def diff_mode(s):
    yield ToggleGroup(DiffState.mode, [("unified", "Unificado"), ("split", "Lado a lado")], required=True)
    yield Diff(BEFORE, AFTER, language="python", filename="pedidos.py", mode=s.diff.mode, context=1)


def diff_edit(s):
    with Column(gap=3):
        yield TextArea(s.diff.text, label="Texto novo", rows=4)
        yield Diff("Primeira linha\nSegunda linha\nTerceira linha\n", s.diff.text.value, filename="notas.txt")


@docs("content", "Diff")
def diff_page(s):
    yield page(
        "Diff",
        "Diferença entre dois textos ou códigos, com números das duas versões e os trechos alterados em destaque.",
        demo(diff_unified, "Unificado", "Blocos iguais viram `N linhas iguais` e abrem ao clicar.", width=48),
        demo(diff_mode, "Lado a lado", "`mode='split'` e `context=1`: menos linhas iguais em volta.", width=48),
        demo(diff_edit, "Ao vivo", "Edite o texto novo: o diff é recalculado a cada tecla.", width=48),
        props={
            "before": "O texto antes.",
            "after": "O texto depois; é o que o botão de copiar leva.",
            "language": "Linguagem do destaque (as do `Code`); sem valor, texto puro.",
            "filename": "Nome mostrado no cabeçalho.",
            "mode": "`unified` (padrão) ou `split`.",
            "context": "Linhas iguais mantidas em volta de cada mudança (3); o resto fica recolhido.",
            "wrap": "Quebra linhas longas em vez de rolar na horizontal.",
        },
    )
