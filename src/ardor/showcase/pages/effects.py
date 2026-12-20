"""Efeitos, parte 1: avisos, diálogos prontos, trabalho em segundo plano e timers.

toast, confirm, prompt, choose, alert, background, every, cancel e stop_every. A parte 2 (páginas, janela e
sistema) está em `effects_sys.py`, com o sub-estado `SysState` aninhado em `EffectsState.sys`.
"""

from __future__ import annotations

import time
from datetime import datetime

from ardor import (
    Badge,
    Button,
    Card,
    Progress,
    Row,
    State,
    Text,
    alert,
    background,
    cancel,
    choose,
    confirm,
    every,
    prompt,
    stop_every,
    toast,
)
from ardor.effects import Tone

from ..kit import demo, page
from ..registry import docs
from .effects_sys import SysState

TONES: tuple[tuple[Tone, str], ...] = (
    ("default", "Padrão"),
    ("success", "Sucesso"),
    ("info", "Info"),
    ("warning", "Aviso"),
    ("destructive", "Erro"),
)
FILES = ("relatorio.pdf", "fotos.zip", "notas.txt")
FORMATS = ["PDF", "CSV", "Excel"]
JOB = "export-job"  # a chave da tarefa: `cancel(JOB)` a encontra
STEPS = 20
COUNTDOWN = 5


def crunch(steps: int):
    """Roda numa thread: cada `yield` vira progresso na tela e o `return` vira o resultado."""
    for i in range(1, steps + 1):
        time.sleep(0.15)
        yield i * 100 // steps
    return f"{steps} registros exportados"


def slow_report() -> str:
    time.sleep(3)
    return "Relatório pronto"


def broken_job() -> str:
    time.sleep(0.5)
    raise ValueError("o servidor de relatórios não respondeu")


class EffectsState(State):
    # toast, confirm, prompt, choose, alert
    toasts: int = 0
    warned: int = 0
    files: tuple[str, ...] = FILES
    answer: str = "Nenhuma resposta ainda."
    project: str = "Meu projeto"
    export_format: str = ""
    # background, cancel
    progress: int = 0
    running: bool = False
    job_status: str = "Parado."
    report_status: str = "Nenhum relatório pedido."
    reporting: bool = False
    # every, stop_every
    clock: str = "--:--:--"
    ticking: bool = False
    seconds: int = 0
    left: int = COUNTDOWN
    counting: bool = False
    sys: SysState = SysState()  # páginas, janela e sistema (effects_sys.py)

    # ---- toast
    def show_toast(self, tone: Tone) -> None:
        self.toasts += 1
        toast(f"Aviso {self.toasts}", tone=tone, description="Some sozinho em 4 segundos.")

    def show_long_toast(self) -> None:
        toast("Backup concluído", tone="success", description="Esse fica mais tempo na tela.", duration=8.0)

    # ---- confirm
    def ask_discard(self) -> None:
        confirm(
            "As alterações não salvas serão perdidas.",
            EffectsState.discard,
            on_no=EffectsState.keep,
            title="Descartar alterações?",
            yes="Descartar",
            no="Continuar editando",
            destructive=True,
        )

    def discard(self) -> None:
        self.answer = "Descartado."

    def keep(self) -> None:
        self.answer = "Você continua editando."

    def ask_remove(self, name: str) -> None:
        confirm(f"{name} vai para a lixeira.", EffectsState.remove, value=name, title="Remover arquivo?", yes="Remover")

    def remove(self, name: str) -> None:
        self.files = tuple(f for f in self.files if f != name)
        toast(f"{name} removido")

    def restore_files(self) -> None:
        self.files = FILES

    # ---- prompt
    def ask_rename(self) -> None:
        prompt("Como o projeto deve se chamar?", EffectsState.rename, title="Renomear", initial=self.project)

    def rename(self, text: str) -> None:
        self.project = text.strip() or self.project

    def ask_rename_file(self, name: str) -> None:
        prompt(
            f"Novo nome para {name}", EffectsState.renamed_file, value=name, placeholder="arquivo.txt", ok="Renomear"
        )

    def renamed_file(self, old: str, new: str) -> None:
        self.files = tuple(new.strip() or old if f == old else f for f in self.files)

    # ---- choose
    def ask_format(self) -> None:
        choose("Em que formato exportar?", FORMATS, EffectsState.picked_format, title="Exportar")

    def picked_format(self, option: str) -> None:
        self.export_format = option
        toast(f"Exportando em {option}", tone="success")

    # ---- alert
    def warn_session(self) -> None:
        self.warned += 1
        alert("Sua sessão expira em 5 minutos. Salve o que estiver fazendo.", title="Sessão quase no fim", ok="Entendi")

    # ---- background
    def start_job(self) -> None:
        self.running, self.progress = True, 0
        self.job_status = "Exportando..."
        background(
            crunch,
            STEPS,
            on_progress=EffectsState.job_progress,
            on_done=EffectsState.job_done,
            on_error=EffectsState.job_failed,
            key=JOB,
        )

    def job_progress(self, percent: int) -> None:
        self.progress = percent

    def job_done(self, result: str) -> None:
        self.running = False
        self.job_status = result
        toast("Exportação pronta", tone="success")

    def job_failed(self, error: Exception) -> None:
        self.running = False
        self.job_status = f"Falhou: {error}"

    def stop_job(self) -> None:
        cancel(JOB)
        self.running = False
        self.job_status = "Cancelado: o resultado, se chegar, é descartado."

    def start_broken(self) -> None:
        self.job_status = "Rodando a tarefa que falha..."
        background(broken_job, on_done=EffectsState.job_done, on_error=EffectsState.job_failed)

    # ---- cancel
    def ask_report(self) -> None:
        self.reporting = True
        self.report_status = "Gerando o relatório (3 s)..."
        background(slow_report, on_done=EffectsState.report_done, key="report")

    def report_done(self, result: str) -> None:
        self.reporting = False
        self.report_status = result

    def cancel_report(self) -> None:
        cancel("report")
        self.reporting = False
        self.report_status = "Cancelado antes de terminar."

    # ---- every
    def toggle_clock(self) -> None:
        self.ticking = not self.ticking
        if self.ticking:
            self.tick()
            every(1, EffectsState.tick)
        else:
            stop_every(EffectsState.tick)

    def tick(self) -> None:
        self.clock = datetime.now().strftime("%H:%M:%S")
        self.seconds += 1

    # ---- stop_every
    def start_countdown(self) -> None:
        self.left, self.counting = COUNTDOWN, True
        every(1, EffectsState.count_down)

    def count_down(self) -> None:
        self.left -= 1
        if self.left <= 0:
            stop_every(EffectsState.count_down)  # o timer se desliga sozinho ao zerar
            self.counting = False
            toast("Tempo esgotado", tone="warning")

    def stop_countdown(self) -> None:
        stop_every(EffectsState.count_down)
        self.counting = False


# ---------------------------------------------------------------- toast


def toast_tones(s):
    with Row(gap=2, wrap=True, justify="center"):
        for tone, label in TONES:
            yield Button(label, variant="outline", on_click=EffectsState.show_toast, value=tone, key=tone)
    yield Text(f"{s.effects.toasts} avisos mostrados", muted=True, size="sm")


def toast_long(s):
    yield Button("Backup", icon="database-backup", variant="outline", on_click=EffectsState.show_long_toast)


@docs("effects", "toast")
def toast_page(s):
    yield page(
        "toast",
        "Aviso temporário no canto da janela, sem travar nada. Chame de qualquer handler.",
        demo(toast_tones, "Tons", "`tone` escolhe a cor e o ícone; `description` põe uma linha de apoio."),
        demo(toast_long, "Mais tempo na tela", "`duration` está em segundos (o padrão é 4)."),
        props={
            "text": "O texto principal.",
            "tone": "`default`, `success`, `warning`, `destructive` ou `info`.",
            "description": "Linha de apoio abaixo do texto.",
            "duration": "Segundos até sumir.",
            "App(toast_position=)": "O canto dos avisos, na `App`: `bottom-right` (padrão), `bottom-center`, "
            "`bottom-left`, `top-right`, `top-center` ou `top-left`.",
        },
    )


# ---------------------------------------------------------------- confirm


def confirm_basic(s):
    yield Button("Descartar alterações", variant="outline", icon="trash-2", on_click=EffectsState.ask_discard)
    yield Text(s.effects.answer, muted=True, size="sm")


def confirm_value(s):
    for name in s.effects.files:
        with Row(gap=3, align="center", justify="between", key=name):
            yield Text(name, mono=True, size="sm")
            yield Button(
                icon="trash-2",
                size="sm",
                variant="ghost",
                on_click=EffectsState.ask_remove,
                value=name,
                tooltip="Remover",
            )
    if len(s.effects.files) < len(FILES):
        yield Button("Restaurar lista", variant="outline", size="sm", on_click=EffectsState.restore_files)


@docs("effects", "confirm")
def confirm_page(s):
    yield page(
        "confirm",
        "Pergunta de sim ou não. A resposta chama `on_yes` (ou `on_no`) como um handler comum.",
        demo(confirm_basic, "Padrão", "`on_no` é opcional; `destructive` pinta o botão de vermelho."),
        demo(confirm_value, "Uma pergunta por item", "`value=` leva o item até o handler, sem lambda.", width=18),
        props={
            "message": "O texto da pergunta.",
            "on_yes": "Handler chamado se a pessoa aceitar.",
            "value": "O que os handlers recebem.",
            "on_no": "Handler chamado se ela recusar ou fechar.",
            "title": "Título do diálogo.",
            "yes": "Texto do botão de aceitar.",
            "no": "Texto do botão de recusar.",
            "destructive": "Pinta o botão de aceitar de vermelho.",
        },
    )


# ---------------------------------------------------------------- prompt


def prompt_basic(s):
    with Row(gap=3, align="center"):
        yield Badge(s.effects.project, tone="outline")
        yield Button("Renomear", icon="pencil", variant="outline", on_click=EffectsState.ask_rename)


def prompt_value(s):
    for name in s.effects.files:
        with Row(gap=3, align="center", justify="between", key=name):
            yield Text(name, mono=True, size="sm")
            yield Button(
                icon="pencil",
                size="sm",
                variant="ghost",
                on_click=EffectsState.ask_rename_file,
                value=name,
                tooltip="Renomear",
            )


@docs("effects", "prompt")
def prompt_page(s):
    yield page(
        "prompt",
        "Pede um texto numa janela. `Cancelar` ou Esc não chamam o handler.",
        demo(prompt_basic, "Padrão", "`initial` já vem preenchido; o handler recebe o texto."),
        demo(prompt_value, "Com value", "O handler recebe `(value, texto)`.", width=18),
        props={
            "message": "O texto do pedido.",
            "on_submit": "Handler que recebe o texto digitado.",
            "value": "Se dado, o handler recebe `(value, texto)`.",
            "title": "Título do diálogo.",
            "initial": "Texto inicial do campo.",
            "placeholder": "Texto de apoio do campo vazio.",
            "ok": "Texto do botão de confirmar.",
            "cancel": "Texto do botão de cancelar.",
        },
    )


# ---------------------------------------------------------------- choose


def choose_basic(s):
    yield Button("Exportar", icon="download", variant="outline", on_click=EffectsState.ask_format)
    yield Text(f"Formato: {s.effects.export_format or 'nenhum'}", muted=True, size="sm")


@docs("effects", "choose")
def choose_page(s):
    yield page(
        "choose",
        "Pede uma opção de uma lista. O handler recebe o texto da opção; Esc cancela.",
        demo(choose_basic, "Padrão", "Cada opção é um texto; o handler recebe o escolhido."),
        props={
            "message": "O texto do pedido.",
            "options": "Lista de textos.",
            "on_pick": "Handler que recebe a opção escolhida.",
            "value": "Se dado, o handler recebe `(value, opção)`.",
            "title": "Título do diálogo.",
            "cancel": "Texto do botão de cancelar.",
        },
    )


# ---------------------------------------------------------------- alert


def alert_basic(s):
    yield Button("Ver aviso", icon="bell", variant="outline", on_click=EffectsState.warn_session)
    yield Text(f"{s.effects.warned} avisos abertos", muted=True, size="sm")


@docs("effects", "alert")
def alert_page(s):
    yield page(
        "alert",
        "Aviso que precisa de um clique para fechar. Para algo que pode sumir sozinho, use `toast`.",
        demo(alert_basic, "Padrão"),
        props={"message": "O texto do aviso.", "title": "Título do diálogo.", "ok": "Texto do botão."},
    )


# ---------------------------------------------------------------- background


def background_progress(s):
    e = s.effects
    with Row(gap=2):
        yield Button("Exportar", icon="play", variant="primary", loading=e.running, on_click=EffectsState.start_job)
        yield Button("Cancelar", variant="outline", disabled=not e.running, on_click=EffectsState.stop_job)
    yield Progress(e.progress)
    yield Text(f"{e.progress}%  ·  {e.job_status}", muted=True, size="sm")


def background_error(s):
    yield Button("Rodar tarefa que falha", icon="bug", variant="outline", on_click=EffectsState.start_broken)
    yield Text(s.effects.job_status, muted=True, size="sm")


@docs("effects", "background")
def background_page(s):
    yield page(
        "background",
        "Roda uma função numa thread, sem travar a tela. Um gerador manda o progresso; o resultado volta num handler.",
        demo(
            background_progress,
            "Com progresso",
            "Cada `yield` do gerador chega em `on_progress`; o `return` chega em `on_done`.",
            width=22,
        ),
        demo(
            background_error,
            "Com erro",
            "Uma exceção chega em `on_error`; sem ele, aparece como erro da app.",
            width=22,
        ),
        props={
            "fn": "A função a rodar na thread (ou um gerador).",
            "on_done": "Handler que recebe o resultado.",
            "on_error": "Handler que recebe a exceção.",
            "on_progress": "Handler que recebe cada valor do `yield`.",
            "key": "Nome da tarefa, para `cancel`. Reusar a chave troca a tarefa.",
        },
    )


# ---------------------------------------------------------------- every


def every_clock(s):
    e = s.effects
    with Row(gap=3, align="center"):
        yield Button(
            "Parar relógio" if e.ticking else "Ligar relógio", icon="clock", on_click=EffectsState.toggle_clock
        )
        yield Text(e.clock, mono=True, weight="medium")
    yield Text(f"{e.seconds} batidas", muted=True, size="sm")


@docs("effects", "every")
def every_page(s):
    yield page(
        "every",
        "Chama um handler a cada tantos segundos, até você parar com `stop_every`.",
        demo(every_clock, "Relógio", "Chamar `every` de novo com o mesmo handler troca o intervalo."),
        props={"seconds": "O intervalo, em segundos.", "handler": "O handler chamado a cada batida."},
    )


# ---------------------------------------------------------------- cancel


def cancel_report(s):
    e = s.effects
    with Row(gap=2):
        yield Button("Gerar relatório", icon="file-text", loading=e.reporting, on_click=EffectsState.ask_report)
        yield Button("Cancelar", variant="outline", disabled=not e.reporting, on_click=EffectsState.cancel_report)
    yield Text(e.report_status, muted=True, size="sm")


@docs("effects", "cancel")
def cancel_page(s):
    yield page(
        "cancel",
        "Cancela uma tarefa de `background`. Na fila, ela nem começa; rodando, o resultado é descartado.",
        demo(cancel_report, "Padrão", "Uma thread não morre no meio, mas `on_done` deixa de rodar.", width=22),
        props={"key": "A chave dada ao `background(..., key=...)`."},
    )


# ---------------------------------------------------------------- stop_every


def stop_countdown(s):
    e = s.effects
    with Row(gap=3, align="center"):
        yield Button("Iniciar", icon="timer", loading=e.counting, on_click=EffectsState.start_countdown)
        yield Button("Parar", variant="outline", disabled=not e.counting, on_click=EffectsState.stop_countdown)
    yield Card(Text(f"{e.left} s", mono=True, size="lg", weight="semibold"), title="Contagem regressiva")


@docs("effects", "stop_every")
def stop_every_page(s):
    yield page(
        "stop_every",
        "Para o timer de um handler. O próprio handler pode se desligar quando a conta chega ao fim.",
        demo(stop_countdown, "Contagem regressiva", "Ao zerar, `count_down` chama `stop_every` nele mesmo.", width=20),
        props={"handler": "O handler que foi passado ao `every`."},
    )
