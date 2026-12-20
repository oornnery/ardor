"""Mover: FileUpload (soltar e escolher arquivos) e TransferList (duas listas com mover entre elas)."""

from __future__ import annotations

from ardor import Column, FileUpload, State, Text, TransferList, toast

from ..kit import demo, page
from ..registry import docs

MAX_LISTED = 5
IMAGE_LIMIT = 2 * 1024 * 1024
PEOPLE = [
    ("ana", "Ana Souza"),
    ("bruno", "Bruno Lima"),
    ("carla", "Carla Dias"),
    ("diego", "Diego Rocha"),
    ("elisa", "Elisa Prado"),
    ("fabio", "Fábio Nunes"),
    ("gina", "Gina Alves"),
]
PLANS = [("free", "Grátis"), ("pro", "Pro"), ("team", "Equipe"), ("corp", "Empresa")]


class TransferState(State):
    files: tuple[tuple[str, int], ...] = ()
    photo: tuple[tuple[str, int], ...] = ()
    chosen: tuple[str, ...] = ("ana", "carla")
    plans: tuple[str, ...] = ("pro",)
    last_removed: str = ""

    def add(self, files: tuple[dict, ...]) -> None:
        added = tuple((f["name"], f["size"]) for f in files)
        self.files = (*self.files, *added)[-MAX_LISTED:]

    def remove(self, index: int) -> None:
        self.last_removed = self.files[index][0]
        self.files = self.files[:index] + self.files[index + 1 :]

    def set_photo(self, files: tuple[dict, ...]) -> None:
        self.photo = tuple((f["name"], f["size"]) for f in files)
        toast("Foto escolhida", description=files[0]["name"])

    def clear_photo(self, _index: int) -> None:
        self.photo = ()

    def set_plans(self, plans: tuple[str, ...]) -> None:
        self.plans = plans


# ---------------------------------------------------------------- FileUpload


def upload_basic(s):
    with Column(gap=2):
        yield FileUpload(
            s.transfer.files,
            on_files=TransferState.add,
            on_remove=TransferState.remove,
            multiple=True,
            description="Qualquer tipo; as cinco últimas ficam na lista.",
        )
        if s.transfer.last_removed:
            yield Text(f"Removido: {s.transfer.last_removed}", muted=True, size="sm")


def upload_limits(s):
    yield FileUpload(
        s.transfer.photo,
        on_files=TransferState.set_photo,
        on_remove=TransferState.clear_photo,
        accept=(".png", ".jpg", "image/webp"),
        max_size=IMAGE_LIMIT,
        title="Solte a foto aqui",
    )


def upload_disabled(s):
    yield FileUpload((("contrato.pdf", 120_000),), on_files=TransferState.add, disabled=True)


@docs("chrome", "FileUpload")
def file_upload(s):
    yield page(
        "FileUpload",
        "Área tracejada para soltar ou escolher arquivos, com a lista dos escolhidos. No modo nativo o arquivo solto "
        "chega com o caminho real; na web, só nome, tamanho e tipo.",
        demo(upload_basic, "Vários arquivos", "Arraste para a área ou use o botão. O × tira da lista.", width=28),
        demo(upload_limits, "Tipo e tamanho", "`accept` e `max_size` recusam o resto com um aviso.", width=28),
        demo(upload_disabled, "Desabilitado", width=28),
        props={
            "files": "A lista que o estado guarda: nomes, `(nome, bytes)` ou os dicts de `on_files`.",
            "on_files": "Recebe a tupla de `{name, size, type}` (e `path` no nativo) que passou nas regras.",
            "on_remove": "Recebe o índice do × clicado; sem ele a lista não tem ×.",
            "multiple": "Aceita vários arquivos de uma vez.",
            "accept": "Extensões ou tipos, como no `<input>`: `.png`, `image/*`, `image/png`.",
            "max_size": "Tamanho máximo de cada arquivo, em bytes.",
            "title": "Texto principal da área.",
            "description": "Texto de apoio; por padrão resume `accept` e `max_size`.",
            "disabled": "Desliga a área e a lista.",
        },
    )


# ---------------------------------------------------------------- TransferList


def transfer_basic(s):
    with Column(gap=2):
        yield TransferList(PEOPLE, TransferState.chosen)
        names = dict(PEOPLE)
        yield Text("No grupo: " + (", ".join(names[v] for v in s.transfer.chosen) or "ninguém"), muted=True, size="sm")


def transfer_titles(s):
    yield TransferList(
        PLANS,
        s.transfer.plans,
        on_change=TransferState.set_plans,
        titles=("Planos", "Contratados"),
        searchable=False,
    )


def transfer_disabled(s):
    yield TransferList(PEOPLE[:4], ("bruno",), disabled=True)


@docs("choice", "TransferList")
def transfer_list(s):
    yield page(
        "TransferList",
        "Duas listas, as disponíveis e as escolhidas, para passar itens de um lado a outro. Marque, busque e mova.",
        demo(
            transfer_basic,
            "Padrão",
            "Espaço marca, Enter move, setas andam. Mover todos leva o que a busca deixa à vista.",
            width=40,
        ),
        demo(transfer_titles, "Títulos e sem busca", "`on_change` recebe a tupla nova.", width=40),
        demo(transfer_disabled, "Desabilitado", width=40),
        props={
            "options": "Lista de `(valor, rótulo)`.",
            "value": "Os valores escolhidos, na ordem em que entraram: um campo do estado ou uma tupla.",
            "on_change": "Recebe a tupla nova (só valores de `options`); no lugar da gravação automática.",
            "titles": "Os dois títulos: `(disponíveis, escolhidos)`.",
            "searchable": "Mostra a busca em cada lado.",
            "disabled": "Desliga as listas e os botões.",
        },
    )
