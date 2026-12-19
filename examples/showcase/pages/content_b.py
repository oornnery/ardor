"""Conteúdo, parte 2: Markdown, Empty, Skeleton, Alert, Banner, Progress, Spinner, Timeline, Stepper, Item,
DescriptionList e RelativeTime."""

from __future__ import annotations

from datetime import datetime, timedelta

from ardor import (
    Alert,
    Avatar,
    Banner,
    Button,
    Card,
    Column,
    DescriptionList,
    Empty,
    Grid,
    Item,
    ItemGroup,
    Markdown,
    Progress,
    RelativeTime,
    Row,
    Separator,
    Skeleton,
    Spinner,
    Stepper,
    Text,
    TextArea,
    Timeline,
)

from ..kit import demo, page
from ..registry import docs
from ._media import AVATAR, AVATAR_GREEN, AVATAR_WARM
from .content import ContentState

# ---------------------------------------------------------------- Markdown


def markdown_basic():
    yield Markdown(
        "## Primeiros passos\n\nInstale com `uv add ardor` e abra a **primeira janela** em poucas linhas.\n\n"
        "- Escreva a view em Python\n- Rode com `uv run`\n\nVeja também o [guia](https://example.com)."
    )


def markdown_code():
    yield Markdown(
        "Uma view é uma função que dá `yield` nos componentes:\n\n"
        "```python\ndef view(s):\n    yield Text('Olá')\n```\n\n> Sem HTML nem JavaScript.",
    )


def markdown_live(s):
    with Grid(cols=2, gap=4, align="start", width="100%"):
        yield TextArea(s.content.md, label="Markdown", rows=9)
        yield Markdown(s.content.md.value)


@docs("content", "Markdown")
def markdown_page(s):
    yield page(
        "Markdown",
        "Texto em Markdown: títulos, listas, código, citação e links. O que não é Markdown vira texto escapado.",
        demo(markdown_live, "Padrão", "Edite à esquerda; a prévia acompanha a cada tecla.", width=48),
        demo(markdown_basic, "Texto simples", width=34),
        demo(markdown_code, "Com código e citação", width=34),
        props={"text": "O Markdown. Links só aceitam `http`, `https` e `mailto`."},
    )


# ---------------------------------------------------------------- Empty


def empty_basic(s):
    if s.content.has_project:
        yield Item(title="meu-projeto", description="Criado agora", icon="folder", variant="outline", actions=[
            Button("Excluir", size="sm", variant="outline", on_click=ContentState.remove_project)])  # fmt: skip
        return
    yield Empty(
        Button("Novo projeto", icon="plus", on_click=ContentState.add_project),
        icon="folder-open",
        title="Nenhum projeto ainda",
        description="Crie o primeiro projeto para começar.",
    )


def empty_search():
    yield Empty(
        Button("Limpar filtros", variant="outline"),
        icon="search-x",
        title="Nada encontrado",
        description="Nenhum pedido bate com “atrasado”. Tente outro termo.",
    )


def empty_plain():
    yield Empty(icon="inbox", title="Caixa de entrada vazia")


@docs("content", "Empty")
def empty_page(s):
    yield page(
        "Empty",
        "Estado vazio: o que mostrar quando não há nada ainda, com um caminho para sair dele.",
        demo(empty_basic, "Com ação", "Os filhos (um botão) vão embaixo da descrição.", width=30),
        demo(empty_search, "Busca sem resultado", width=30),
        demo(empty_plain, "Mínimo", "Só ícone e título.", width=30),
        props={
            "icon": "Ícone Lucide no topo.",
            "title": "A frase principal.",
            "description": "Uma explicação curta.",
        },
    )


# ---------------------------------------------------------------- Skeleton


def skeleton_card():
    with Row(gap=3):
        yield Skeleton(width=12, height=12, css={"border-radius": "9999px"})
        with Column(gap=2):
            yield Skeleton(width=48, height=4)
            yield Skeleton(width=32, height=4)


def skeleton_load(s):
    yield Button("Carregar perfil", variant="outline", loading=s.content.loading, on_click=ContentState.load)
    if s.content.loaded:
        with Row(gap=3):
            yield Avatar(src=AVATAR, name="Ana Souza")
            with Column(gap=0):
                yield Text("Ana Souza", weight="medium")
                yield Text("ana@empresa.com.br", muted=True, size="sm")
    else:
        with Row(gap=3):
            yield Skeleton(width=10, height=10, css={"border-radius": "9999px"})
            with Column(gap=2):
                yield Skeleton(width=32, height=4)
                yield Skeleton(width=44, height=4)


def skeleton_blocks():
    with Column(gap=2, width="100%"):
        yield Skeleton(height=32)
        yield Skeleton(height=4)
        yield Skeleton(width="60%", height=4)


@docs("content", "Skeleton")
def skeleton_page(s):
    yield page(
        "Skeleton",
        "Bloco pulsante que ocupa o lugar do conteúdo enquanto ele carrega.",
        demo(skeleton_load, "Padrão", "O handler `async` troca o esqueleto pelo conteúdo quando termina."),
        demo(skeleton_card, "Perfil", "`width` e `height` usam a escala (4 = 1rem); arredonde com `css`."),
        demo(skeleton_blocks, "Cartão", "Sem `width` ele ocupa a linha toda.", width=22),
        props={
            "width": "Largura: número na escala ou CSS.",
            "height": "Altura: número na escala ou CSS.",
        },
    )


# ---------------------------------------------------------------- Alert


def alert_tones():
    with Column(gap=3, width="100%"):
        yield Alert("Tudo certo", "O backup de ontem terminou sem erros.", tone="success", icon="circle-check")
        yield Alert("Nova versão", "A 0.0.14 já está disponível para instalar.", tone="info", icon="info")
        yield Alert(
            "Espaço quase cheio", "Restam 4% do disco; limpe arquivos antigos.", tone="warning", icon="triangle-alert"
        )
        yield Alert("Falha no pagamento", "O cartão final 4242 foi recusado.", tone="destructive", icon="circle-x")


def alert_basic():
    yield Alert("Dica", "Aperte Ctrl+K para buscar em qualquer tela.", icon="lightbulb")


def alert_closable(s):
    if s.content.alert_open:
        yield Alert(
            "Convite enviado", "Ana vai receber o link por e-mail.", tone="info", icon="info",
            on_close=ContentState.close_alert, key="alert-close",
        )  # fmt: skip
    else:
        yield Button("Mostrar de novo", variant="outline", size="sm", on_click=ContentState.reopen_alert)


def alert_markup():
    yield Alert(
        "Use `uv sync`", "Instala as dependências do **projeto**; veja a [documentação](https://docs.astral.sh/uv/)."
    )


def alert_title_only():
    yield Alert(text="Suas alterações foram salvas.", tone="success", icon="check")


@docs("content", "Alert")
def alert_page(s):
    yield page(
        "Alert",
        "Aviso fixo dentro da página, com tom e ícone. Para um aviso que some sozinho, use `toast`.",
        demo(alert_tones, "Tons", "`tone` escolhe a cor; `icon` o desenho.", width=34),
        demo(alert_basic, "Padrão", width=34),
        demo(alert_title_only, "Só texto", width=34),
        demo(alert_closable, "Com botão de fechar", "`on_close=` mostra o ×; o handler decide o que some.", width=34),
        demo(
            alert_markup,
            "Marcação em linha",
            "Título e texto aceitam `código`, **negrito**, *itálico* e links.",
            width=34,
        ),
        props={
            "title": "A primeira linha, em destaque.",
            "text": "A explicação.",
            "tone": "`default`, `info`, `success`, `warning` ou `destructive`.",
            "icon": "Ícone Lucide à esquerda.",
            "on_close": "Handler do botão ×; sem ele o aviso não tem botão.",
            "close_label": "Nome do botão para leitor de tela (padrão: Fechar aviso).",
        },
    )


# ---------------------------------------------------------------- Banner


def banner_closable(s):
    if s.content.banner_open:
        yield Banner(
            "Nova versão disponível: a 0.0.14 traz temas e atalhos.",
            tone="info", icon="sparkles", on_close=ContentState.close_banner, width="100%",
        )  # fmt: skip
    else:
        yield Button("Mostrar o aviso de novo", variant="outline", size="sm", on_click=ContentState.reopen_banner)


def banner_tones():
    with Column(gap=2, width="100%"):
        yield Banner("Manutenção programada para domingo, às 3h.", tone="warning", icon="wrench")
        yield Banner("Você está no ambiente de testes.", tone="default", icon="flask-conical")
        yield Banner("Sem conexão com o servidor.", tone="destructive", icon="wifi-off")


@docs("content", "Banner")
def banner_page(s):
    yield page(
        "Banner",
        "Faixa de aviso no topo da página, com o tom do `Alert`. Com `on_close` a pessoa pode dispensá-la.",
        demo(banner_closable, "Dispensável", "`on_close` mostra o X; o estado decide se o banner existe.", width=40),
        demo(banner_tones, "Tons", width=40),
        props={
            "text": "A mensagem.",
            "tone": "`default`, `info`, `success`, `warning` ou `destructive`.",
            "icon": "Ícone Lucide à esquerda.",
            "on_close": "Handler do botão de fechar; sem ele o botão não aparece.",
        },
    )


# ---------------------------------------------------------------- Progress


def progress_basic(s):
    with Column(gap=3, width="100%"):
        yield Progress(s.content.progress)
        with Row(justify="between"):
            yield Text(f"{s.content.progress}%", size="sm", muted=True)
            with Row(gap=2):
                yield Button(icon="minus", size="sm", variant="outline", on_click=ContentState.less, tooltip="Menos")
                yield Button(icon="plus", size="sm", variant="outline", on_click=ContentState.more, tooltip="Mais")


def progress_upload(s):
    with Column(gap=3, width="100%"):
        yield Progress(s.content.progress)
        yield Button("Enviar arquivo", icon="upload", loading=s.content.running, on_click=ContentState.run_progress)


def progress_labeled(s):
    yield Progress(s.content.progress, label="Envio do arquivo", show_value=True)


def progress_indeterminate():
    with Column(gap=2, width="100%"):
        yield Text("Preparando o ambiente...", size="sm", muted=True)
        yield Progress()


@docs("content", "Progress")
def progress_page(s):
    yield page(
        "Progress",
        "Barra de progresso de 0 a 100. Sem valor, ela fica indeterminada.",
        demo(progress_basic, "Padrão", "Os botões mudam o valor no estado.", width=26),
        demo(progress_upload, "Com tarefa", "Um handler `async` avança o valor a cada `await`.", width=26),
        demo(
            progress_labeled, "Com porcentagem", "`show_value=True` escreve o valor; `label=` nomeia a barra.", width=26
        ),
        demo(
            progress_indeterminate, "Indeterminada", "`Progress()` sem valor, quando não dá para saber o fim.", width=26
        ),
        props={
            "value": "De 0 a `max`; `None` deixa a barra indeterminada.",
            "max": "O valor que significa 100%.",
            "label": "Nome da barra para leitor de tela.",
            "show_value": "Mostra a porcentagem ao lado da barra.",
        },
    )


# ---------------------------------------------------------------- Spinner


def spinner_basic():
    with Row(gap=3):
        yield Spinner()
        yield Text("Carregando...", muted=True)


def spinner_button():
    with Row(gap=3):
        yield Button("Salvando", loading=True)
        yield Button("Enviar", variant="outline", loading=True, disabled=True)


def spinner_block():
    with Card(width="100%"):
        yield Empty(Spinner(), title="Sincronizando", description="Isso leva só alguns segundos.")


@docs("content", "Spinner")
def spinner_page(s):
    yield page(
        "Spinner",
        "Indicador circular de carregamento, com `role=status` para leitores de tela.",
        demo(spinner_basic, "Padrão"),
        demo(spinner_button, "No botão", "`Button(loading=True)` já traz o spinner."),
        demo(spinner_block, "Em bloco", "Dentro de um `Empty`, para ocupar uma área.", width=24),
        props={"label": "O texto lido por leitores de tela (padrão `Carregando`)."},
    )


# ---------------------------------------------------------------- Timeline


def timeline_basic():
    yield Timeline(
        [
            ("Pedido confirmado", "Pagamento aprovado no cartão.", "09:12"),
            ("Em separação", "O estoque separou os 3 itens.", "10:40"),
            ("Enviado", "Código de rastreio BR123456789.", "14:05"),
            ("Entregue", "Recebido por Ana Souza.", "Ontem, 16:30"),
        ]
    )


def timeline_short():
    yield Timeline([("Conta criada", "", "12/03"), ("Primeiro projeto", "", "14/03"), ("Plano Pro", "", "02/04")])


def timeline_tones():
    yield Timeline(
        [
            ("Build concluído", "42 testes passaram.", "10:02", {"icon": "check", "tone": "success"}),
            (
                "Aviso de lentidão",
                "A etapa de imagens levou 3 min.",
                "10:05",
                {"icon": "triangle-alert", "tone": "warning"},
            ),
            ("Deploy em produção", "Versão 0.0.22.", "10:09", {"icon": "rocket", "tone": "info"}),
            (
                "Falha no healthcheck",
                "Revertido para a versão anterior.",
                "10:11",
                {"icon": "x", "tone": "destructive"},
            ),
        ]
    )


@docs("content", "Timeline")
def timeline_page(s):
    yield page(
        "Timeline",
        "Eventos em ordem, cada um com título, texto e horário.",
        demo(timeline_basic, "Padrão", "`items` é uma lista de `(título, texto, horário)`.", width=30),
        demo(timeline_short, "Só título e data", "Texto vazio deixa o evento mais enxuto.", width=30),
        demo(
            timeline_tones,
            "Ícone e tom",
            'Um 4º item `{"icon":, "tone":}` (success, warning, info, destructive).',
            width=30,
        ),
        props={
            "items": 'Lista de `(título, texto, horário)` (texto e horário opcionais), com um 4º item `{"icon": nome, '
            '"tone": tom}` ou um dict `{"title":, "text":, "time":, "icon":, "tone":}`.'
        },
    )


# ---------------------------------------------------------------- Stepper

STEPS = [("Conta", "Seus dados"), ("Plano", "Escolha um"), ("Pagamento", "Cartão ou Pix"), ("Pronto", "Bem-vindo")]


def stepper_basic(s):
    with Column(gap=4, width="100%"):
        yield Stepper(STEPS, current=ContentState.step)
        with Row(gap=2, justify="end"):
            yield Button("Voltar", variant="outline", on_click=ContentState.prev_step, disabled=s.content.step == 0)
            yield Button("Continuar", on_click=ContentState.next_step, disabled=s.content.step == 3)


def stepper_plain():
    yield Stepper(["Carrinho", "Entrega", "Pagamento"], current=1)


def stepper_vertical(s):
    with Row(gap=6, align="start"):
        yield Stepper(
            STEPS, current=ContentState.step_v, orientation="vertical", error=2 if s.content.step_error else None
        )
        yield Button(
            "Tirar o erro" if s.content.step_error else "Marcar erro em Pagamento",
            variant="outline", size="sm", on_click=ContentState.toggle_step_error,
        )  # fmt: skip


@docs("content", "Stepper")
def stepper_page(s):
    yield page(
        "Stepper",
        "Os passos de um assistente. `current` marca onde a pessoa está; os anteriores ficam concluídos.",
        demo(stepper_basic, "Com navegação", "`steps` aceita `(título, apoio)`; os botões mudam `current`.", width=40),
        demo(stepper_plain, "Só títulos", "Uma lista de textos basta.", width=40),
        demo(stepper_vertical, "Vertical com erro", '`orientation="vertical"`; `error=` marca um passo.', width=40),
        props={
            "steps": "Lista de títulos ou de `(título, apoio)`.",
            "current": "O passo ativo (0 é o primeiro). Aceita campo do estado: com ele, clicar num passo o escolhe.",
            "on_change": "Handler que recebe o índice do passo clicado; liga os passos como botões.",
            "orientation": "`horizontal` (padrão) ou `vertical`.",
            "error": "Índice do passo com erro (ou `None`).",
        },
    )


# ---------------------------------------------------------------- Item


def item_basic(s):
    invited = s.content.notified
    yield Item(
        title="Ana Souza", description="ana@empresa.com.br", icon="user",
        actions=[Button("Convidada" if invited else "Convidar", size="sm", variant="outline", disabled=invited,
                        on_click=ContentState.notify)], variant="outline", width="100%",
    )  # fmt: skip
    if invited:
        yield Button("Desfazer convite", variant="ghost", size="sm", on_click=ContentState.undo_notify)


def item_variants():
    with Column(gap=2, width="100%"):
        yield Item(title="Padrão", description="Sem borda nem fundo.", icon="file")
        yield Item(title="Contorno", description="Com borda.", icon="file", variant="outline")
        yield Item(title="Apagado", description="Com fundo suave.", icon="file", variant="muted")
        yield Item(title="Pequeno", icon="file", variant="outline", size="sm")


def item_list(s):
    with ItemGroup(width="100%"):
        for i, (name, role, src) in enumerate(
            (
                ("Ana Souza", "Design", AVATAR),
                ("Bruno Lima", "Backend", AVATAR_WARM),
                ("Carla Dias", "Dados", AVATAR_GREEN),
            )
        ):
            if i:
                yield Separator()
            yield Item(
                title=name, description=role, media=Avatar(src=src, name=name),
                on_click=ContentState.pick_item, value=name,
            )  # fmt: skip
    yield Text(f"Escolhido: {s.content.item_pick or 'ninguém'}", muted=True, size="sm")


@docs("content", "Item")
def item_doc(s):
    yield page(
        "Item",
        "Linha de lista com mídia, título, descrição e ações. Serve para pessoas, arquivos, configurações.",
        demo(item_basic, "Padrão", "`icon`, `title`, `description` e `actions` montam a linha.", width=34),
        demo(item_variants, "Variantes e tamanho", "`variant` e `size` ajustam a aparência.", width=30),
        demo(
            item_list,
            "Lista clicável",
            "`ItemGroup` junta os itens; um `Separator()` entre eles vira o divisor.",
            width=30,
        ),
        props={
            "title": "A primeira linha, em destaque.",
            "description": "A linha de apoio.",
            "icon": "Ícone Lucide num quadrado com borda.",
            "media": "Um componente (um `Avatar`, uma `Image`) no lugar do ícone.",
            "actions": "Lista de componentes alinhados à direita.",
            "variant": "`default`, `outline` ou `muted`.",
            "size": "`default` ou `sm`.",
            "on_click": "Torna o item clicável (Enter e Espaço também).",
            "value": "O que o handler recebe.",
        },
        also=("ItemGroup",),
    )


# ---------------------------------------------------------------- DescriptionList

ACCOUNT = {"Nome": "Ana Souza", "E-mail": "ana@empresa.com.br", "Plano": "Pro", "Desde": "12/03/2024"}


def descriptions_horizontal():
    yield DescriptionList(ACCOUNT, width="100%")


def descriptions_vertical():
    yield DescriptionList(ACCOUNT, orientation="vertical")


def descriptions_card():
    with Card(title="Detalhes do pedido", description="Pedido #1042", width="100%"):
        yield DescriptionList(
            [("Status", "Enviado"), ("Total", "R$ 1.299,90"), ("Entrega", "Correios, 3 dias úteis")],
        )


@docs("content", "DescriptionList")
def description_list_page(s):
    yield page(
        "DescriptionList",
        "Pares de rótulo e valor num `<dl>`: os dados de uma conta, de um pedido, de um arquivo.",
        demo(descriptions_horizontal, "Horizontal", "O rótulo fica ao lado do valor. Aceita um dict.", width=30),
        demo(descriptions_vertical, "Vertical", '`orientation="vertical"` empilha rótulo e valor.'),
        demo(descriptions_card, "Num cartão", "Também aceita uma lista de pares.", width=30),
        props={
            "items": "Um dict ou uma lista de pares `(rótulo, valor)`.",
            "orientation": "`horizontal` (padrão) ou `vertical`.",
        },
    )


# ---------------------------------------------------------------- RelativeTime

NOW = datetime(2026, 12, 19, 14, 30)


def relative_past():
    ago = {"agora há pouco": timedelta(seconds=20), "minutos": timedelta(minutes=3), "horas": timedelta(hours=5)}
    ago |= {"dias": timedelta(days=9), "meses": timedelta(days=75)}
    with Column(gap=2):
        for label, delta in ago.items():
            with Row(gap=3):
                yield Text(label, muted=True, size="sm", width=24)
                yield RelativeTime(NOW - delta, now=NOW)


def relative_future():
    with Row(gap=3):
        yield Text("Reunião", weight="medium")
        yield RelativeTime(NOW + timedelta(hours=2), now=NOW)
        yield Text("·", muted=True)
        yield Text("Fatura", weight="medium")
        yield RelativeTime(NOW + timedelta(days=4), now=NOW)


def relative_live(s):
    with Row(gap=3):
        yield Text("Salvo")
        yield RelativeTime(s.content.saved_at)
        yield Button("Salvar agora", size="sm", variant="outline", on_click=ContentState.save)


@docs("content", "RelativeTime")
def relative_time_page(s):
    yield page(
        "RelativeTime",
        "Uma data como “há 3 min”. A data completa aparece ao passar o mouse.",
        demo(relative_past, "No passado", "`now=` fixa o “agora”, o que ajuda em testes.", width=24),
        demo(relative_future, "No futuro", "Datas à frente viram “em 2 h”.", width=30),
        demo(relative_live, "Com estado", "O texto é calculado na hora de montar; salve de novo e veja “agora”."),
        props={
            "when": "A data (`datetime`).",
            "now": "O “agora” de referência; sem ele, usa o relógio.",
        },
    )
