"""Entrada: Input, TextArea, Number, InputGroup, Checkbox, RadioGroup, Switch, Select, Slider, Fieldset e Form."""

from __future__ import annotations

import re

from ardor import (
    Button,
    Checkbox,
    Column,
    Field,
    Fieldset,
    Form,
    Input,
    InputGroup,
    Kbd,
    Number,
    RadioGroup,
    Row,
    Select,
    Slider,
    State,
    Switch,
    Text,
    TextArea,
    copy,
    toast,
    unmask,
)

from ..kit import demo, page
from ..registry import docs

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
BIO_LIMIT = 120
FOODS = [
    ("Frutas", [("apple", "Maçã"), ("pear", "Pera"), ("fig", "Figo", {"disabled": True})]),
    ("Legumes", [("carrot", "Cenoura"), ("beet", "Beterraba")]),
    ("Sem grupo", [("rice", "Arroz")]),
]
CITIES = [
    ("sp", "São Paulo"),
    ("rj", "Rio de Janeiro"),
    ("bh", "Belo Horizonte"),
    ("poa", "Porto Alegre"),
    ("rec", "Recife"),
    ("for", "Fortaleza"),
    ("sal", "Salvador"),
    ("cur", "Curitiba"),
    ("bel", "Belém"),
    ("man", "Manaus"),
]


class InputsState(State):
    name: Field = Field()
    cpf: Field = Field()
    phone: Field = Field()
    plate: Field = Field()
    search: Field = Field()
    email: Field = Field()
    password: Field = Field()
    typed: Field = Field()
    city_q: Field = Field("São Paulo")
    handle: Field = Field("@ardor")
    group_typed: Field = Field()
    group_sent: int = 0
    sent: int = 0
    submitted: str = ""
    bio: Field = Field()
    notes: Field = Field()
    qty: int = 1
    price: float = 9.5
    site: Field = Field("ardor.dev")
    query: Field = Field()
    token: Field = Field("ard_live_4f9c2a")
    option_a: bool = True
    option_b: bool = False
    option_c: bool = False
    terms: bool = False
    plan: str = "pro"
    shipping: str = "standard"
    airplane: bool = False
    radio_h: str = "m"
    plan_desc: str = "pro"
    level: int = 60
    bubble_span: tuple[int, int] = (25, 75)
    vertical: int = 50
    updates: bool = True
    marketing: bool = False
    country: str | None = None
    status: str = "ok"
    food: str | None = None
    city_pick: str | None = None
    all_cities: bool = False
    volume: int = 40
    span: tuple[int, int] = (20, 70)
    temperature: float = 21.5
    street: Field = Field()
    city: Field = Field()
    zip: Field = Field()
    f_name: Field = Field()
    f_email: Field = Field()
    f_name_error: str = ""
    f_email_error: str = ""
    f_done: bool = False

    def typed_changed(self, text: str) -> None:
        self.typed = Field(text)
        self.sent += 1

    def group_changed(self, text: str) -> None:
        self.group_typed = Field(text)
        self.group_sent += 1

    def toggle_cities(self) -> None:
        self.all_cities = not self.all_cities
        if not self.all_cities and self.city_pick not in dict(CITIES[:3]):
            self.city_pick = None

    def submit_search(self) -> None:
        toast("Buscando", description=self.search.value or "tudo")

    def copy_token(self) -> None:
        copy(self.token.value)
        toast("Token copiado")

    def accept_terms(self) -> None:
        toast("Termos aceitos", tone="success")

    def set_all(self, checked: bool) -> None:
        self.option_a = self.option_b = self.option_c = checked

    def submit_form(self) -> None:
        name, email = self.f_name.value.strip(), self.f_email.value.strip()
        self.f_name_error = "" if len(name.split()) >= 2 else "Informe nome e sobrenome."
        self.f_email_error = "" if EMAIL.match(email) else "Informe um e-mail válido, como nome@email.com.br."
        self.f_done = not (self.f_name_error or self.f_email_error)
        if self.f_done:
            toast("Cadastro enviado", tone="success", description=name)

    def reset_form(self) -> None:
        self.f_name, self.f_email = Field(), Field()
        self.f_name_error = self.f_email_error = ""
        self.f_done = False


# ---------------------------------------------------------------- Input


def input_basic(s):
    yield Input(s.inputs.name, label="Nome", placeholder="Maria Souza")
    yield Text(f"Olá, {s.inputs.name.value or 'visitante'}!", muted=True, size="sm")


def input_error(s):
    email = s.inputs.email.value
    invalid = bool(email) and not EMAIL.match(email)
    yield Input(
        s.inputs.email,
        label="E-mail",
        type="email",
        placeholder="nome@email.com.br",
        description="Usamos só para o recibo.",
        error="Esse e-mail não parece certo." if invalid else None,
    )


def input_types(s):
    yield Input(s.inputs.password, label="Senha", type="password", icon="lock")
    yield Input(
        s.inputs.query, type="search", icon="search", placeholder="Buscar...", on_submit=InputsState.submit_search
    )


def input_extras(s):
    yield Input(s.inputs.city_q, label="Cidade", clearable=True, icon_right="map-pin", autocomplete="off")
    yield Text(f"Valor: {s.inputs.city_q.value or '(vazio)'}", muted=True, size="sm")


def input_readonly(s):
    yield Input(s.inputs.handle, label="Usuário", readonly=True, description="Dá para copiar, não para editar.")
    yield Input("", label="Código", max_length=6, placeholder="6 caracteres no máximo")


def input_debounce(s):
    yield Input(s.inputs.typed, label="Digite rápido", debounce=500, on_change=InputsState.typed_changed)
    yield Text(f"O Python recebeu {s.inputs.sent} envios.", muted=True, size="sm")


def input_mask(s):
    yield Input(s.inputs.cpf, label="CPF", mask="cpf", placeholder="000.000.000-00", clearable=True)
    yield Input(s.inputs.phone, label="Telefone", mask="phone", placeholder="(00) 0000-0000 ou (00) 00000-0000")
    yield Input(s.inputs.plate, label="Placa", mask="AAA-0*00", placeholder="ABC-1D23")
    yield Text(f"CPF sem pontuação: {unmask(s.inputs.cpf.value) or '(vazio)'}", muted=True, size="sm")


def input_disabled(s):
    yield Input("ardor", label="Projeto", disabled=True)


@docs("inputs", "Input")
def input_page(s):
    yield page(
        "Input",
        "Campo de texto de uma linha. `Input(s.campo)` liga a um `Field` do estado: lê e grava sozinho.",
        demo(
            input_basic, "Padrão", "`Field` é o texto editável do estado; o `Input` o acha pela identidade.", width=22
        ),
        demo(input_error, "Com descrição e erro", "O erro é calculado na view: digite um e-mail sem arroba.", width=22),
        demo(
            input_types, "Tipos e ícone", "`type` troca o teclado e o comportamento; Enter chama `on_submit`.", width=22
        ),
        demo(
            input_extras,
            "Limpar e ícone à direita",
            "O × aparece com texto e limpa o campo, mandando o vazio ao estado.",
            width=22,
        ),
        demo(input_readonly, "Somente leitura e limite", width=22),
        demo(
            input_debounce,
            "Debounce",
            "`debounce=500` espera 500 ms sem digitar; Enter ou sair do campo mandam já.",
            width=22,
        ),
        demo(
            input_mask,
            "Máscara",
            "`0` dígito, `A` letra, `*` qualquer; o resto é literal. O cursor fica no lugar ao digitar e apagar.",
            width=22,
        ),
        demo(input_disabled, "Desabilitado", width=22),
        props={
            "target": "Um `Field` do estado (ou um texto com `on_change`).",
            "label": "Rótulo acima do campo.",
            "placeholder": "Texto de apoio com o campo vazio.",
            "description": "Dica abaixo do campo.",
            "error": "Mensagem de erro; deixa o campo vermelho.",
            "type": "`text`, `password`, `email`, `search`, `url`, `tel` ou `number`.",
            "on_change": "Handler que recebe o texto; no lugar da gravação automática.",
            "on_submit": "Handler chamado com Enter.",
            "icon": "Ícone Lucide dentro do campo.",
            "icon_right": "Ícone Lucide à direita.",
            "clearable": "Mostra um × que limpa o campo.",
            "readonly": "Campo só de leitura: copia, não edita.",
            "max_length": "Máximo de caracteres.",
            "autocomplete": "Dica do navegador (`email`, `off`...).",
            "mask": (
                '`"000.000.000-00"` (`0` dígito, `A` letra, `*` qualquer) ou `"cpf"`, `"cnpj"`, '
                '`"phone"` (fixo ou celular), `"cpf_cnpj"`, `"cep"`, `"date"`. Uma tupla de máscaras, da menor '
                "para a maior, vale a primeira em que o texto cabe. `unmask(texto)` tira a pontuação."
            ),
            "debounce": "Milissegundos de espera antes de mandar o texto ao Python.",
            "disabled": "Desliga o campo.",
        },
    )


# ---------------------------------------------------------------- TextArea


def textarea_basic(s):
    yield TextArea(s.inputs.notes, label="Anotações", placeholder="Escreva aqui...", rows=4)
    words = len(s.inputs.notes.value.split())
    yield Text(f"{words} palavras, {len(s.inputs.notes.value)} caracteres", muted=True, size="sm")


def textarea_limit(s):
    size = len(s.inputs.bio.value)
    yield TextArea(
        s.inputs.bio,
        label="Bio",
        description=f"{size} de {BIO_LIMIT} caracteres",
        error="Passou do limite." if size > BIO_LIMIT else None,
        rows=3,
    )


def textarea_grow(s):
    yield TextArea(
        "Esta caixa cresce com o texto. Escreva mais linhas.", label="Cresce sozinha", auto_grow=True, rows=2
    )


def textarea_disabled(s):
    yield TextArea("Somente leitura por enquanto.", label="Comentário", disabled=True, rows=2)


@docs("inputs", "TextArea")
def textarea(s):
    yield page(
        "TextArea",
        "Texto de várias linhas. Funciona como o `Input`, com `rows` e `auto_grow`.",
        demo(textarea_basic, "Padrão", width=26),
        demo(textarea_limit, "Contador e erro", "Conte os caracteres na view e mostre em `description`.", width=26),
        demo(textarea_grow, "Cresce com o texto", width=26),
        demo(textarea_disabled, "Desabilitado", width=26),
        props={
            "target": "Um `Field` do estado.",
            "label": "Rótulo acima do campo.",
            "placeholder": "Texto de apoio.",
            "description": "Dica abaixo do campo.",
            "error": "Mensagem de erro.",
            "rows": "Linhas visíveis.",
            "auto_grow": "Cresce junto com o texto.",
            "debounce": "Milissegundos de espera antes de mandar o texto.",
            "disabled": "Desliga o campo.",
        },
    )


# ---------------------------------------------------------------- Number


def number_basic(s):
    yield Number(InputsState.qty, min=1, max=10, label="Quantidade")
    yield Text(f"Total: R$ {s.inputs.qty * 29:.2f}".replace(".", ","), muted=True, size="sm")


def number_step(s):
    yield Number(InputsState.price, min=0, step=0.5, label="Preço (R$)", description="Passo de meio real.")


def number_disabled(s):
    yield Number(3, label="Vagas", disabled=True)


@docs("inputs", "Number")
def number(s):
    yield page(
        "Number",
        "Número com mínimo, máximo e passo. Um passo inteiro devolve `int`, um fracionário devolve `float`.",
        demo(number_basic, "Padrão", "O valor fora de `min` e `max` é recusado antes de chegar ao estado.", width=18),
        demo(number_step, "Passo fracionário", width=18),
        demo(number_disabled, "Desabilitado", width=18),
        props={
            "target": "Um campo numérico do estado.",
            "min": "Menor valor aceito.",
            "max": "Maior valor aceito.",
            "step": "Passo das setas; inteiro devolve `int`.",
            "label": "Rótulo acima do campo.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "disabled": "Desliga o campo.",
        },
    )


# ---------------------------------------------------------------- InputGroup


def group_url(s):
    yield InputGroup(s.inputs.site, start="https://", label="Endereço do site")
    yield Text(f"https://{s.inputs.site.value}", muted=True, size="sm", truncate=True)


def group_search(s):
    yield InputGroup(s.inputs.query, icon="search", placeholder="Buscar...", end=Kbd("/"))


def group_copy(s):
    yield InputGroup(
        s.inputs.token,
        label="Chave de API",
        end=Button("Copiar", variant="ghost", size="sm", icon="copy", on_click=InputsState.copy_token),
    )


def group_debounce(s):
    yield InputGroup(
        s.inputs.group_typed,
        icon="search",
        placeholder="Digite rápido",
        debounce=500,
        on_change=InputsState.group_changed,
    )
    yield Text(f"O Python recebeu {s.inputs.group_sent} envios.", muted=True, size="sm")


def group_disabled(s):
    yield InputGroup("ardor", icon="user", end="@ardor.dev", disabled=True)


@docs("inputs", "InputGroup")
def input_group(s):
    yield page(
        "InputGroup",
        "Campo com ícone, texto, botão ou tecla dentro da mesma borda. O foco destaca o grupo inteiro.",
        demo(group_url, "Prefixo", "`start` aceita texto ou um nó.", width=24),
        demo(group_search, "Ícone e atalho", width=24),
        demo(group_copy, "Com botão", "`end` aceita `Button`, `Kbd`, `Icon` ou `Spinner`.", width=24),
        demo(group_debounce, "Debounce", "Igual ao `Input`: espera 500 ms sem digitar.", width=24),
        demo(group_disabled, "Desabilitado", width=24),
        also=("Kbd",),
        props={
            "target": "Um `Field` do estado.",
            "start": "Texto, nó ou lista de nós no começo.",
            "end": "Texto, nó ou lista de nós no fim.",
            "icon": "Ícone Lucide no começo.",
            "label": "Rótulo acima do campo.",
            "placeholder": "Texto de apoio.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "type": "O mesmo do `Input`.",
            "on_submit": "Handler chamado com Enter.",
            "debounce": "Milissegundos de espera antes de mandar o texto.",
            "disabled": "Desliga o campo.",
        },
    )


# ---------------------------------------------------------------- Checkbox


def check_basic(s):
    yield Checkbox(InputsState.terms, "Aceito os termos de uso")
    yield Button("Continuar", disabled=not s.inputs.terms, on_click=InputsState.accept_terms)


def check_description(s):
    yield Checkbox(InputsState.updates, "Receber novidades", description="Um e-mail por mês, no máximo.")


def check_all(s):
    i = s.inputs
    marked = sum((i.option_a, i.option_b, i.option_c))
    with Column(gap=2, align="start"):
        yield Checkbox(marked == 3, "Marcar todos", indeterminate=0 < marked < 3, on_change=InputsState.set_all)
        with Column(gap=2, pad=0, css={"padding-left": "1.5rem"}):
            yield Checkbox(InputsState.option_a, "Notificações")
            yield Checkbox(InputsState.option_b, "Lembretes")
            yield Checkbox(InputsState.option_c, "Resumo semanal")


def check_disabled(s):
    with Column(gap=2):
        yield Checkbox(False, "Indisponível", disabled=True)
        yield Checkbox(True, "Sempre ligado", disabled=True)


@docs("inputs", "Checkbox")
def checkbox(s):
    yield page(
        "Checkbox",
        "Caixa de marcar nativa, com rótulo, descrição e o estado misto.",
        demo(check_basic, "Padrão"),
        demo(check_description, "Com descrição"),
        demo(check_all, "Estado misto", "`indeterminate` marca o pai quando só alguns filhos estão ligados."),
        demo(check_disabled, "Desabilitado"),
        props={
            "target": "Um campo booleano do estado.",
            "label": "O texto ao lado da caixa.",
            "indeterminate": "Mostra o traço do estado misto.",
            "description": "Texto de apoio embaixo do rótulo.",
            "on_change": "Handler que recebe o valor; no lugar da gravação automática.",
            "disabled": "Desliga a caixa.",
        },
    )


# ---------------------------------------------------------------- RadioGroup


def radio_basic(s):
    yield RadioGroup(
        InputsState.plan,
        [("free", "Grátis"), ("pro", "Pro"), ("team", "Equipe")],
        label="Plano",
    )
    yield Text(f"Plano escolhido: {s.inputs.plan}", muted=True, size="sm")


def radio_description(s):
    yield RadioGroup(
        InputsState.shipping,
        [("standard", "Padrão (5 dias)"), ("express", "Expresso (2 dias)")],
        label="Entrega",
        description="O prazo conta a partir do pagamento.",
    )


def radio_horizontal(s):
    yield RadioGroup(
        InputsState.radio_h, [("p", "P"), ("m", "M"), ("g", "G")], label="Tamanho", orientation="horizontal"
    )


def radio_options_desc(s):
    yield RadioGroup(
        InputsState.plan_desc,
        [
            ("free", "Grátis", "Para testar, com limites."),
            ("pro", "Pro", "Para quem usa todo dia."),
            ("team", "Equipe", "Várias pessoas, uma conta."),
        ],
        label="Plano",
    )


def radio_disabled(s):
    yield RadioGroup("a", [("a", "Opção A"), ("b", "Opção B")], disabled=True)


@docs("inputs", "RadioGroup")
def radio_group(s):
    yield page(
        "RadioGroup",
        "Uma opção entre poucas, com as setas do teclado.",
        demo(radio_basic, "Padrão"),
        demo(radio_description, "Com descrição"),
        demo(radio_horizontal, "Horizontal", '`orientation="horizontal"` põe as opções lado a lado.'),
        demo(radio_options_desc, "Descrição por opção", "O terceiro item da opção é a descrição."),
        demo(radio_disabled, "Desabilitado"),
        props={
            "target": "O campo com o valor escolhido.",
            "options": "Lista de `(valor, rótulo)` ou `(valor, rótulo, descrição)`.",
            "orientation": "`vertical` (padrão) ou `horizontal`.",
            "label": "Nome do grupo.",
            "description": "Texto de apoio.",
            "on_change": "Handler que recebe o valor; no lugar da gravação automática.",
            "disabled": "Desliga o grupo.",
        },
    )


# ---------------------------------------------------------------- Switch


def switch_basic(s):
    yield Switch(InputsState.airplane, "Modo avião")
    yield Text("Sem rede." if s.inputs.airplane else "Conectado.", muted=True, size="sm")


def switch_settings(s):
    with Column(gap=4):
        yield Switch(InputsState.updates, "Atualizações", description="Instala sozinha, de madrugada com `cron`.")
        yield Switch(InputsState.marketing, "Ofertas", description="Promoções e novidades por e-mail.")


def switch_icon_only(s):
    with Row(gap=3):
        yield Switch(InputsState.updates, aria_label="Atualizações")
        yield Switch(InputsState.marketing, aria_label="Ofertas")
        yield Text("Atualizações e ofertas, sem texto ao lado.", muted=True, size="sm")


def switch_disabled(s):
    with Column(gap=3):
        yield Switch(False, "Indisponível", disabled=True)
        yield Switch(True, "Obrigatório", disabled=True)


@docs("inputs", "Switch")
def switch(s):
    yield page(
        "Switch",
        "Liga e desliga. Com `description`, vira a linha de ajuste: texto à esquerda, chave à direita.",
        demo(switch_basic, "Padrão"),
        demo(switch_settings, "Linha de ajuste", width=26),
        demo(switch_icon_only, "Só a chave", "Sem texto visível (listas estreitas): `aria_label` dá o nome."),
        demo(switch_disabled, "Desabilitado"),
        props={
            "target": "Um campo booleano do estado.",
            "label": "O texto ao lado da chave.",
            "aria_label": "Nome para o leitor de tela quando não há `label` visível.",
            "description": "Texto de apoio, com `código`, **negrito**, *itálico* e links; vira a linha de ajuste.",
            "on_change": "Handler que recebe o valor; no lugar da gravação automática.",
            "disabled": "Desliga a chave.",
        },
    )


# ---------------------------------------------------------------- Select


def select_basic(s):
    yield Select(
        InputsState.country,
        [("br", "Brasil"), ("pt", "Portugal"), ("ar", "Argentina"), ("cl", "Chile")],
        label="País",
        placeholder="Escolha um país",
    )
    yield Text(f"País: {s.inputs.country or 'nenhum'}", muted=True, size="sm")


def select_dots(s):
    yield Select(
        InputsState.status,
        [
            ("ok", "Operacional", "dot:success"),
            ("slow", "Lento", "dot:warning"),
            ("down", "Fora do ar", "dot:destructive"),
        ],
        label="Status",
    )


def select_groups(s):
    yield Select(InputsState.food, FOODS, label="Comida", placeholder="Escolha um prato")
    yield Text("Figo está desabilitado.", muted=True, size="sm")


def select_small(s):
    yield Select(InputsState.status, [("ok", "Operacional"), ("slow", "Lento")], label="Status", size="sm")


def select_dynamic(s):
    cities = CITIES if s.inputs.all_cities else CITIES[:3]
    yield Select(InputsState.city_pick, cities, label="Cidade", placeholder="Escolha", max_height="8rem")
    yield Button(
        "Só 3 cidades" if s.inputs.all_cities else "Mostrar todas",
        variant="outline",
        size="sm",
        on_click=InputsState.toggle_cities,
    )


def select_error(s):
    yield Select(None, [("a", "Opção A")], label="Categoria", placeholder="Escolha", error="Escolha uma categoria.")


def select_disabled(s):
    yield Select("br", [("br", "Brasil")], label="País", disabled=True)


@docs("inputs", "Select")
def select(s):
    yield page(
        "Select",
        "Lista suspensa com teclado e leitor de tela. O terceiro item de uma opção é um ícone ou `dot:<tom>`.",
        demo(select_basic, "Padrão", width=20),
        demo(select_dots, "Com bolinha de estado", width=20),
        demo(select_groups, "Grupos e opção desabilitada", '`("Grupo", [opções])` e `{"disabled": True}`.', width=20),
        demo(select_small, "Tamanho pequeno", width=20),
        demo(
            select_dynamic,
            "Opções que mudam",
            "A lista aberta acompanha o Python; `max_height` faz ela rolar.",
            width=20,
        ),
        demo(select_error, "Com erro", width=20),
        demo(select_disabled, "Desabilitado", width=20),
        props={
            "target": "O campo com o valor escolhido.",
            "options": 'Lista de `(valor, rótulo)`, com ícone no terceiro item e `{"disabled": True}` no último; '
            '`("Grupo", [opções])` agrupa.',
            "placeholder": "Texto com nada escolhido.",
            "label": "Rótulo acima.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "size": '`"md"` (padrão) ou `"sm"`.',
            "max_height": "Altura máxima da lista (CSS, como `12rem`); passando disso, rola.",
            "on_change": "Handler que recebe o valor; no lugar da gravação automática.",
            "disabled": "Desliga o seletor.",
        },
    )


# ---------------------------------------------------------------- Slider


def slider_basic(s):
    yield Slider(InputsState.volume, label="Volume", description=f"{s.inputs.volume}%")


def slider_range(s):
    low, high = s.inputs.span
    yield Slider(InputsState.span, label="Faixa", description=f"De {low} a {high}")


def slider_step(s):
    yield Slider(
        InputsState.temperature, min=16, max=30, step=0.5, label="Temperatura", description=f"{s.inputs.temperature} °C"
    )


def slider_bubble(s):
    yield Slider(InputsState.level, label="Nível", show_value=True)
    yield Slider(InputsState.bubble_span, label="Faixa", show_value=True)


def slider_vertical(s):
    yield Slider(InputsState.vertical, label="Vertical", orientation="vertical", show_value=True)


def slider_disabled(s):
    yield Slider(30, label="Bloqueado", disabled=True)


@docs("inputs", "Slider")
def slider(s):
    yield page(
        "Slider",
        "Deslizante nativo. Um valor ou uma faixa: com uma tupla `(baixo, alto)` aparecem dois cursores.",
        demo(slider_basic, "Padrão", width=22),
        demo(slider_range, "Faixa", width=22),
        demo(slider_step, "Passo fracionário", width=22),
        demo(slider_bubble, "Valor sobre o cursor", "Arraste ou foque: o valor aparece numa bolha.", width=22),
        demo(slider_vertical, "Vertical", "O mínimo fica embaixo.", width=22),
        demo(slider_disabled, "Desabilitado", width=22),
        props={
            "target": "O campo com o número, ou a tupla da faixa.",
            "min": "Menor valor.",
            "max": "Maior valor.",
            "step": "Passo; inteiro devolve `int`.",
            "label": "Rótulo acima.",
            "description": "Texto de apoio.",
            "show_value": "Mostra o valor numa bolha sobre o cursor, ao arrastar ou focar.",
            "orientation": "`horizontal` (padrão) ou `vertical`.",
            "on_change": "Handler que recebe o valor a cada movimento.",
            "disabled": "Desliga o slider.",
        },
    )


# ---------------------------------------------------------------- Fieldset


def fieldset_basic(s):
    with Fieldset(legend="Endereço", description="Onde entregamos o pedido."):
        yield Input(s.inputs.street, label="Rua", placeholder="Rua das Flores, 100")
        with Row(gap=3):
            yield Input(s.inputs.city, label="Cidade", placeholder="Curitiba")
            yield Input(s.inputs.zip, label="CEP", placeholder="80000-000")
    parts = (s.inputs.street.value, s.inputs.city.value, s.inputs.zip.value)
    yield Text(", ".join(p for p in parts if p) or "Endereço vazio", muted=True, size="sm")


def fieldset_disabled(s):
    with Fieldset(legend="Cobrança", description="Desligada: os filhos herdam.", disabled=True):
        yield Input("", label="Cartão", placeholder="0000 0000 0000 0000")
        yield Checkbox(False, "Salvar para depois")


def fieldset_check(s):
    with Fieldset(legend="Preferências"):
        yield Checkbox(InputsState.updates, "Receber novidades")
        yield Switch(InputsState.airplane, "Modo avião")


@docs("inputs", "Fieldset")
def fieldset(s):
    yield page(
        "Fieldset",
        "Grupo de campos com legenda e descrição. É um `<fieldset>` de verdade: `disabled` desliga os filhos.",
        demo(fieldset_basic, "Padrão", width=30),
        demo(fieldset_disabled, "Desabilitado", width=30),
        demo(fieldset_check, "Outros controles", "Qualquer controle serve de filho."),
        props={
            "legend": "O título do grupo.",
            "description": "Texto de apoio embaixo da legenda.",
            "disabled": "Desliga todos os controles de dentro.",
        },
    )


# ---------------------------------------------------------------- Form


def form_signup(s):
    i = s.inputs
    if i.f_done:
        yield Text(f"Pronto, {i.f_name.value}. Enviamos o recibo para {i.f_email.value}.")
        yield Button("Cadastrar outra pessoa", variant="outline", on_click=InputsState.reset_form)
        return
    with Form(on_submit=InputsState.submit_form):
        yield Input(i.f_name, label="Nome completo", placeholder="Maria Souza", error=i.f_name_error or None)
        yield Input(
            i.f_email, label="E-mail", type="email", placeholder="nome@email.com.br", error=i.f_email_error or None
        )
        with Row(justify="end"):
            yield Button("Cadastrar", icon="user-plus", submit=True)


@docs("inputs", "Form")
def form(s):
    yield page(
        "Form",
        "Um `<form>`: Enter num campo ou `Button(submit=True)` manda `on_submit`, sem recarregar a página.",
        demo(
            form_signup, "Cadastro com validação", "O handler valida no Python e escreve os erros no estado.", width=24
        ),
        props={
            "on_submit": "Handler chamado ao enviar (Enter ou botão `submit`).",
        },
    )
