"""Mover coisas: `FileUpload` (área de soltar arquivos) e `TransferList` (duas listas com mover entre elas)."""

from __future__ import annotations

import mimetypes
from collections.abc import Iterable
from typing import Any

from ..effects import deliver, open_file, toast
from ..icons import icon_svg
from ..tree import Node, bind
from ._validate import _choice_cleaner, _options, _values
from .chat import _clean_files, _clean_index, _clean_name, _file_info, _size_text
from .extras import _accepted
from .form import Handler

_MAX_FILES = 10  # por vez (o mesmo limite do ChatInput)


def _kind_of(file: dict[str, Any]) -> str:
    return file.get("type") or mimetypes.guess_type(file["name"])[0] or ""


def _fits(file: dict[str, Any], accept: tuple[str, ...]) -> bool:
    """`accept` como no `<input>`: `.png`, `image/*` ou `image/png`."""
    name, kind = file["name"].lower(), _kind_of(file).lower()
    return not accept or any(
        name.endswith(a) if a.startswith(".") else kind.startswith(a[:-1]) if a.endswith("/*") else kind == a
        for a in accept
    )


def _extensions(accept: tuple[str, ...]) -> set[str]:
    """As extensões que o diálogo nativo precisa (ele só filtra por `*.ext`) a partir de `accept`."""
    found: set[str] = set()
    for a in accept:
        if a.startswith("."):
            found.add(a)
        else:
            prefix = a[:-1] if a.endswith("/*") else a
            found.update(ext for ext, kind in mimetypes.types_map.items() if kind.startswith(prefix))
    return found


def _refusal(file: dict[str, Any], accept: tuple[str, ...], max_size: int | None) -> str | None:
    """Por que um arquivo não serve (tipo fora de `accept`, maior que `max_size`), ou None."""
    if not _fits(file, accept):
        return f"tipo não aceito ({', '.join(accept)})"
    if max_size is not None and file["size"] > max_size:
        return f"maior que {_size_text(max_size)}"
    return None


def _rows(files: Iterable[Any]) -> list[dict[str, Any]]:
    """A lista mostrada: cada item é um nome, `(nome, bytes)` ou um dict de `on_files` (`name`, `size`)."""
    rows = []
    for item in files:
        if isinstance(item, dict):
            name, size = item.get("name"), item.get("size")
        else:
            name, size = (item, None) if isinstance(item, str) else item
        rows.append({"name": _clean_name(name), "size": _size_text(size) if size is not None else None})
    return rows  # sem teto aqui: a lista vem do estado, e levantar no desenho travaria a tela


class FileUpload(Node):
    """Área de soltar arquivos (tracejada, com ícone, texto e botão "Escolher") e a lista dos escolhidos.

    `FileUpload(S.files, on_files=S.add, on_remove=S.drop, multiple=True, accept=(".png", "image/*"), max_size=2**21)`.
    `files=` é a lista que o estado guarda (nomes, `(nome, bytes)` ou os dicts que `on_files` recebeu); guardar e
    tirar é com os handlers. `on_files(state, arquivos)` recebe uma tupla de dicts `{"name", "size", "type"}` (mais
    `"path"` quando veio do diálogo ou do arrasto no modo nativo, o mesmo caminho do `ChatInput`); só chega o que
    passou nas regras: nome sem `/`, `\\` ou `..`, tipo em `accept` (como no `<input>`: extensão, `image/*`),
    até `max_size` bytes. O resto vira um aviso. `on_remove(state, índice)` liga o × de cada linha.
    """

    kind = "file-upload"

    def __init__(
        self,
        files: Iterable[Any] = (),
        *,
        on_files: Handler | None = None,
        on_remove: Handler | None = None,
        multiple: bool = False,
        accept: Iterable[str] = (),
        max_size: int | None = None,
        title: str = "Solte os arquivos aqui",
        description: str | None = None,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        types = tuple(a.lower() for a in accept)
        if max_size is not None and (isinstance(max_size, bool) or max_size <= 0):
            raise ValueError("FileUpload: max_size é um número de bytes maior que zero")
        rows = _rows(files)
        hint = description or ", ".join([*types, *([f"até {_size_text(max_size)}"] if max_size else [])])
        super().__init__(
            files=rows or None,
            title=title,
            description=hint or None,
            disabled=disabled,
            removable=bool(on_remove) or None,
            upload_icon=icon_svg("upload"),
            file_icon=icon_svg("file"),
            **props,
        )
        if on_files:
            self._wire(on_files, types, max_size, multiple, bool(disabled))
        self.on("remove", on_remove, clean=lambda data: _clean_index(data, len(rows)))

    def _wire(self, on_files: Handler, types: tuple[str, ...], max_size: int | None, multiple: bool, off: bool) -> None:
        def receive(state: Any, files: tuple[dict[str, Any], ...]) -> None:
            if off:
                return
            if len(files) > 1 and not multiple:
                toast("Escolha um arquivo só")
                return
            refused = [(f["name"], why) for f in files if (why := _refusal(f, types, max_size))]
            if refused:
                toast("Arquivo recusado", description="; ".join(f"{name}: {why}" for name, why in refused))
            if good := tuple(f for f in files if not _refusal(f, types, max_size)):
                deliver(on_files, good)

        def picked(state: Any, paths: Any) -> None:  # o seletor e o arrasto nativo entregam caminhos
            receive(state, tuple(_file_info(p) for p in _accepted(paths, ())[:_MAX_FILES]))

        extensions = sorted(_extensions(types))
        filters = (f"Arquivos ({';'.join(f'*{e}' for e in extensions)})",) if extensions else ()
        self.on("files", receive, clean=_clean_files)  # colar/soltar na página: só o que ela sabe, nunca o caminho
        self.on("pick", lambda state: None if off else open_file(picked, types=filters, multiple=multiple))
        self.on("drop", lambda state, paths: picked(state, paths))


class TransferList(Node):
    """Duas listas, as disponíveis e as escolhidas, com marcar, buscar em cada lado e mover entre elas.

    `TransferList([("a", "Alfa"), ("b", "Beta")], S.chosen, on_change=S.set_chosen, titles=("Todos", "No grupo"))`.
    `value` são os valores escolhidos, na ordem em que entraram (um campo ou uma tupla); `on_change(state, tupla)`
    recebe a lista nova e só aceita valores de `options`. Cada lado mostra "n de m" (marcados de total).
    Mover todos leva o que a busca do lado deixa à vista. Teclado: setas andam, espaço marca, Enter move os
    marcados (ou o item em foco) para o outro lado.
    """

    kind = "transfer-list"

    def __init__(
        self,
        options: Iterable[Iterable[Any]] = (),
        value: Any = (),
        *,
        on_change: Handler | None = None,
        titles: tuple[str, str] = ("Disponíveis", "Escolhidos"),
        searchable: bool = True,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if len(titles) != 2:
            raise ValueError("TransferList: titles são dois textos (disponíveis, escolhidos)")
        opts = _options(options)
        values = _values(opts)
        current, setter = bind(value, kind="TransferList")
        chosen = [v for v in dict.fromkeys(current) if v in values] if isinstance(current, (list, tuple)) else []
        super().__init__(
            options=opts,
            value=chosen,
            titles=list(map(str, titles)),
            searchable=searchable or None,
            disabled=disabled,
            icons={
                name: icon_svg(name)
                for name in ("chevron-right", "chevrons-right", "chevron-left", "chevrons-left", "search")
            },
            **props,
        )
        self.on("change", on_change or setter, clean=_choice_cleaner(values, multi=True))  # vale também com on_change
