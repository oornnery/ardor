"""Conteúdo, parte 1: Text, Heading, Card, Stat, Badge, Icon, Avatar, Image, Kbd e Code."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from ardor import (
    Avatar,
    AvatarGroup,
    Badge,
    Button,
    Card,
    CardAction,
    CardFooter,
    Code,
    Column,
    Field,
    Grid,
    Heading,
    Icon,
    Image,
    Input,
    Kbd,
    Row,
    Slider,
    Stat,
    State,
    Text,
    ToggleGroup,
    toast,
)

from ..kit import demo, page
from ..registry import docs
from ._media import AVATAR, AVATAR_GREEN, AVATAR_WARM, PHOTO, PHOTO_GREEN, PHOTO_WARM

SAMPLE_MARKDOWN = """## Notas da versão

Esta versão traz **temas** e *atalhos* novos. Veja o `CHANGELOG` completo.

- Cartões com ação no canto
- Tabela com filtro e paginação

> Atualize com `uv add ardor`.
"""


class ContentState(State):
    progress: int = 30
    running: bool = False
    step: int = 1
    step_v: int = 1
    step_error: bool = False
    banner_open: bool = True
    alert_open: bool = True
    loaded: bool = False
    loading: bool = False
    md: Field = Field(SAMPLE_MARKDOWN)
    item_pick: str = ""
    saved_at: datetime = datetime.now() - timedelta(minutes=3)
    plan: str = "Pro"
    notified: bool = False
    has_project: bool = False
    project: Field = Field()
    period: str = "month"
    icon_size: int = 24
    group_max: int = 4

    def notify(self) -> None:
        self.notified = True
        toast("Convite enviado", description="ana@empresa.com.br", tone="success")

    def add_project(self) -> None:
        self.has_project = True

    def remove_project(self) -> None:
        self.has_project = False

    def clear_project(self) -> None:
        self.project = Field()

    def create_project(self) -> None:
        toast("Projeto criado", tone="success", description=self.project.value or "sem nome")
        self.project = Field()

    def undo_notify(self) -> None:
        self.notified = False

    async def run_progress(self) -> None:
        self.running, self.progress = True, 0
        while self.progress < 100:
            await asyncio.sleep(0.15)
            self.progress = min(100, self.progress + 10)
        self.running = False
        toast("Upload concluído", tone="success")

    def bump(self, delta: int) -> None:
        self.progress = max(0, min(100, self.progress + delta))

    def less(self) -> None:
        self.bump(-10)

    def more(self) -> None:
        self.bump(10)

    def toggle_step_error(self) -> None:
        self.step_error = not self.step_error

    def next_step(self) -> None:
        self.step = min(self.step + 1, 3)

    def prev_step(self) -> None:
        self.step = max(self.step - 1, 0)

    def close_banner(self) -> None:
        self.banner_open = False

    def reopen_banner(self) -> None:
        self.banner_open = True

    def close_alert(self) -> None:
        self.alert_open = False

    def reopen_alert(self) -> None:
        self.alert_open = True

    async def load(self) -> None:
        self.loading, self.loaded = True, False
        await asyncio.sleep(1.5)
        self.loading, self.loaded = False, True

    def reset_load(self) -> None:
        self.loaded = False

    def pick_item(self, name: str) -> None:
        self.item_pick = name

    def save(self) -> None:
        self.saved_at = datetime.now()
        toast("Salvo agora")


# ---------------------------------------------------------------- Text


def text_basic():
    with Column(gap=1):
        yield Text("Texto no tamanho padrão.")
        yield Text("Texto apagado, para apoio.", muted=True)
        yield Text("Texto em destaque.", weight="semibold")


def text_sizes():
    with Column(gap=1, align="center"):
        for size in ("xs", "sm", "base", "lg", "xl", "2xl"):
            yield Text(f"Tamanho {size}", size=None if size == "base" else size)


def text_mono_truncate():
    with Column(gap=2, width=80):
        yield Text("a3f9c2e1-7b44-4d10-9a2e-0c5e8d1f6b73", mono=True, size="sm")
        yield Text("Relatório trimestral de vendas da região sul, versão final revisada", truncate=True)


@docs("content", "Text")
def text_page(s):
    yield page(
        "Text",
        "Texto simples. Uma `str` produzida pela view já vira um `Text`; o componente dá tamanho, peso e cor.",
        demo(text_basic, "Padrão", "`muted` apaga a cor e `weight` engrossa a letra."),
        demo(text_sizes, "Tamanhos", "De `xs` a `4xl`; sem `size` é o tamanho base."),
        demo(text_mono_truncate, "Código e corte", "`mono` serve para IDs; `truncate` corta com reticências."),
        props={
            "text": "O conteúdo; qualquer valor vira texto.",
            "size": "`xs`, `sm`, `lg`, `xl`, `2xl`, `3xl` ou `4xl`; sem valor, o tamanho base.",
            "weight": "`medium`, `semibold` ou `bold`.",
            "muted": "Cor apagada, para texto de apoio.",
            "mono": "Fonte monoespaçada.",
            "truncate": "Corta o que passa da largura, com reticências.",
        },
    )


# ---------------------------------------------------------------- Heading


def heading_levels():
    with Column(gap=2):
        yield Heading("Título nível 1", level=1)
        yield Heading("Título nível 2", level=2)
        yield Heading("Título nível 3", level=3)
        yield Heading("Título nível 4", level=4)


def heading_section():
    with Column(gap=1):
        yield Heading("Faturamento", level=2)
        yield Text("Receita e despesas dos últimos 12 meses.", muted=True)


@docs("content", "Heading")
def heading_page(s):
    yield page(
        "Heading",
        "Título de seção, de `<h1>` a `<h4>`. O nível define o tamanho e o lugar na estrutura da página.",
        demo(heading_levels, "Níveis", "Use um `level=1` por página e desça sem pular níveis."),
        demo(heading_section, "Com apoio", "Um `Text` apagado embaixo explica a seção."),
        props={
            "text": "O texto do título.",
            "level": "De 1 (maior) a 4 (menor).",
        },
    )


# ---------------------------------------------------------------- Card


def card_basic(s):
    with Card(title="Criar projeto", description="Comece com um modelo pronto.", width="100%"):
        yield Input(s.content.project, label="Nome", placeholder="meu-projeto")
        yield CardFooter(
            Button("Limpar", variant="outline", on_click=ContentState.clear_project),
            Button("Criar", variant="primary", on_click=ContentState.create_project),
        )


def card_action(s):
    with Card(title="Notificações", description="Você tem 3 mensagens não lidas.", width="100%"):
        yield CardAction(Button(icon="settings", variant="ghost", size="sm", tooltip="Ajustes"))
        for who, what in (("Ana", "comentou no seu pedido"), ("Bruno", "enviou um arquivo"), ("Carla", "marcou você")):
            yield Text(f"{who} {what}", size="sm")


def card_icon():
    with Grid(cols=2, gap=3, width="100%"):
        yield Card(
            Text("Todas as 21 etapas passaram.", muted=True), title="Testes", icon="circle-check", meta="21 de 21"
        )
        yield Card(
            Text("2 vulnerabilidades abertas.", muted=True), title="Segurança", icon="shield-alert", meta="2 alertas"
        )


def card_plain():
    with Card(width="100%"):
        yield Heading("R$ 1.299,90", level=2)
        yield Text("Total da compra, com frete grátis.", muted=True, size="sm")


@docs("content", "Card")
def card_page(s):
    yield page(
        "Card",
        "Cartão para agrupar conteúdo: título, descrição, corpo, ação no canto e rodapé.",
        demo(card_basic, "Com rodapé", "`CardFooter` põe as ações alinhadas à direita.", width=24),
        demo(card_action, "Ação no canto", "`CardAction` fica ao lado do título.", width=26),
        demo(card_icon, "Ícone e meta", "`icon` vem antes do título e `meta` depois, apagado.", width=36),
        demo(card_plain, "Sem cabeçalho", "Sem `title` o cartão é só a caixa.", width=22),
        props={
            "title": "O título do cartão.",
            "description": "Uma linha de apoio embaixo do título.",
            "icon": "Ícone Lucide antes do título.",
            "meta": 'Texto apagado depois do título (`"21 de 21"`).',
        },
        also=("CardAction", "CardFooter"),
    )


# ---------------------------------------------------------------- Stat


def stat_basic(s):
    year = s.content.period == "year"
    yield ToggleGroup(ContentState.period, [("month", "Mês"), ("year", "Ano")], required=True)
    with Row(gap=8, align="start"):
        yield Stat("Receita", "R$ 561 mil" if year else "R$ 48,2 mil", delta="+12%", tone="success")
        yield Stat("Cancelamentos", "412" if year else "37", delta="+5%", tone="destructive")
        yield Stat("Clientes", "1.284")


def stat_small():
    with Row(gap=3):
        yield Stat("Online", "128", size="sm", dot="success")
        yield Stat("Em espera", "14", size="sm", dot="warning")
        yield Stat("Fora do ar", "2", size="sm", dot="destructive")


@docs("content", "Stat")
def stat_page(s):
    yield page(
        "Stat",
        "Um número em destaque com rótulo e variação. A peça de qualquer painel de métricas.",
        demo(stat_basic, "Com variação", "`delta` mostra a mudança e `tone` a pinta de verde ou vermelho."),
        demo(stat_small, "Compacto", '`size="sm"` vira a caixinha de painel; `dot` põe um ponto de estado.'),
        props={
            "label": "O que o número mede.",
            "value": "O número em destaque.",
            "delta": 'A variação (`"+4%"`), embaixo do número.',
            "tone": "A cor da variação: `success`, `destructive`...",
            "size": "`default` ou `sm` (caixinha).",
            "dot": "Ponto de estado antes do valor, com o tom dado.",
        },
    )


# ---------------------------------------------------------------- Badge


def badge_tones():
    with Row(wrap=True, gap=2, justify="center"):
        yield Badge("Padrão")
        yield Badge("Secundário", tone="secondary")
        yield Badge("Contorno", tone="outline")
        yield Badge("Sucesso", tone="success")
        yield Badge("Atenção", tone="warning")
        yield Badge("Erro", tone="destructive")
        yield Badge("Info", tone="info")


def badge_dot():
    with Row(wrap=True, gap=2, justify="center"):
        yield Badge("Gravando", tone="outline", dot="destructive")
        yield Badge("Online", tone="outline", dot="success")
        yield Badge("Em revisão", tone="warning", dot=True)


def badge_context():
    with Row(gap=2):
        yield Text("Pedido #1042", weight="medium")
        yield Badge("Pago", tone="success")
        yield Badge("3 itens", tone="secondary")


@docs("content", "Badge")
def badge_page(s):
    yield page(
        "Badge",
        "Etiqueta curta para status, contagem ou categoria.",
        demo(badge_tones, "Tons", "`tone` escolhe a cor pelo significado: sucesso, atenção, erro."),
        demo(badge_dot, "Com ponto", '`dot=True` usa a cor do texto; `dot="success"` escolhe a cor.'),
        demo(badge_context, "No texto", "Cabe ao lado de um título ou numa linha de lista."),
        props={
            "text": "O texto da etiqueta.",
            "tone": "`default`, `secondary`, `outline`, `success`, `warning`, `destructive` ou `info`.",
            "dot": "Ponto antes do texto: `True` ou o tom do ponto.",
        },
    )


# ---------------------------------------------------------------- Icon


def icon_sizes(s):
    yield Icon("heart", size=s.content.icon_size)
    yield Slider(ContentState.icon_size, min=12, max=64, label=f"Tamanho: {s.content.icon_size}px")


def icon_gallery():
    names = (
        "house",
        "user",
        "settings",
        "bell",
        "search",
        "mail",
        "calendar",
        "star",
        "trash-2",
        "download",
        "lock",
        "globe",
    )
    with Grid(cols=6, gap=4):
        for name in names:
            with Column(gap=1, align="center"):
                yield Icon(name, size=20)
                yield Text(name, size="xs", muted=True)


def icon_color():
    with Row(gap=3):
        yield Icon("circle-check", size=22, css={"color": "var(--success, #16a34a)"})
        yield Icon("triangle-alert", size=22, css={"color": "#d97706"})
        yield Icon("circle-x", size=22, css={"color": "var(--destructive)"})
        yield Icon("info", size=22, css={"color": "var(--muted-foreground)"})


@docs("content", "Icon")
def icon_page(s):
    yield page(
        "Icon",
        "Ícone do Lucide pelo nome. Um nome que não existe dá erro com sugestões parecidas.",
        demo(icon_sizes, "Tamanhos", "`size` é em pixels (padrão 16).", width=18),
        demo(icon_gallery, "Alguns nomes", "São mais de mil; veja todos em lucide.dev.", width=34),
        demo(icon_color, "Cor", 'O ícone herda a cor do texto; mude com `css={"color": ...}`.'),
        props={
            "name": 'O nome do ícone Lucide (`"server"`, `"layout-dashboard"`).',
            "size": "Lado do ícone, em pixels.",
        },
    )


# ---------------------------------------------------------------- Avatar


def avatar_basic():
    with Row(gap=3):
        yield Avatar(name="Ana Souza")
        yield Avatar(name="Bruno")
        yield Avatar(name="Carla Dias Lima")
        yield Avatar()


def avatar_photo():
    with Row(gap=3):
        yield Avatar(src=AVATAR, name="Ana Souza")
        yield Avatar(src=AVATAR_WARM, name="Bruno Lima")
        yield Avatar(src=AVATAR_GREEN, name="Carla Dias")


def avatar_group(s):
    team = (
        Avatar(src=AVATAR, name="Ana Souza"),
        Avatar(src=AVATAR_WARM, name="Bruno Lima"),
        Avatar(src=AVATAR_GREEN, name="Carla Dias"),
        Avatar(name="Davi Rocha"),
        Avatar(name="Eva Lins"),
        Avatar(name="Caio Melo"),
    )
    with Column(gap=3):
        yield Slider(ContentState.group_max, min=1, max=6, label=f"max: {s.content.group_max}")
        yield AvatarGroup(*team, max=s.content.group_max)
        yield AvatarGroup(*team[:3], size="lg")


def avatar_broken():
    with Row(gap=3):
        yield Avatar(src="/nao-existe.png", name="Ana Souza")


def avatar_sizes():
    with Row(gap=3, align="center"):
        yield Avatar(name="Ana Souza", size="sm")
        yield Avatar(name="Ana Souza")
        yield Avatar(name="Ana Souza", size="lg")
        yield Avatar(name="Ana Souza", size=16)
        yield Avatar(src=AVATAR, name="Ana Souza", size=20)


@docs("content", "Avatar")
def avatar_page(s):
    yield page(
        "Avatar",
        "A foto de uma pessoa, ou as iniciais do nome quando não há foto.",
        demo(avatar_basic, "Iniciais", "As iniciais saem do `name`: primeira e última palavra; sem nome, `?`."),
        demo(avatar_photo, "Com foto", "`src` aceita caminho, URL ou `data:`."),
        demo(
            avatar_group,
            "Em grupo",
            "`AvatarGroup` sobrepõe os avatares; o que passa de `max` vira `+N`, com os nomes numa dica.",
        ),
        demo(avatar_broken, "Foto que falha", "Se a imagem não carrega, aparecem as iniciais."),
        demo(
            avatar_sizes,
            "Tamanhos",
            "`size`: `sm`, `md` (padrão), `lg` ou um número na escala (16 = 4rem). Iniciais e foto acompanham.",
        ),
        props={
            "src": "A foto: caminho, URL ou `data:`.",
            "trusted": "True: aceita `src` em localhost ou na rede interna (endereço seu, não dado alheio).",
            "name": "O nome; vira as iniciais quando não há `src`.",
            "size": "`sm`, `md` (padrão), `lg` ou um número na escala (4 = 1rem).",
            "AvatarGroup(max=)": "Quantos avatares aparecem (4); o resto vira `+N` com a dica dos nomes.",
            "AvatarGroup(size=)": "O tamanho de todos os avatares do grupo, como no `Avatar`.",
        },
    )


# ---------------------------------------------------------------- Image


def image_basic():
    yield Image(PHOTO, alt="Montanhas ao fim da tarde", width=96, height=48)


def image_fit():
    with Row(gap=3, align="start"):
        for fit in ("cover", "contain", "fill"):
            with Column(gap=1, align="center"):
                yield Image(
                    PHOTO_WARM,
                    alt=f"Duna, fit {fit}",
                    fit=fit,
                    width=36,
                    height=36,
                    css={"border": "1px solid var(--border)"},
                )
                yield Text(fit, mono=True, size="xs", muted=True)


def image_rounded():
    with Row(gap=3):
        yield Image(PHOTO_GREEN, alt="Vale verde", width=28, height=28, css={"border-radius": "9999px"})
        yield Image(PHOTO, alt="Montanhas", width=44, height=28, css={"border-radius": "0.75rem"})


@docs("content", "Image")
def image_page(s):
    yield page(
        "Image",
        "Imagem local, remota ou `data:`, com `alt` para leitores de tela e `fit` para o corte.",
        demo(image_basic, "Padrão", "Dê `width` e `height`; sem eles a imagem toma o tamanho de origem."),
        demo(
            image_fit,
            "Ajuste",
            "`fit` é o `object-fit`: `cover` corta, `contain` mostra inteira, `fill` estica.",
            width=30,
        ),
        demo(image_rounded, "Cantos", 'Arredonde com `css={"border-radius": ...}`.'),
        props={
            "src": "Caminho, URL ou `data:`.",
            "trusted": "True: aceita `src` em localhost ou na rede interna (endereço seu, não dado alheio).",
            "alt": "Texto alternativo, lido por leitores de tela.",
            "fit": "`cover`, `contain`, `fill`, `none` ou `scale-down`.",
        },
    )


# ---------------------------------------------------------------- Kbd


def kbd_basic():
    with Row(gap=2):
        yield Kbd("Esc")
        yield Kbd("Enter")
        yield Kbd("Tab")


def kbd_combo():
    with Row(gap=4):
        yield Kbd("Ctrl+K")
        yield Kbd("Ctrl+Shift+P")
        yield Kbd("Alt+←")


def kbd_inline():
    with Row(gap=2):
        yield Text("Para buscar, aperte")
        yield Kbd("Ctrl+K")
        yield Text("em qualquer tela.")


@docs("content", "Kbd")
def kbd_page(s):
    yield page(
        "Kbd",
        "Tecla ou atalho de teclado, no estilo de uma tecla de verdade.",
        demo(kbd_basic, "Teclas"),
        demo(kbd_combo, "Atalhos", "Escreva a combinação num texto só."),
        demo(kbd_inline, "No meio da frase"),
        props={"text": 'A tecla ou combinação (`"Ctrl+K"`).'},
    )


# ---------------------------------------------------------------- Code


def code_python():
    yield Code(
        "from ardor import App, Button\n\n\ndef view():\n    yield Button('Oi')\n\n\nApp(None, view).run()",
        lang="python",
    )


def code_json():
    yield Code('{\n  "nome": "ardor",\n  "versao": "0.0.13",\n  "ativo": true\n}', lang="json")


def code_shell():
    yield Code("uv add ardor\nuv run python app.py", lang="bash")


def code_plain():
    yield Code("Sem linguagem: só o bloco, sem cores.")


def code_tokens():
    yield Code(
        tokens=[
            ("-- consulta", "comment"),
            ("\n", "name"),
            ("SELECT", "keyword"),
            (" ", "name"),
            ("count", "function"),
            ("(", "punctuation"),
            ("*", "name"),
            (")", "punctuation"),
            (" ", "name"),
            ("FROM", "keyword"),
            (" users ", "name"),
            ("WHERE", "keyword"),
            (" age > ", "name"),
            ("18", "number"),
            (" ", "name"),
            ("AND", "keyword"),
            (" name = ", "name"),
            ("'<b>Ana</b>'", "string"),
        ],
        lang="sql",
    )


@docs("content", "Code")
def code_doc(s):
    yield page(
        "Code",
        "Bloco de código com destaque de sintaxe e um botão para copiar.",
        demo(code_python, "Python", width=34),
        demo(code_json, "JSON", width=34),
        demo(code_shell, "Terminal", width=34),
        demo(code_plain, "Sem linguagem", width=34),
        demo(
            code_tokens,
            "Tokens do Python",
            "Para uma linguagem que a lib não conhece: cada trecho vem com a sua classe; o texto sai sempre escapado.",
            width=34,
        ),
        props={
            "text": "O código.",
            "lang": "`python`, `js`, `json` ou `bash` liga o destaque; sem valor, texto puro.",
            "tokens": (
                "Lista de `(texto, classe)`, no lugar de `text`. Classes: `name` (sem cor), `keyword`, `string`, "
                "`number`, `comment`, `function`, `builtin`, `decorator`, `tag`, `attribute`, `punctuation`; "
                "outra levanta `ValueError`."
            ),
        },
    )
