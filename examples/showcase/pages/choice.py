"""Escolha: Combobox, Tags, Calendar, DatePicker, ColorPicker, InputOTP, Rating e SortableList."""

from __future__ import annotations

from datetime import date

from ardor import (
    Badge,
    Button,
    Calendar,
    ColorPicker,
    Column,
    Combobox,
    DatePicker,
    InputOTP,
    Rating,
    Row,
    SortableList,
    State,
    Tags,
    Text,
    toast,
)

from ..kit import demo, page
from ..registry import docs

FRAMEWORKS = [
    ("fastapi", "FastAPI", "zap"),
    ("django", "Django"),
    ("flask", "Flask"),
    ("litestar", "Litestar"),
    ("starlette", "Starlette"),
]
STACK = [("python", "Python"), ("rust", "Rust"), ("go", "Go"), ("typescript", "TypeScript"), ("sql", "SQL")]
STATUS = [("open", "Aberto", "dot:success"), ("review", "Em revisão", "dot:warning"), ("closed", "Fechado", "dot:info")]
CODECS = [("opus", "Opus"), ("g722", "G.722"), ("pcmu", "PCMU"), ("pcma", "PCMA"), ("ilbc", "iLBC")]
SWATCHES = ("#ef4444", "#f59e0b", "#22c55e", "#3b82f6", "#8b5cf6")
LANGS = [
    ("Compiladas", [("rust", "Rust"), ("go", "Go"), ("cpp", "C++", {"disabled": True})]),
    ("Interpretadas", [("python", "Python"), ("ruby", "Ruby")]),
]
OTP_CODE = "482913"


def brazilian(iso: str) -> str:
    """`2026-12-22` → `22/12/2026`."""
    return date.fromisoformat(iso).strftime("%d/%m/%Y") if iso else "nenhuma"


class ChoiceState(State):
    framework: str | None = "fastapi"
    stack: tuple[str, ...] = ("python", "sql")
    topics: tuple[str, ...] = ("python",)
    lang: str | None = None
    searching: bool = False
    more_langs: bool = False
    status: str | None = "review"
    tags: tuple[str, ...] = ("python", "ui")
    recipients: tuple[str, ...] = ()
    day: str = "2026-12-22"
    window_day: str = "2026-12-15"
    deadline: str = ""
    trip: str = "2027-01-10"
    holiday: tuple[str, str] = ("2026-12-21", "2026-12-26")
    stay: tuple[str, str] = ("", "")
    monday_day: str = "2026-12-22"
    color: str = "#6366f1"
    brand: str = "#22c55e"
    otp: str = ""
    otp_state: str = "idle"
    pin: str = ""
    stars: int = 3
    nps: int = 8
    codecs: tuple[str, ...] = ("opus", "pcmu")

    def toggle_searching(self) -> None:
        self.searching = not self.searching

    def toggle_langs(self) -> None:
        self.more_langs = not self.more_langs
        if not self.more_langs and self.lang == "ruby":
            self.lang = None

    def check_code(self, code: str) -> None:
        ok = code == OTP_CODE
        self.otp_state = "ok" if ok else "wrong"
        toast("Código confirmado" if ok else "Código incorreto", tone="success" if ok else "destructive")

    def clear_code(self) -> None:
        self.otp, self.otp_state = "", "idle"

    def type_otp(self, code: str) -> None:
        self.otp = code
        if self.otp_state != "idle":
            self.otp_state = "idle"

    def pick_swatch(self, color: str) -> None:
        self.brand = color


# ---------------------------------------------------------------- Combobox


def combobox_basic(s):
    yield Combobox(ChoiceState.framework, FRAMEWORKS, label="Framework", placeholder="Escolha um framework...")
    yield Text(f"Escolhido: {s.choice.framework or 'nenhum'}", muted=True, size="sm")


def combobox_multi(s):
    yield Combobox(ChoiceState.stack, STACK, multi=True, label="Linguagens", placeholder="Buscar linguagem...")
    yield Text(f"{len(s.choice.stack)} selecionadas", muted=True, size="sm")


def combobox_dots(s):
    yield Combobox(ChoiceState.status, STATUS, label="Situação", placeholder="Filtrar por situação")


def combobox_groups(s):
    langs = [*LANGS, ("Outras", [("lua", "Lua")])] if s.choice.more_langs else LANGS
    yield Combobox(ChoiceState.lang, langs, label="Linguagem", placeholder="Buscar...")
    yield Button(
        "Tirar a Lua" if s.choice.more_langs else "Adicionar a Lua",
        variant="outline",
        size="sm",
        on_click=ChoiceState.toggle_langs,
    )


def combobox_create(s):
    yield Combobox(
        ChoiceState.topics,
        STACK,
        multi=True,
        allow_create=True,
        label="Assuntos",
        placeholder="Digite e crie um novo...",
    )
    yield Text(f"Valor: {', '.join(s.choice.topics) or 'nada'}", muted=True, size="sm")


def combobox_loading(s):
    yield Combobox(
        ChoiceState.framework, [] if s.choice.searching else FRAMEWORKS, label="Framework", loading=s.choice.searching
    )
    yield Button(
        "Terminar a busca" if s.choice.searching else "Buscar de novo",
        variant="outline",
        size="sm",
        on_click=ChoiceState.toggle_searching,
    )


def combobox_disabled(s):
    yield Combobox("flask", FRAMEWORKS, label="Framework", disabled=True)


@docs("choice", "Combobox")
def combobox(s):
    yield page(
        "Combobox",
        "Lista suspensa com campo de busca: digite para filtrar as opções.",
        demo(combobox_basic, "Padrão", "Cada opção é `(valor, rótulo)`; um terceiro item põe ícone.", width=22),
        demo(combobox_multi, "Várias escolhas", "Com `multi=True` o valor é uma tupla.", width=22),
        demo(combobox_dots, "Com ponto de estado", '`"dot:success"` no terceiro item pinta um ponto.', width=22),
        demo(
            combobox_groups,
            "Grupos, opção desabilitada e lista que muda",
            "Mexer em `options` atualiza a lista.",
            width=22,
        ),
        demo(combobox_create, "Criar o que não existe", '`allow_create=True` oferece "Criar «texto»".', width=22),
        demo(combobox_loading, "Carregando", "`loading=True` põe um spinner na lista.", width=22),
        demo(combobox_disabled, "Desabilitado", width=22),
        props={
            "target": "O campo com a escolha (ou a tupla, com `multi`).",
            "options": "Lista de `(valor, rótulo)`, com ícone Lucide ou `dot:<tom>` opcional; "
            '`{"disabled": True}` no último item e `("Grupo", [opções])`, como no `Select`.',
            "multi": "Permite várias escolhas; o valor vira uma tupla.",
            "allow_create": 'Sem opção que bata, oferece "Criar «texto»" e entrega o texto novo (até 100 letras).',
            "loading": "Mostra um spinner na lista.",
            "placeholder": "Texto com nada escolhido.",
            "label": "Rótulo acima do campo.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "on_change": "Handler que recebe a escolha; no lugar da gravação automática.",
            "disabled": "Desliga o campo.",
        },
    )


# ---------------------------------------------------------------- Tags


def tags_basic(s):
    yield Tags(ChoiceState.tags, label="Etiquetas", placeholder="Digite e aperte Enter")
    yield Text(f"{len(s.choice.tags)} etiquetas: {', '.join(s.choice.tags) or 'nenhuma'}", muted=True, size="sm")


def tags_description(s):
    yield Tags(
        ChoiceState.recipients,
        label="Destinatários",
        placeholder="nome@email.com.br",
        description="Backspace com o campo vazio remove a última.",
    )


def tags_disabled(s):
    yield Tags(("lançamento", "urgente"), label="Marcadores", disabled=True)


@docs("choice", "Tags")
def tags(s):
    yield page(
        "Tags",
        "Etiquetas editáveis: Enter adiciona, o × (ou Backspace no campo vazio) remove.",
        demo(tags_basic, "Padrão", "O valor é uma tupla de textos, sem repetidos.", width=22),
        demo(tags_description, "Com descrição", width=22),
        demo(tags_disabled, "Desabilitado", width=22),
        props={
            "target": "Um campo com a tupla de etiquetas.",
            "label": "Rótulo acima do campo.",
            "placeholder": "Texto de apoio com o campo vazio.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "on_change": "Handler que recebe a tupla; no lugar da gravação automática.",
            "disabled": "Desliga o campo.",
        },
    )


# ---------------------------------------------------------------- Calendar


def calendar_basic(s):
    yield Calendar(ChoiceState.day)
    yield Text(f"Data: {brazilian(s.choice.day)}", muted=True, size="sm")


def calendar_range(s):
    yield Calendar(ChoiceState.window_day, min="2026-12-10", max="2026-12-28")
    yield Text("Só de 10 a 28 de dezembro.", muted=True, size="sm")


def calendar_period(s):
    yield Calendar(ChoiceState.holiday, mode="range")
    start, end = s.choice.holiday
    yield Text(f"De {brazilian(start)} a {brazilian(end)}", muted=True, size="sm")


def calendar_monday(s):
    yield Calendar(ChoiceState.monday_day, first_day=1)


def calendar_disabled(s):
    yield Calendar("2026-12-24", disabled=True)


@docs("choice", "Calendar")
def calendar(s):
    yield page(
        "Calendar",
        "Calendário do mês. O valor é uma data ISO (`AAAA-MM-DD`); setas andam pelos dias; "
        "mês e ano ficam no cabeçalho.",
        demo(calendar_basic, "Padrão", "PageUp e PageDown trocam o mês; a troca roda só no navegador."),
        demo(calendar_range, "Com limites", "`min` e `max` desligam os dias de fora."),
        demo(
            calendar_period,
            "Intervalo",
            "O primeiro clique marca o início, o segundo o fim.",
        ),
        demo(calendar_monday, "Semana a partir da segunda", "`first_day=1`."),
        demo(calendar_disabled, "Desabilitado"),
        props={
            "target": 'Um campo com a data ISO; com `mode="range"`, a tupla `(início, fim)`.',
            "min": "Primeira data aceita.",
            "max": "Última data aceita.",
            "mode": '`"single"` (padrão) ou `"range"`.',
            "first_day": "Primeiro dia da semana: 0 domingo (padrão), 1 segunda.",
            "on_change": "Handler que recebe a data; no lugar da gravação automática.",
            "disabled": "Desliga o calendário.",
        },
    )


# ---------------------------------------------------------------- DatePicker


def datepicker_basic(s):
    yield DatePicker(ChoiceState.deadline, label="Prazo de entrega", placeholder="Escolha uma data")
    yield Text(f"Prazo: {brazilian(s.choice.deadline)}", muted=True, size="sm")


def datepicker_limits(s):
    yield DatePicker(
        ChoiceState.trip,
        label="Data da viagem",
        min="2026-12-19",
        max="2027-06-30",
        description="Só de hoje até junho de 2027.",
    )


def datepicker_range(s):
    yield DatePicker(ChoiceState.stay, label="Hospedagem", mode="range", first_day=1)
    start, end = s.choice.stay
    yield Text(f"De {brazilian(start)} a {brazilian(end)}", muted=True, size="sm")


def datepicker_error(s):
    late = bool(s.choice.deadline) and s.choice.deadline < "2026-12-19"
    yield DatePicker(ChoiceState.deadline, label="Prazo", error="O prazo já passou." if late else None)


def datepicker_disabled(s):
    yield DatePicker("2026-12-25", label="Natal", disabled=True)


@docs("choice", "DatePicker")
def date_picker(s):
    yield page(
        "DatePicker",
        "Campo para digitar `dd/mm/aaaa` e botão que abre o `Calendar` num popover.",
        demo(datepicker_basic, "Padrão", "Digite a data ou escolha no calendário.", width=20),
        demo(datepicker_limits, "Com limites", width=20),
        demo(datepicker_range, "Intervalo", "Digite `dd/mm/aaaa - dd/mm/aaaa` ou clique início e fim.", width=22),
        demo(datepicker_error, "Com erro", "O erro vem da view; aqui, uma data anterior a hoje.", width=20),
        demo(datepicker_disabled, "Desabilitado", width=20),
        props={
            "target": 'Um campo com a data ISO; com `mode="range"`, a tupla `(início, fim)`.',
            "min": "Primeira data aceita.",
            "max": "Última data aceita.",
            "mode": '`"single"` (padrão) ou `"range"`.',
            "first_day": "Primeiro dia da semana: 0 domingo (padrão), 1 segunda.",
            "label": "Rótulo acima do campo.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "placeholder": "Texto do campo sem data.",
            "on_change": "Handler que recebe a data; no lugar da gravação automática.",
            "disabled": "Desliga o seletor.",
        },
    )


# ---------------------------------------------------------------- ColorPicker


def color_basic(s):
    yield ColorPicker(ChoiceState.color, label="Cor do tema")
    yield Text(f"Cor: {s.choice.color}", muted=True, size="sm")


def color_swatches(s):
    with Row(gap=2, align="center"):
        for swatch in SWATCHES:
            yield Button(
                icon="check" if s.choice.brand == swatch else None,
                size="sm",
                on_click=ChoiceState.pick_swatch,
                value=swatch,
                css={"background": swatch, "color": "white", "border-color": swatch},
                tooltip=swatch,
                key=f"swatch-{swatch}",
            )
    yield ColorPicker(ChoiceState.brand, label="Ou escolha outra", description=f"Marca: {s.choice.brand}")


def color_disabled(s):
    yield ColorPicker("#f59e0b", label="Cor fixa", disabled=True)


@docs("choice", "ColorPicker")
def color_picker(s):
    yield page(
        "ColorPicker",
        "Cor `#rrggbb`: amostra que abre o seletor do sistema e campo para digitar o hex.",
        demo(color_basic, "Padrão", "Aceita `#rgb` e `#rrggbb`; o valor é sempre `#rrggbb` em minúsculas."),
        demo(color_swatches, "Com amostras", "Botões fixos e o seletor gravam no mesmo campo.", width=20),
        demo(color_disabled, "Desabilitado"),
        props={
            "target": "Um campo de texto com a cor `#rrggbb`.",
            "label": "Rótulo acima do seletor.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "on_change": "Handler que recebe a cor; no lugar da gravação automática.",
            "disabled": "Desliga o seletor.",
        },
    )


# ---------------------------------------------------------------- InputOTP


def otp_basic(s):
    yield InputOTP(
        s.choice.otp,
        length=6,
        label="Código de verificação",
        description="Teste com 482913.",
        error="Código incorreto." if s.choice.otp_state == "wrong" else None,
        on_change=ChoiceState.type_otp,
        on_complete=ChoiceState.check_code,
    )
    if s.choice.otp_state == "ok":
        yield Badge("Verificado", tone="success", dot=True)


def otp_pin(s):
    yield InputOTP(ChoiceState.pin, length=4, label="PIN de 4 dígitos")
    yield Text(f"Digitados: {len(s.choice.pin)} de 4", muted=True, size="sm")


def otp_disabled(s):
    yield InputOTP("123", length=6, label="Código enviado", disabled=True)


@docs("choice", "InputOTP")
def input_otp(s):
    yield page(
        "InputOTP",
        "Código de `length` dígitos, uma caixa por dígito; aceita colar o código inteiro.",
        demo(otp_basic, "Padrão", "`on_complete` roda quando o último dígito entra.", width=22),
        demo(otp_pin, "Quatro dígitos", width=22),
        demo(otp_disabled, "Desabilitado", width=22),
        props={
            "target": "Um campo de texto com os dígitos.",
            "length": "Quantos dígitos.",
            "label": "Rótulo acima das caixas.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "on_change": "Handler que recebe o texto parcial a cada edição.",
            "on_complete": "Handler chamado com o código inteiro.",
            "disabled": "Desliga o campo.",
        },
    )


# ---------------------------------------------------------------- Rating


def rating_basic(s):
    yield Rating(ChoiceState.stars, label="Avaliação")
    yield Text(f"{s.choice.stars} de 5 estrelas", muted=True, size="sm")


def rating_max(s):
    yield Rating(ChoiceState.nps, max=10, label="De 0 a 10, quanto você indica o produto?")


def rating_disabled(s):
    yield Rating(4, label="Nota média", disabled=True)


@docs("choice", "Rating")
def rating(s):
    yield page(
        "Rating",
        "Estrelas de 0 a `max`. Clicar na estrela marcada zera a nota.",
        demo(rating_basic, "Padrão"),
        demo(rating_max, "Escala maior", "`max=10` desenha dez estrelas."),
        demo(rating_disabled, "Somente leitura"),
        props={
            "target": "Um campo inteiro com a nota.",
            "max": "Quantas estrelas.",
            "label": "Nome do controle para leitores de tela.",
            "on_change": "Handler que recebe a nota; no lugar da gravação automática.",
            "disabled": "Desliga o controle.",
        },
    )


# ---------------------------------------------------------------- SortableList


def sortable_basic(s):
    yield SortableList(ChoiceState.codecs, CODECS, label="Codecs, do preferido ao último")
    names = dict(CODECS)
    yield Text(" > ".join(names[c] for c in s.choice.codecs) or "nenhum", muted=True, size="sm")


def sortable_description(s):
    with Column(gap=2):
        yield SortableList(
            ChoiceState.codecs,
            CODECS,
            label="Ordem de tentativa",
            description="Arraste pela alça ou use ↑ e ↓. O × tira; o + põe de volta.",
        )


def sortable_disabled(s):
    yield SortableList(("opus", "g722"), CODECS, label="Ordem fixa", disabled=True)


@docs("choice", "SortableList")
def sortable_list(s):
    yield page(
        "SortableList",
        "Lista que se reordena arrastando. O valor é a tupla dos escolhidos, na ordem.",
        demo(sortable_basic, "Padrão", "As opções que ficam de fora viram chips com +.", width=24),
        demo(sortable_description, "Com descrição", "Compartilha o campo com a demo acima.", width=24),
        demo(sortable_disabled, "Desabilitado", width=24),
        props={
            "target": "Um campo com a tupla dos escolhidos, na ordem.",
            "options": "Lista de `(valor, rótulo)`.",
            "label": "Rótulo acima da lista.",
            "description": "Dica abaixo.",
            "on_change": "Handler que recebe a tupla; no lugar da gravação automática.",
            "disabled": "Desliga a lista.",
        },
    )
