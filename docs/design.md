# Lib de UI desktop leve com visual shadcn: desenho

Desenho original, de antes do código. A biblioteca já existe: o estado atual, o que falta e as decisões que
mudaram estão no [README](../README.md#estado-do-projeto). Este texto fica como registro do porquê.

O que foi **medido** veio de protótipos (`prototypes/ui-lib/`) que não entraram neste repositório; os links
para eles foram tirados. O que vem de documentação tem link. O que é palpite está marcado como **SUPOSIÇÃO**.

Nome: `ardor` (livre no PyPI em 2026-12-18). O nome provisório era `leve`, que já existe no PyPI (uma lib de
busca de texto).

**Mapa:** 0 resumo · 1 o que já existe · 2 API · 3 t-strings · 4 HTML/CSS/JS do usuário · 5 protocolo ·
6 estado, erros e async · 7 estrutura e MVP · 8 frontend e motores web · 9 modos (nativo, navegador, celular)
· 10 qualidade · 11 o que não fazer · 12 fases · 13 riscos e métricas · apêndice A: os três estilos ·
apêndice B: catálogo completo.

## 0. Resumo das decisões propostas

| # | Decisão | Por quê |
|---|---|---|
| 1 | Transporte da V1: `js_api` (JS → Python) e `evaluate_js` (Python → JS), sem servidor e sem porta | Medido no spike: clique → patch na tela em **8,9 ms p50 / 10,4 ms p95** |
| 2 | Estado e lógica só no Python, no estilo **C + B** (seção 2): uma classe `State` congelada, handlers como métodos que gravam num rascunho, `view` que faz `yield`. O `State` substitui o `reactive` | `if`/`for` na view funcionam sem `refreshable`/`cond`/`foreach`; mutação escondida dá erro; dá para testar sem janela |
| 3 | A view roda inteira a cada mudança; o Python compara com a anterior (por chave) e manda só os patches | Medido: **0,6 ms** para ~300 nós, 7 ms para ~3000. `lazy()` corta subárvores que não mudaram |
| 4 | Renderizador em **JS puro**, compilado e empacotado na lib. Sem Preact e sem Solid no núcleo | O Python já fez o diff: um VDOM ou sinais no JS refariam o mesmo trabalho. Spike: 14 KB sem gzip, contra 142 KB gzip da V4 |
| 5 | Componentes complexos sobre o que o navegador já tem (`<dialog>`, `popover`) + Zag.js vanilla (comportamento acessível) + Floating UI (posição) | Radix e Base UI só rodam em parte no `preact/compat`; ver a seção 8 |
| 6 | Tema = variáveis CSS com os nomes do shadcn (`--primary`, `--radius`...), geradas do `theme=` no Python | Componentes e CSS do usuário leem as mesmas variáveis |
| 7 | HTML próprio com t-strings (PEP 750), com escape automático conforme o lugar | Protótipo passou: texto, atributo, `on*=` e URL |
| 8 | Tabelas grandes ficam fora da árvore: o JS pede fatias ao Python | Medido: 50 mil linhas, fatia em **3,1 ms p50**, ~130 nós no DOM |
| 9 | Nomes como classes: `Button`, `Column`, `Card`. O tuitela não muda (continua com `Col`) | um jeito só de escrever; mesma família de nomes do tuitela |
| 10 | Efeitos como funções soltas: `toast()`, `confirm()`, `background()`, sem `self` nem `return` | funcionam igual num método do `State` ou numa função comum |
| 11 | Booleanos: `not` num botão ou atalho; o valor recebido num `Switch`/`Checkbox`; `Switch(Dash.dark)` liga sozinho | evita o estado ficar ao contrário da tela com cliques repetidos |
| 12 | Erro num handler descarta o rascunho: o estado fica intacto | vem de graça do rascunho (seção 6) |
| 13 | Handlers `async def` são aceitos | chamadas de rede e banco sem travar a tela (seção 6) |
| 14 | Modos: nativo sem porta (padrão), navegador por WebSocket local, celular por WebView + WebSocket dentro do app | mesmo protocolo JSON; só o transporte muda (seção 9) |
| 15 | Desktop: menu nativo, controle da janela e diálogos de arquivo vêm do pywebview; bandeja e notificação ficam para depois | o pywebview 6.2.1 tem os primeiros e não tem os últimos |

## 1. O que já existe (pesquisado em 2026-12-16)

| | NiceGUI 4.2 | Reflex 0.12 | Flet 1.1 |
|---|---|---|---|
| Desenho | Vue + Quasar | React + Radix, compilado | Flutter |
| Transporte | FastAPI + socket.io; `native=True` usa pywebview, **mas mantém servidor em porta 8000–8999** | FastAPI (8000) + app React (3000), WebSocket | WebSocket para o cliente Flutter |
| Estado | objetos + bindings (relidos a cada 0,1 s) e `@ui.refreshable` | `class State(rx.State)`, só vars "sujas" vão ao cliente | imperativo (`page.add`, `update`) ou declarativo (`@ft.component`, `use_state`) |
| `if`/`for` reativo | precisa `refreshable` | precisa `rx.cond` / `rx.foreach` (a view vira expressão JS) | modo declarativo resolve |
| HTML próprio | `ui.html` (DOMPurify), `ui.element`, `add_head_html`, `add_css` | embrulhar componente React/npm | não tem; `WebView` não funciona em Windows/Linux |
| Tabela grande | QTable / AG Grid, virtualização **não documentada** | Grid.js, sem virtualização documentada | `DataTable` virtualiza (linhas de altura fixa) |
| Celular | só web | só web | sim |

Fontes: [NiceGUI deploy/native](https://nicegui.io/documentation/section_configuration_deployment),
[NiceGUI llms.txt](https://nicegui.io/llms.txt), [NiceGUI table](https://nicegui.io/documentation/table),
[Reflex how it works](https://reflex.dev/docs/advanced-onboarding/how-reflex-works.md),
[Reflex state](https://reflex.dev/docs/state/overview.md),
[Reflex data table](https://reflex.dev/docs/library/tables-and-data-grids/data-table.md),
[Flet declarativo](https://flet.dev/docs/cookbook/declarative-vs-imperative),
[Flet DataTable](https://flet.dev/docs/controls/datatable), [Flet WebView](https://flet.dev/docs/controls/webview).

**O espaço da `ardor`:** visual shadcn, **nenhuma porta aberta**, Python puro na API e diff no Python.
Nenhum dos três junta esses quatro pontos.

O que pegar de cada um:
- **NiceGUI**: `with` para aninhar, `ui.html`/`ui.element` como saída de emergência, `js_handler` (handler que
  roda só no JS, sem ida ao Python) para hover e animação.
- **Reflex**: estado numa classe com propriedades calculadas, e só mandar o que mudou.
- **Flet**: virtualização de tabela com linhas de altura fixa, componentes com estado próprio (`@ft.component`).
- **tuitela**: `Model` imutável, `.set()`, callbacks nomeados com `value=` em vez de lambdas, widgets que recebem
  o estado direto (`Input(m.name)`) e se ligam sozinhos, `lazy()` para não refazer o que não mudou, um `Tester`
  que roda o app inteiro sem tela.

## 2. A API: State + view (estilo C + B)

Comparamos três estilos com o mesmo dashboard; o código completo de cada um está no
[apêndice A](#apêndice-a-os-três-estilos-com-o-mesmo-dashboard).

| Estilo | Inspiração | Estado | `if`/`for` na view atualizam a tela? | Resultado |
|---|---|---|---|---|
| A. `with` + `reactive()` | NiceGUI | valores soltos, cada um embrulhado | não, precisa de `refreshable` | descartado |
| B. classe mutável + view | Reflex, Flet declarativo | uma classe; a lib espia cada atribuição | sim (aqui a view não é compilada para JS) | a ergonomia foi aproveitada |
| C. `Model` imutável + funções | tuitela | um valor só, `.set()` | sim | é a base |

A base é o C porque a estrutura da tela também é reativa sem mecanismo extra. O custo foi medido em
`diff_bench.py`: refazer a view inteira e comparar leva 0,04 ms (13 nós),
**0,60 ms (313 nós)** e 7,2 ms (3013 nós). Cabe num quadro (16 ms) com folga até uns mil nós; tabelas e listas
grandes não entram na árvore (seção 5), e `lazy(card, host)` reaproveita subárvores.

**O `State` substitui o `reactive`.** No estilo A, cada valor que muda é embrulhado à parte
(`reactive(...)`) e a tela assina cada um. Aqui não existe `reactive`: o estado inteiro é **um objeto só**, a
view lê os campos dele, e a lib descobre o que mudou depois de cada handler, sem nada marcado.

```python
from ardor import App, Button, Card, Field, IconButton, Input, State, Switch, Table, Text


class Dash(State):  # campos como num dataclass; o objeto é congelado
    hosts: tuple[Host, ...] = ()
    query: Field = Field()
    name: Field = Field()
    dark: bool = True

    @property  # calculado: o @ui.computed do B vira property comum
    def visible(self) -> tuple[Host, ...]:
        return tuple(h for h in self.hosts if self.query.value in h.name)

    def add(self):  # handler como método, igual ao B
        if self.name.value.strip():
            self.hosts += (Host(self.name.value.strip()),)
            self.name = Field()

    def remove(self, host_id: int):  # contexto chega por value=, sem lambda
        self.hosts = tuple(h for h in self.hosts if h.id != host_id)

    def toggle_dark(self):  # evento sem valor (botão, atalho): inverte
        self.dark = not self.dark


def view(s: Dash):  # view do C: yield, with, if/for normais
    with Card(title="Novo servidor"):
        yield Input(s.name, placeholder="srv-01", on_submit=Dash.add)  # liga sozinho ao Field
        yield Button("Adicionar", on_click=Dash.add, variant="primary")
    yield Switch(Dash.dark, "Escuro")  # liga sozinho ao campo: sem handler
    yield IconButton("moon", on_click=Dash.toggle_dark)  # mesmo campo, por um botão
    yield Input(s.query, placeholder="Filtrar")
    if not s.visible:
        yield Text("Nenhum servidor", muted=True)
    for h in s.visible[:5]:
        yield Button("Remover", on_click=Dash.remove, value=h.id, variant="ghost")
    yield Table(s.visible, columns=COLUMNS)


App(Dash(hosts=load_hosts()), view, theme="dark").run()
```

**Como funciona por baixo:**
1. Cada evento chama o método num **rascunho**: uma cópia em que atribuir é permitido. Ao terminar, a lib
   congela o rascunho como o novo estado (a ideia do Immer, do JS).
2. Fora de um handler, `s.dark = ...` dá erro. Os campos são tuplas, então `self.hosts.append(...)` falha na
   hora, em vez de passar quieto como no Reflex.
3. A view roda de novo, o diff compara a árvore nova com a anterior, e só os patches vão para a tela.
4. Teste sem janela: o estado antigo não muda, então dá para comparar antes e depois. Um esboço:
   `s2 = Dash().apply(Dash.add)`. **SUPOSIÇÃO**: o nome `apply` ainda está em aberto.
5. Quem preferir pode escrever como no tuitela: um handler pode devolver `self.set(...)` em vez de atribuir.
   Os dois jeitos dão no mesmo estado.

**Booleanos: inverter ou receber o valor?**

| Quem dispara | Como escrever | Por quê |
|---|---|---|
| botão, ícone ou atalho (`ctrl+d`) | `toggle_dark`, com `self.dark = not self.dark` | o evento não traz valor, só "aconteceu" |
| `Switch`, `Checkbox` | `Switch(Dash.dark, ...)`, ou um handler que **recebe** o valor: `def set_dark(self, dark): self.dark = dark` | o controle diz o valor novo. Com dois cliques rápidos, cada evento diz "liga" ou "desliga" e o estado termina igual à tela. Com `not`, um evento repetido deixa o estado ao contrário do que o switch mostra |

**Ligação pelo campo da classe** (`Switch(Dash.dark)`):
- O tuitela acha o estado de um widget pela identidade do objeto (`Input(m.name)` acha o `Field`). Com `bool`,
  `int` e `str` isso não funciona, porque todo `True` é o mesmo objeto. Por isso, lá, `Switch`, `Slider` e
  `Tabs` precisam de `on_change`.
- Aqui, `Dash.dark` na **classe** é o descritor do campo. Ele diz à lib onde ler (`s.dark`) e onde gravar, e o
  caso simples dispensa o handler.
- Um `on_change=` continua possível quando é preciso fazer mais que gravar (salvar, validar).
- **SUPOSIÇÃO**: não foi prototipado. Falta ver como fica com sub-estados (`Dash.settings.dark`) e com
  listas.

**Regras herdadas do tuitela:**
- Sem lambdas. O contexto vai por `value=`, como em `Button(..., on_click=Dash.remove, value=h.id)`, que
  chama `remove(self, h.id)`. Para mais de um valor, `functools.partial` com argumentos nomeados.
- Os handlers são métodos com nome; o atalho mostrado no rodapé usa a primeira linha da docstring.

**Decidido:**
- **Nomes:** classes, como no tuitela: `Button`, `Card`, `Switch`.
- **Efeitos:** funções soltas, chamadas de dentro de qualquer handler: `toast("Salvo")`, `confirm(...)`,
  `background(...)`. Funcionam igual num método do `State` ou numa função comum, e não há `self.` nem `return`.
  É o `notify` do Textual, sem precisar do `self`.

```python
from ardor import background, confirm, toast


class Dash(State):
    def save(self):
        self.saved = self.draft
        toast("Salvo", tone="success")

    def delete(self, host_id: int):
        confirm("Apagar o servidor?", on_yes=Dash.really_delete, value=host_id)

    def really_delete(self, host_id: int):
        self.hosts = tuple(h for h in self.hosts if h.id != host_id)

    def check_all(self):
        self.checking = True
        background(check_hosts, self.hosts, on_done=Dash.checked)  # roda em thread; o resultado volta como evento

    def checked(self, results: tuple[Result, ...]):
        self.results, self.checking = results, False
```

Como funciona:
- Durante um handler, a lib guarda numa `contextvars.ContextVar` o evento em andamento. `toast()` põe o aviso
  na fila desse evento, e ele sai no mesmo lote de patches.
- Chamado fora de um handler (numa thread solta), dá erro com uma mensagem clara. Para trabalho em segundo
  plano existe o `background()`, que devolve o resultado como um novo evento.
- **SUPOSIÇÃO**: ainda não foi prototipado.

## 3. HTML próprio com t-strings (PEP 750)

A t-string do Python 3.14 não vira `str`: vira um `Template`, com as partes fixas (`.strings`) separadas dos
valores (`.interpolations`). Conferido no 3.14.10. Cada `Interpolation` tem `value`, `expression`, `conversion`
e `format_spec`. A parte fixa foi escrita no código e é confiável; o que vem de `{...}` é dado e é escapado
conforme o lugar onde cai.

Protótipo: `tstring_html.py` (com autoverificação, passou).

```python
from ardor import Html


def host_card(h: Host, on_remove):
    tone = "success" if h.online else "destructive"
    return Html(t"""
      <div class={["card", tone]} title={h.name}>
        <strong>{h.name}</strong> <span>{h.latency_ms:.0f} ms</span>
        <button onclick={on_remove}>Remover</button>
      </div>""")
```

| Onde o valor cai | O que acontece |
|---|---|
| texto entre tags | `html.escape`: `<script>` vira texto |
| valor de atributo | entre aspas e escapado; `True`/`False`/`None` ligam ou desligam o atributo; lista em `class`, dict em `style` |
| `on*=` | aceita **só uma função Python**. Vira `data-on-click="h1"`, e o clique chega como `event(id, "h1")`. Texto é recusado (seria JS injetado) |
| `href`/`src` | recusa `javascript:` e `data:` (exceto imagem) |
| t-string dentro de t-string, ou uma lista delas | é estrutura confiável e entra sem escapar |
| `raw("...")` | a única forma de pular o escape, fácil de achar num code review |

O nó `Html` é trocado inteiro quando muda (via `innerHTML`). Serve para pedaços pequenos; uma parte grande e
dinâmica deve virar componente.

Limite: o escape decide pelo texto antes da `{}`, e não entende `<script>` nem `<style>` com valores dentro.
**SUPOSIÇÃO**: recusar interpolação nesses dois resolve o caso comum, mas isso falta testar.

## 4. HTML, CSS e JS do usuário sem quebrar o tema

**No app inteiro:**

```python
App(
    Dash(),
    view,
    theme={"primary": "oklch(0.6 0.2 260)", "radius": "0.5rem"},  # vira --primary e --radius
    css=["styles/app.css", ":root { --sidebar-width: 18rem }"],  # caminho = arquivo; senão é CSS inline
    js=["js/plausible-local.js"],
    head=t"<meta name=description content={DESC}>",
)
```

**Por componente:**
- `Element("div", classes="...", style={...}, children...)` é a saída genérica.
- `Html(t"...")` é a seção 3.
- `JsComponent` serve para quem quer escrever JS (um gráfico, um editor):

```python
class Chart(JsComponent):
    module = "js/chart.js"  # exporta mount(el, props, emit), update(el, props), unmount(el)
    css = "js/chart.css"


yield Chart(points=s.history, on_pick=Dash.select_point)  # emit("pick", i) chama Dash.select_point(self, i)
```

**Regras para não quebrar o tema:**
1. O CSS entra em camadas: `@layer tokens, base, components, user`. O CSS do usuário fica por último e ganha
   sem `!important`.
2. Tudo que é cor, raio e espaçamento usa as variáveis: `color: var(--muted-foreground)`. Trocar o tema troca o
   CSS do usuário junto.
3. Os arquivos são lidos do disco, a partir da pasta do app; nada vem da rede. Uma CSP no `index.html` bloqueia
   scripts externos por padrão.
4. O JS do usuário é confiável (é o próprio app), mas pode chamar qualquer método da ponte. Por isso os
   handlers validam a entrada, como na V1.

**Problema do Tailwind:**
- O renderizador vem compilado, e o Tailwind só gera as classes que viu no build. Um `classes="mt-7"` escrito
  pelo usuário não existiria.
- Proposta:
  - layout por props (`gap`, `pad`, `grow`, `cols`, `align`);
  - um conjunto pequeno de utilitários já incluído no pacote;
  - um comando opcional `ardor css` que roda o binário standalone do Tailwind sobre o código do usuário.
- **SUPOSIÇÃO**: o binário standalone do Tailwind v4 lê arquivos `.py` como fonte. Falta conferir.

## 5. Protocolo Python ↔ JS

Tudo é JSON. Só existem duas direções, e só uma chamada espera resposta.

```text
JS → Python (js_api)                   Python → JS (evaluate_js)
  ready()                                 __ui.mount(tree, theme)
  event(id, name, data, seq)  ──────►     __ui.apply([patch, patch, ...])   (1 lote por evento)
  rows(id, start, end, version) ◄────     devolve {rows, version}           (única chamada com resposta)
```

**Árvore (montagem):**

```json
{"v": 1, "root": {"id": 1, "t": "row", "k": null, "p": {"grow": 1}, "on": [],
  "c": [{"id": 2, "t": "button", "p": {"text": "Adicionar", "variant": "primary"}, "on": ["click"]}]}}
```

- `id`: inteiro estável, dado pelo Python. O diff reaproveita o id do nó casado.
- `k`: chave opcional para casar filhos de listas (`key=host.id`). Sem ela, casa pela posição.
- `on`: os eventos que têm handler. O JS só manda o que alguém escuta, então um `mousemove` sem handler não
  atravessa a ponte.

**Patches** (uma lista por lote, aplicada em ordem):

| Patch | Uso |
|---|---|
| `["set", id, prop, valor]` | trocar uma prop (texto, variante, `open` de um dialog) |
| `["insert", pai, índice, nó]` / `["remove", id]` / `["move", pai, id, índice]` | listas |
| `["replace", id, nó]` | o tipo mudou |
| `["call", id, método, args]` | ações imperativas: `focus`, `scrollTo`, `select` |
| `["theme", {tokens}]` / `["toast", {...}]` | o tema e avisos |

**Lotes:**
- O handler roda e o App faz *um* flush, ou seja, um `evaluate_js`.
- O que chega de threads (o monitor do Pinga, uma tarefa longa) vira mensagem na fila. O App junta tudo e
  descarrega no máximo uma vez a cada quadro (16 ms).

**Eventos:**
- `event` não espera resposta: a mudança volta como patch. O ciclo completo de um evento está na seção 6.
- O `seq` garante a ordem quando a ponte usa várias threads. No spike foi preciso um lock, porque o pywebview
  chama o `js_api` de threads diferentes.
- `Input` é "não controlado": o navegador guarda o texto e o cursor e manda `change`. O Python só devolve o
  valor quando ele for diferente do que o JS mandou, senão o cursor pula. O spike já faz essa checagem.
- **SUPOSIÇÃO**: mandar a cada tecla é aceitável, porque um clique leva 9 ms ida e volta. Falta medir a
  digitação rápida.

**Tabelas grandes:**
- `Table(s.visible, columns=..., row_height=40)` não põe as linhas na árvore.
- A árvore leva só `count`, `version` e as colunas. O JS desenha as linhas visíveis mais 8 de folga e pede as
  que faltam com `rows(id, início, fim, version)`.
- Filtro e ordenação rodam no Python. Quando os dados mudam, `version` muda e o JS descarta as linhas que tinha.
- Medido no spike, com 50.000 linhas: fatia em **3,1 ms p50 / 6,2 ms p95**, ~130 nós no DOM, e o filtro das
  50 mil no Python em 9 ms.
- Linhas de altura variável ficam fora do MVP.

## 6. Estado, erros e async

**O ciclo de um evento:**
1. O evento entra numa fila. Os eventos são tratados um por vez, na ordem de chegada (`seq`).
2. A lib cria um rascunho do estado atual e chama o handler nele.
3. O handler termina: o rascunho é congelado como o novo estado.
4. A view roda de novo, e o diff calcula os patches.
5. Os patches e os efeitos do evento (`toast`, `focus`...) saem num único lote (um `evaluate_js`).

**Erros:**

| Onde | O que acontece |
|---|---|
| no handler | o rascunho é descartado e o estado fica como estava. Os efeitos daquele evento também são descartados (não sai um `toast("Salvo")` de algo que não salvou). Num `async def`, só o trecho depois do último `await` é descartado: o que já foi congelado antes fica |
| na view | a tela anterior continua; nada é aplicado pela metade |
| em `background()` | o erro volta como evento: `background(fn, on_done=..., on_error=Dash.failed)`. Sem `on_error`, cai no tratamento padrão abaixo |
| tratamento padrão, no desenvolvimento (`run(dev=True)`) | toast vermelho com a mensagem, e o traceback completo no terminal com o handler e a linha |
| tratamento padrão, em produção | `logging` com o traceback, e um toast genérico: "Algo deu errado" |

**Handlers `async def`:**

```python
class Dash(State):
    async def check_all(self):
        self.checking = True
        results = await check_hosts(self.hosts)  # a tela já mostra "checando" enquanto espera
        self.results, self.checking = results, False
```

- A lib roda um loop `asyncio` numa thread própria, separada da janela.
- A cada `await`, o que o handler já mudou é congelado e enviado. Por isso o `checking = True` aparece na hora.
- Depois do `await`, o handler continua num rascunho novo, feito do estado atual. Outros eventos podem ter rodado
  enquanto ele esperava.
- Se dois handlers gravam o mesmo campo, vale o último. Fica documentado, sem lock.
- `background()` continua existindo para código que trava (CPU, bibliotecas síncronas): ele roda numa thread.
- **SUPOSIÇÃO**: congelar a cada `await` é a regra mais simples que mostra o progresso. Falta validar na V12;
  a alternativa é o `async with self:` do Reflex, que deixa isso explícito.

## 7. Estrutura da lib e MVP

```text
ardor/
  pyproject.toml          dependências: pywebview; o motor web é o do sistema. Nada de Node para quem usa
  src/ardor/
    __init__.py           só reexporta a API pública (curto)
    app.py                App, run(), fila de eventos, loop asyncio, flush em lote, páginas
    state.py              State congelado, rascunho por evento, descritores de campo, Field
    tree.py               Node, chaves, lazy, diff → patches
    effects.py            toast, confirm, background, every, copy, navigate... (ContextVar do evento)
    html.py               t-strings → HTML seguro
    theme.py              tokens → variáveis CSS; claro, escuro e sistema; checa contraste
    icons.py              Lucide: só os ícones usados vão para a página
    desktop.py            menu nativo, controle da janela, diálogos de arquivo (pywebview)
    testing.py            Tester: roda o App sem janela, clica por id, confere estado e patches
    transport/
      native.py           pywebview: js_api + evaluate_js (padrão, sem porta)
      web.py              WebSocket local (extra opcional pyardor[web])
    components/
      layout.py           Row, Column, Grid, Center, Spacer, Page, Sidebar, Nav, Separator
      content.py          Text, Heading, Badge, Card, Stat, Icon
      form.py             Button, IconButton, Input, Select, Switch
      data.py             Table
      overlay.py          Dialog, Toast
    static/               renderizador compilado (vai no wheel)
  frontend/               fonte do renderizador (TypeScript, esbuild), só para quem desenvolve a lib
  tests/  examples/
```

**MVP: 12 componentes principais**, mais as peças pequenas e os efeitos listados depois da tabela.

| Componente | Observação |
|---|---|
| `Row`, `Column`, `Grid` | props `gap`, `pad`, `grow`, `cols`, `align` |
| `Text` (e `Heading`) | `muted`, `weight`, `size` |
| `Button` | variantes do shadcn: `primary`, `secondary`, `outline`, `ghost`, `destructive`; `icon=` |
| `Input` | liga a um `Field`; `on_submit` |
| `Select` | lista com teclado e busca; o mais difícil do MVP |
| `Switch` | liga ao campo (`Switch(Dash.dark)`) ou recebe o valor em `on_change` |
| `Card` | `title`, `description`, rodapé |
| `Badge` | `tone` |
| `Table` | virtual, ordenação no Python, `on_pick` |
| `Dialog` | `<dialog>` nativo: foco preso e `Esc` vêm do navegador |
| `Toast` | desenhado pela lib; disparado pelo efeito `toast()` |
| `Sidebar` | com `Nav` e item ativo |

**Peças pequenas, também no MVP** (cada uma é pouco código): `Heading`, `Center`, `Spacer`, `Page`, `Nav`,
`Separator`, `Stat`, `Icon`, `IconButton`.

**Efeitos no MVP:** `toast()`, `background()`, `set_theme()`.

O resto está no [apêndice B](#apêndice-b-catálogo-completo-mapa), com a fase de cada item.

Ícones: o conjunto Lucide (o mesmo do shadcn), como SVG embutido só com os ícones usados. O Pinga já faz isso
em `shared/icons/`.

## 8. Frontend: JS puro, Preact, Solid ou Radix?

O ponto central: **quem decide o que mudou é o Python.** O JS recebe "mude a prop `text` do nó 7" e aplica.

| Opção | O que ganha | O que custa | Veredito |
|---|---|---|---|
| **JS puro** | aplica o patch direto no elemento (`Map` id → elemento); o menor bundle (spike: 14 KB **sem** gzip, JS + CSS) | componentes complexos à mão, ou com Zag.js | **núcleo** |
| **Preact 11** | JSX para escrever componentes; 5,2 KB gzip (+4,0 KB do `compat`) | um VDOM que refaz no JS o diff que o Python já fez | não no núcleo |
| **Solid 2** | reatividade fina, sem VDOM | 9,6 KB + 17,5 KB gzip (`solid-js` + `@solidjs/web`); sinais no JS duplicam a reatividade do Python; shadcn só em portas da comunidade (solid-ui, shadcn-solid com Kobalte) | não compensa |
| **Radix / Base UI via `preact/compat`** | os componentes do shadcn de verdade | **sem suporte oficial**, com issues abertos no Preact e no Base UI | não |
| **Zag.js vanilla** (`@zag-js/vanilla`) | máquinas de estado com ARIA e teclado para select, combobox, menu, popover, sem framework | mais uma dependência por componente; falta medir o tamanho | **para os complexos** |

### 8.1 O que a pesquisa encontrou

- **shadcn hoje:** o padrão de projeto novo é o **Base UI** desde julho de 2026. O Radix continua suportado, e o
  React Aria é a terceira opção. O suporte oficial é só para React; Vue, Svelte e Solid são portas da
  comunidade.
  ([changelog](https://ui.shadcn.com/docs/changelog/2026-07-base-ui-default), [CLI](https://ui.shadcn.com/docs/cli))
- **Tema do shadcn:** `:root` e `.dark` com cores em `oklch`; `--radius` padrão `0.625rem`.
  - Variáveis: `background`, `foreground`, `card`, `popover`, `primary`, `secondary`, `muted`, `accent` (cada
    uma com `-foreground`), `destructive`, `border`, `input`, `ring`, `chart-1..5` e `sidebar-*`.
  - A `ardor` usa exatamente esses nomes, então um tema feito no gerador do shadcn funciona colado.
  - ([theming](https://ui.shadcn.com/docs/theming))
- **Radix no Preact:**
  - O Radix pede `react` 16.8–19 e não menciona Preact.
  - No repositório do Preact há issues de Slider ainda abertas e PRs fechados sem merge para ajustar o tempo
    dos efeitos que o Radix espera.
  - O Base UI 1.9 aceita React 17–19, mas tem issue aberta de crash com `preact/compat`.
  - Conclusão: funciona em parte, e cada atualização é uma aposta.
  - ([preact#3666](https://github.com/preactjs/preact/issues/3666), [base-ui#4670](https://github.com/mui/base-ui/issues/4670))
- **Sem framework:**
  - `<dialog>` nativo: foco, fundo inerte e `Esc` vêm do navegador; Baseline desde 2022.
  - Atributo `popover`: camada superior e fechar ao clicar fora; Baseline desde 2024.
  - `@floating-ui/dom` só posiciona.
  - `@zag-js/vanilla` (1.49) dá o comportamento acessível.
  - O `<select>` estilizável (`appearance: base-select`) **não** serve: o Firefox não tem, e o WebKit só tem
    em versões novas.
  - ([dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog),
    [popover](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/popover),
    [zag vanilla](https://registry.npmjs.org/@zag-js/vanilla/latest),
    [base-select](https://caniuse.com/mdn-css_properties_appearance_base-select))
- **PEP 750:** status Final, no Python 3.14. A stdlib não tem helper de escape para t-strings: só
  `string.templatelib.convert` e o velho `html.escape`. O `html()` do PEP é um exemplo fora da stdlib.
  ([PEP 750](https://peps.python.org/pep-0750/), [templatelib](https://docs.python.org/3/library/string.templatelib.html))

**Proposta:**
- Núcleo em JS puro.
- `Dialog` sobre `<dialog>`; `Toast` e `Popover` sobre `popover`.
- `Select`, `Combobox` e `DropdownMenu` com Zag.js vanilla + Floating UI.
- Tudo estilizado com as classes e variáveis do shadcn.
- **Ressalva:** a V12 precisa medir o peso do Zag (**SUPOSIÇÃO**: na faixa de poucos KB por componente).

### 8.2 Motores web: o que cada sistema usa

A lib não escolhe o motor: o pywebview usa o que o sistema tem.

| Sistema | Motor | Versão |
|---|---|---|
| Linux (como no Pinga) | Qt WebEngine (Chromium), do PySide6 | vem com o PySide6: recente |
| Linux com GTK | WebKitGTK | **a da distribuição**: pode ser antiga |
| Windows | WebView2 (Chromium) | atualizado sozinho pelo sistema |
| macOS | WKWebView (o mesmo do Safari) | **a do macOS instalado** |

O visual do shadcn usa recursos novos de CSS e HTML:

| Recurso | Para quê | Safari (WKWebView) a partir de |
|---|---|---|
| `oklch()` | as cores do tema | 15.4 |
| `@layer` | CSS do usuário ganhar sem `!important` (seção 4) | 15.4 |
| `<dialog>` | `Dialog`, `Sheet` | 15.4 |
| `color-mix()` | tons de hover e bordas | 16.2 |
| `popover` | `Popover`, `Tooltip`, `Toast` | 17 |

**SUPOSIÇÃO**: as versões do Safari são de memória; conferir no caniuse antes de fixar. Chromium recente tem
todos.

**Proposta:**
- Versão mínima: o motor precisa ter `popover`. Isso significa Safari 17 no macOS, um WebKitGTK equivalente
  no Linux, e qualquer WebView2.
- Na abertura, o renderizador testa os recursos (`CSS.supports`, `HTMLElement.prototype.togglePopover`). Se
  faltar algum, mostra uma mensagem clara dizendo o que atualizar, em vez de uma tela quebrada.
- Plano B, se o mínimo cortar gente demais: cores calculadas no Python (sem `color-mix`) e posicionamento
  pelo Floating UI sem `popover`. Custa mais CSS e JS; só vale se a V12 mostrar que é necessário.

## 9. Modos: nativo, navegador e celular

O protocolo da seção 5 é só JSON. Para o renderizador, trocar de modo é trocar duas funções: `send` (JS →
Python) e `apply` (Python → JS). O `State`, a view e os componentes continuam os mesmos.

| Modo | Transporte | Porta | Observação |
|---|---|---|---|
| **nativo** (padrão) | `js_api` + `evaluate_js` do pywebview | não | medido: 9 ms do clique à tela |
| **navegador** (`App(...).run(web=True)`) | WebSocket num servidor local | sim, 127.0.0.1 | também serve para desenvolver com recarga a quente; um `State` por aba |
| **celular** | o mesmo modo navegador, dentro de um app Briefcase com `toga.WebView` apontando para 127.0.0.1 (o caminho da V7) | sim, só dentro do app | `toga.WebView` não tem `js_api`; a fila da V10 levou de 8 a 53 ms, então o WebSocket deve ganhar (**SUPOSIÇÃO**) |

- O modo navegador precisa de uma dependência opcional (`pyardor[web]`), porque a stdlib não tem WebSocket.
  **SUPOSIÇÃO**: Starlette + uvicorn, como na V3/V7.
- Com o modo navegador acessível por outras pessoas, entram coisas que o nativo não tem: um estado por usuário,
  login, CSRF e limites. Fica fora do MVP, que só escuta em 127.0.0.1, com token como no Pinga.
- O NiceGUI faz o contrário: sempre servidor, mesmo no `native=True`. Aqui o nativo fica sem porta.

**Celular com widgets nativos, como o React Native:** fora de escopo. Seria um segundo renderizador, um por
plataforma (é o que o Toga faz), e o visual shadcn se perderia. O mesmo protocolo permitiria um renderizador
Toga no futuro, mas isso é outra lib.

**Distribuir um app feito com a lib:**
- Caminhos: PyInstaller (um executável) ou Briefcase (instalador por sistema e celular). Os dois empacotam o
  Python, a lib e o renderizador; o motor web é o do sistema.
- O peso vem do motor no Linux: com Qt, o PySide6 vai junto. O pacote da V7 (Briefcase, Qt) deu **238 MB**
  (medido).
- No Windows e no macOS, a WebView é do sistema e não vai no pacote. **SUPOSIÇÃO**: o pacote fica bem menor,
  mas não foi medido.
- No Linux, usar WebKitGTK em vez de Qt tiraria o PySide6 do pacote, mas não está instalado aqui para testar.

## 10. Qualidade: acessibilidade, desenvolvimento e tema

**Acessibilidade** (regra para todo componente, não só risco do select):
- Todo componente interativo funciona com teclado: `Tab`, `Enter`, `Space`, setas e `Esc` onde fizer sentido.
- O foco aparece sempre (`--ring`), e `Dialog` e `Sheet` devolvem o foco ao fechar.
- Elementos nativos (`<button>`, `<dialog>`, `<input>`) quando existem; nos outros, `role` e `aria-*` vêm do Zag.
- `Input`, `Select` e `Switch` sem rótulo geram um aviso no modo de desenvolvimento.
- `theme.py` confere o contraste dos tokens (texto sobre fundo, nível AA) e avisa ao gerar o tema.
- Animações respeitam `prefers-reduced-motion`.
- Teste: o `Tester` navega só por teclado; na V12, um teste manual com leitor de tela.

**Desenvolvimento:**
- `run(dev=True)`: recarrega ao salvar um arquivo do app; com `ARDOR_DEVTOOLS=1` liga as DevTools da WebView (`debug=True` do
  pywebview, que abre uma porta de depuração em localhost); mostra os erros como na seção 6.
- O modo navegador (`run(web=True)`) permite usar as DevTools do navegador que você já usa.
- Erro de uso com mensagem que diz o que fazer, por exemplo: "`Switch` recebeu `True`; passe o campo
  (`Dash.dark`) ou um `on_change=`".
- **SUPOSIÇÃO**: ao recarregar, o estado começa do zero; manter o estado entre recargas fica para depois.

**Tema:**
- `theme="light"`, `"dark"` ou **`"system"`**, que segue `prefers-color-scheme` e muda junto quando o sistema
  troca.
- `theme={...}` com tokens próprios, nos nomes do shadcn (seção 8.1).

## 11. O que a lib não vai fazer

> Revisto em 2026-12-18: sites públicos com renderização no servidor e SEO, servidor web para muitos
> usuários, widgets nativos no celular e o uso de libs externas de JS e CSS passaram a ser planos para o
> futuro, ainda sem implementação (ver "Planos para o futuro" no README). Continua valendo não exigir JS, CSS
> ou Node de quem usa a lib. A lista abaixo é a original.

- **Servidor web para muitos usuários.** O modo navegador é local, para desenvolvimento e uso na própria
  máquina; não há login, escala nem deploy.
- **Widgets nativos no celular** (como o React Native). O celular usa WebView (seção 9).
- **Exigir JS, CSS ou Node de quem usa.** Eles existem como saída de emergência (seções 3 e 4), nunca como
  requisito.
- **Sites públicos**: renderização no servidor, SEO.
- **WebViews abaixo do mínimo** da seção 8.2.
- **Tudo de uma vez.** O catálogo inteiro (apêndice B) entra, mas em fases (seção 12): MVP, depois v1,
  depois o resto.
- **Compatibilidade com o tuitela.** São projetos independentes; a lib copia ideias, não código obrigatório.

## 12. Fases e quando parar

Metas propostas por mim; ajustar depois da V12.

| Fase | Entrega | Para seguir em frente | Repensar se |
|---|---|---|---|
| **V12** (no Pinga) | o Pinga inteiro, feito com o MVP | clique → tela < 16 ms p95; view + diff < 2 ms; frontend < 50 KB gzip; linhas de Python ≤ as 274 da V1; dialog e select usáveis só com teclado | o select com Zag falha com teclado ou leitor de tela, ou passa de 30 KB gzip → testar Preact + Base UI só nos componentes complexos. View + diff > 5 ms no Pinga → avaliar reatividade por componente |
| **MVP da lib** | pacote instalável, os 12 + peças pequenas, `Tester`, exemplos, documentação | um segundo app real, que não seja o Pinga, feito sem escrever JS | mais de ~20% da tela precisou de `Html` ou `JsComponent` → o catálogo não cobre o uso real |
| **v1** | modo navegador, páginas, menu nativo, itens v1 do catálogo | app empacotado e rodando em Linux e Windows | a versão mínima de WebView (8.2) corta gente demais → plano B do CSS |
| **depois** | o resto do catálogo, sob demanda | — | — |

## 13. Riscos e o que a V12 precisa validar

**Números do spike** (medido neste PC, Linux com Qt WebEngine, como as outras variantes):

| | Spike | V1 | V4 |
|---|---|---|---|
| Clique → patch na tela | **8,9 ms p50 / 10,4 ms p95** | não medido | não medido |
| Fatia da tabela (50 mil linhas) | 3,1 ms p50 | não tem | não tem |
| Memória (todos os processos) | 552 MB | 695 MB¹ | 832 MB¹ |
| Abrir até a tela montada | 1,0 s² | 1,4 s | 3,1 s |
| Frontend | 14 KB sem gzip (JS + CSS) | ~800 linhas | 443 KB JS (142 KB gzip) + 50 KB CSS |

¹ Do `tools/measure.py` com 500 hosts. O spike não carrega o núcleo do Pinga (SQLite, monitor), então a
comparação justa fica para a V12.
² Medido de dentro do script, não pelo `measure.py`. Não é comparável ainda.

**Riscos:**
1. **Acessibilidade de select e combobox sem Radix.** Mitigação: Zag.js vanilla (máquinas de estado com ARIA),
   `<dialog>` e `popover` nativos, e teste com teclado e leitor de tela na V12.
2. **Celular.** No `toga.WebView` não existe `js_api`. O plano é o modo navegador (WebSocket local) dentro do
   app (seção 9), e não a fila da V10, que levou de **8 a 53 ms** por chamada (medido). Nada disso foi
   testado no Android; validar antes de prometer celular.
3. **Threads.** O pywebview chama o `js_api` de várias threads. A lib serializa os eventos numa fila, e cada
   `evaluate_js` precisa ser seguro fora da thread da janela (**SUPOSIÇÃO** para o backend Qt; no spike não deu
   erro).
4. **Handler lento trava os eventos seguintes.** Trabalho pesado vai para `async def` ou `background()`
   (seção 6). Com `async`, dois handlers podem gravar o mesmo campo: vale o último.
5. **Memória.** A WebView custa ~550 MB no Linux com Qt. No Windows (WebView2) e no macOS (WKWebView) não foi
   medido.
6. **Tailwind pré-compilado** (seção 4).
7. **Manutenção:** cada componente novo é Python + JS + CSS + testes.
8. **Rascunho e descritores (seção 2).** Copiar o estado a cada evento é uma cópia rasa (barata), mas um sub-estado
   aninhado (`self.settings.dark = ...`) precisa virar rascunho também, e o erro ao atribuir fora de um
   handler tem que ser claro. A ligação `Switch(Dash.dark)` precisa funcionar com sub-estados e com itens
   de lista.
9. **Motores web diferentes** (seção 8.2). Um macOS ou WebKitGTK antigo pode não ter `popover` ou
   `color-mix`.
10. **Escopo.** O catálogo tem uns 90 itens: meses de trabalho. As fases da seção 12 e a lista da seção 11
    servem para segurar isso.
11. **Tamanho do pacote no Linux:** 238 MB com Qt (seção 9).

**Métricas da V12** (o mesmo app Pinga, medido como a V1 e a V4):
- memória com 500 hosts e tempo de abrir, pelo `tools/measure.py`;
- clique → patch p50/p95, e digitar 30 teclas rápidas (cursor estável?);
- view + diff por evento no Pinga real (meta: menos de 2 ms);
- fatia da tabela e rolagem sem buraco, com 50 mil hosts;
- tamanho do frontend (gzip), contra os 142 KB da V4;
- linhas de Python do app, contra as 274 da V1 e as 411 + TSX da V4;
- memória depois de 10 minutos de eventos do monitor (vazamento de nós no `Map` do JS);
- funcionalidade: dialog e select usáveis só com teclado;
- estado C + B: custo do rascunho por evento, atribuição fora de handler dá erro, `Switch(Dash.dark)` com
  dois cliques rápidos termina igual à tela.;
- `async`: o estado intermediário aparece na tela durante o `await`;
- erro num handler: estado intacto e toast no modo de desenvolvimento;
- teste de recursos na abertura (seção 8.2) com mensagem clara.

## Apêndice A. Os três estilos com o mesmo dashboard

O exemplo tem sidebar, três cards, uma tabela de servidores filtrável, um formulário "novo servidor" e tema
escuro.

### A. `with` + valores reativos (estilo NiceGUI)

```python
from ardor import ui, reactive

hosts = reactive(load_hosts())
query = reactive("")
dark = reactive(True)


def visible():
    return [h for h in hosts() if query() in h.name]


with ui.row(grow=True):
    with ui.sidebar():
        ui.text("Pinga", weight="bold")
        ui.nav("Dashboard", icon="layout-dashboard", active=True)
        ui.switch("Escuro", value=dark)  # liga nos dois sentidos
    with ui.page():
        ui.heading("Dashboard")
        with ui.grid(cols=3):
            ui.stat("Servidores", lambda: len(visible()))
            ui.stat("Online", lambda: sum(h.online for h in visible()))
            ui.stat("Offline", lambda: sum(not h.online for h in visible()))
        with ui.card(title="Novo servidor"):
            name = ui.input("Nome", placeholder="srv-01")
            ui.button("Adicionar", variant="primary", on_click=lambda: hosts.set([*hosts(), Host(name.value)]))
        ui.input("Filtrar", value=query)
        ui.table(visible, columns=COLUMNS)

ui.run(theme=lambda: "dark" if dark() else "light")
```

- Bom: curto, quem conhece NiceGUI lê na hora, e só as props com `lambda` são recalculadas.
- Ruim: a estrutura é montada uma vez. Um `if m.loading:` ou um `for` que muda de tamanho não se atualiza:
  precisa de um `@ui.refreshable` à parte. As lambdas escondem dependências, e testar exige montar a árvore.

### B. Estado como classe mutável + função de view (Reflex, ou o modo declarativo do Flet)

```python
from ardor import ui


class Dash(ui.State):
    hosts: list[Host] = []
    query: str = ""
    name: str = ""
    dark: bool = True

    @ui.computed
    def visible(self) -> list[Host]:
        return [h for h in self.hosts if self.query in h.name]

    def add(self):
        self.hosts = [*self.hosts, Host(self.name)]
        self.name = ""


def dashboard(s: Dash):
    return ui.row(
        ui.sidebar(
            ui.text("Pinga", weight="bold"),
            ui.nav("Dashboard", icon="layout-dashboard", active=True),
            ui.switch("Escuro", value=s.dark, on_change=Dash.set_dark),
        ),
        ui.page(
            ui.heading("Dashboard"),
            ui.grid(ui.stat("Servidores", len(s.visible)), ui.stat("Online", ...), ui.stat("Offline", ...), cols=3),
            ui.card(
                ui.input("Nome", value=s.name, on_change=Dash.set_name),
                ui.button("Adicionar", on_click=Dash.add, variant="primary"),
                title="Novo servidor",
            ),
            ui.input("Filtrar", value=s.query, on_change=Dash.set_query),
            ui.table(s.visible, columns=COLUMNS),
        ),
        grow=True,
    )


ui.run(Dash, dashboard, theme=lambda s: "dark" if s.dark else "light")
```

- Bom: o estado fica num lugar só; quem vem do Reflex se acha. Como a `ardor` não compila a view para JS, aqui
  `s.visible` é um valor de verdade e `if`/`for` funcionam (diferente do Reflex).
- Ruim: com estado mutável, a lib precisa espiar cada atribuição para saber o que mudou (um proxy), e o
  `self.hosts.append(x)` sem reatribuir passa despercebido.
  `set_dark`/`set_name` gerados automaticamente são mágicos.

### C. Model imutável + funções + view que faz `yield` (estilo tuitela)

```python
from ardor import App, Badge, Button, Card, Field, Grid, Heading, Input, Model, Nav, Page, Row, Sidebar
from ardor import Stat, Switch, Table, Text


class Dash(Model):
    hosts: tuple[Host, ...] = ()
    query: Field = Field()
    name: Field = Field()
    dark: bool = True

    @property
    def visible(self) -> tuple[Host, ...]:
        return tuple(h for h in self.hosts if self.query.value in h.name)


def add(m: Dash) -> Dash:
    if not m.name.value.strip():
        return m
    return m.set(hosts=(*m.hosts, Host(m.name.value.strip())), name=Field())


def set_dark(m: Dash, dark: bool) -> Dash:
    return m.set(dark=dark)


def view(m: Dash):
    with Row(grow=1):
        with Sidebar():
            yield Text("Pinga", weight="bold")
            yield Nav("Dashboard", icon="layout-dashboard", active=True)
            yield Switch(m.dark, "Escuro", on_change=set_dark)
        with Page():
            yield Heading("Dashboard")
            with Grid(cols=3):
                yield Stat("Servidores", len(m.visible))
                yield Stat("Online", sum(h.online for h in m.visible))
                yield Stat("Offline", sum(not h.online for h in m.visible))
            with Card(title="Novo servidor"):
                yield Input(m.name, placeholder="srv-01", on_submit=add)
                yield Button("Adicionar", on_click=add, variant="primary")
            yield Input(m.query, placeholder="Filtrar")
            if not m.visible:
                yield Text("Nenhum servidor", muted=True)
            yield Table(m.visible, columns=COLUMNS)


App(Dash(hosts=load_hosts()), view, theme="dark").run()
```

- Bom:
  - Uma regra só: a view é uma função do estado. `if`, `for` e um "nenhum servidor" funcionam sem nada especial.
  - `Input(m.query)` se liga sozinho (o App acha o `Field` pela identidade, como no tuitela): sem `set_query`.
  - Cada handler é uma função pura `(m) -> m`, testável com um `assert`, e o `Tester` do tuitela roda o app
    inteiro sem janela.
  - É o modelo que você já mantém no tuitela, e partes como `Model`, `Field` e o `Tester` podem ser
    reaproveitadas ou copiadas.
- Ruim:
  - A view roda inteira a cada evento. Medido em `diff_bench.py`:
    0,04 ms (13 nós), **0,60 ms (313 nós)**, 7,2 ms (3013 nós). Tabelas e listas grandes não entram na árvore
    (seção 5), e `lazy(card, host)` reaproveita uma subárvore quando os argumentos não mudaram.
  - Exige disciplina de imutabilidade (tuplas, `.set()`).

**Por que a base é C:** é o único dos três em que a estrutura da tela também é reativa sem um mecanismo extra, e
o custo foi medido e cabe num quadro (16 ms) com folga até uns mil nós. A recomendação final (seção 2) mantém
essa base e traz a ergonomia do B.

## Apêndice B. Catálogo completo (mapa)

Os nomes seguem o tuitela, que já tem quase tudo isso para terminal. Do shadcn vem o visual, e de NiceGUI e Flet
o que eles têm a mais. Fases:
- **MVP**: os 12 da seção 7 e as peças pequenas.
- **v1**: o que um app de verdade pede logo depois.
- **depois**: o restante.
- **futuro**: ideias que entram mais tarde, depois do "depois" (fim deste apêndice).

Na coluna "base", "nativo" é o elemento HTML do navegador, "Zag" é `@zag-js/vanilla` e "à mão" é JS próprio
do renderizador.

**Layout**

| Componente | O que faz | Fase | Base |
|---|---|---|---|
| `Row`, `Column` | lado a lado / empilhado; `gap`, `align`, `justify`, `grow`, `wrap` | MVP | flexbox |
| `Grid`, `Span` | grade por colunas (`cols=3` ou `"240px 1fr"`), `min_cell=` para responsivo; `Span(x, cols=2)` | MVP | CSS grid |
| `Stack` | camadas uma sobre a outra (badge sobre avatar) | v1 | CSS grid |
| `Center`, `Spacer` | centralizar; empurrar o resto para o fim | MVP | flexbox |
| `Page` | área principal com rolagem e padding | MVP | `<main>` |
| `Sidebar`, `Nav` | barra lateral recolhível, itens com ícone e ativo | MVP | à mão |
| `Split` | dois painéis com divisor arrastável. Saiu na 0.0.17: o `Resizable` cobre | removido | à mão (pointer events) |
| `Scroll` | área com rolagem própria; `follow=` para logs | v1 | `overflow` |
| `Tabs` | abas; `body=` a página ativa | v1 | Zag (`tabs`) |
| `Accordion`, `Collapsible` | seções que abrem e fecham | v1 | `<details>` nativo |
| `Separator` | linha, com rótulo opcional | MVP | `<hr>` |
| `Fit` | escolhe o filho pela largura (`Fit({0: narrow, 900: wide})`) | feito | `ResizeObserver` |

**Conteúdo**

| Componente | O que faz | Fase | Base |
|---|---|---|---|
| `Text`, `Heading` | texto com `muted`, `weight`, `size`, `truncate` | MVP | `<p>`, `<h1>`… |
| `Card` | cartão com `title`, `description`, ações no rodapé | MVP | `<section>` |
| `Stat` | número grande com rótulo e variação (`+4%`) | MVP | à mão |
| `Badge` | etiqueta com `tone` | MVP | `<span>` |
| `Icon` | ícone Lucide, só os usados vão no pacote | MVP | SVG embutido |
| `Avatar` | imagem ou iniciais | v1 | `<img>` |
| `Image` | imagem local ou `data:`; `fit=` | v1 | `<img>` |
| `Link` | link externo (abre no navegador do sistema) ou navegação interna | v1 | `<a>` + ponte |
| `Kbd` | tecla (`ctrl+k`) | v1 | `<kbd>` |
| `Code` | bloco de código com destaque | depois | **SUPOSIÇÃO**: Shiki ou highlight.js, carregado só se usado |
| `Markdown` | texto em markdown, com escape | depois | parser no Python → `Html` |
| `Empty` | estado vazio com ícone, texto e ação | v1 | à mão |
| `Skeleton` | bloco "carregando" | v1 | CSS |

**Entrada**

| Componente | O que faz | Fase | Base |
|---|---|---|---|
| `Button`, `IconButton` | variantes do shadcn, `icon=`, `loading=` | MVP | `<button>` |
| `Input` | liga a um `Field`; `password`, `prefix`, `suffix`, `on_submit` | MVP | `<input>` |
| `TextArea` | várias linhas, `auto_grow` | v1 | `<textarea>` |
| `Number` | número com passo, mínimo e máximo | v1 | `<input type=number>` |
| `Switch` | liga ao campo (`Switch(Dash.dark)`) ou `on_change` | MVP | `<button role=switch>` |
| `Checkbox` | igual ao `Switch`, com estado misto | v1 | `<input type=checkbox>` |
| `RadioGroup` | uma opção entre poucas | v1 | Zag (`radio-group`) |
| `Slider` | valor ou intervalo (`(10, 80)`); `step`, `marks` | v1 | Zag (`slider`) |
| `Select` | uma opção de uma lista, com teclado | MVP | Zag (`select`) + Floating UI |
| `Combobox` | select com busca, `multi=True`, opções vindas do Python sob demanda | v1 | Zag (`combobox`) |
| `Tags` | lista de etiquetas editável | depois | Zag (`tags-input`) |
| `DatePicker` | data ou intervalo | depois | Zag (`date-picker`) |
| `ColorPicker` | cor | depois | Zag (`color-picker`) |
| `FileDrop` | arrastar arquivos; devolve caminhos locais | depois | ponte do pywebview |
| `Form` | junta campos com validação e envio; erros por campo | v1 | à mão, validação no Python |

**Dados**

| Componente | O que faz | Fase | Base |
|---|---|---|---|
| `Table` | virtual, fatias vindas do Python, ordenação, seleção, `on_pick` | MVP | à mão (seção 5) |
| `List` | lista virtual de itens com um componente por linha | v1 | igual à `Table` |
| `Tree` | árvore com expandir, seleção e carregamento sob demanda | depois | Zag (`tree-view`) |
| `Pagination` | páginas | v1 | à mão |
| `Log` | linhas que chegam e rolam sozinhas | depois | igual à `List` |
| `Chart` (`LineChart`, `BarChart`, `Sparkline`) | gráficos simples em SVG | depois | SVG gerado no Python; um `JsComponent` para os complexos |

**Retorno e sobreposição**

| Componente | O que faz | Fase | Base |
|---|---|---|---|
| `Dialog` | janela modal; `open` no estado | MVP | `<dialog>` nativo |
| `Sheet` | painel que desliza da borda | v1 | `<dialog>` + CSS |
| `Popover` | caixa presa a um elemento | v1 | `popover` nativo + Floating UI |
| `Tooltip` | dica ao passar o mouse | v1 | `popover="hint"` + Floating UI |
| `DropdownMenu`, `ContextMenu` | menus com atalhos e submenus | v1 | Zag (`menu`) |
| `CommandPalette` | `ctrl+k` com busca fuzzy | depois | Zag (`combobox`) |
| `Alert` | aviso fixo na página com `tone` | v1 | à mão |
| `Progress`, `Spinner` | barra (com ou sem valor) e indicador | v1 | `<progress>` / CSS |
| `Toast` | aviso temporário (efeito, abaixo) | MVP | `popover="manual"` |

**Mais do shadcn e de apps desktop** (o que ainda não estava acima)

| Componente | O que faz | Fase | Base |
|---|---|---|---|
| `Header`, `StatusBar` | barra do topo com título e ações; barra de status embaixo (contadores, conexão) | v1 | à mão |
| `Toolbar` | fileira de `IconButton` com separadores e tooltip | v1 | à mão |
| `Menubar` | menu "Arquivo / Editar" desenhado na página (quando a janela é sem moldura) | depois | Zag (`menu`) |
| `Breadcrumb` | caminho da página atual | v1 | `<nav>` |
| `Toggle`, `ToggleGroup` | botão que fica pressionado; grupo tipo "segmented control" (lista / grade) | v1 | Zag (`toggle-group`) |
| `HoverCard` | cartão ao passar o mouse sobre um nome | depois | `popover="hint"` |
| `Stepper` | passos de um assistente (1 → 2 → 3) | depois | à mão |
| `Timeline` | eventos em ordem (histórico de checagens) | depois | à mão |
| `Calendar` | calendário fixo na página (o `DatePicker` usa ele) | depois | Zag (`date-picker`) |
| `InputOTP` | código de 6 dígitos | depois | Zag (`pin-input`) |
| `Rating` | estrelas | depois | Zag (`rating-group`) |
| `Carousel` | itens em sequência com setas | depois | Zag (`carousel`) |
| `AspectRatio` | caixa que mantém a proporção (vídeo, imagem) | depois | CSS `aspect-ratio` |
| `Resizable` | grupo de vários painéis redimensionáveis (o `Split` generalizado, como o do shadcn) | feito | à mão |

**Desktop** (vem do pywebview, conferido no 6.2.1 instalado: `create_window`, `webview.menu`, métodos de `Window`)

| Recurso | Como fica na lib | Fase | Base |
|---|---|---|---|
| Menu nativo da janela | `App(..., menu=[Menu("Arquivo", [Action("Abrir", Dash.open, key="ctrl+o"), Separator()])])` | v1 | `webview.menu.Menu`, `MenuAction`, `MenuSeparator` |
| Várias janelas | `window(view, state=..., title=...)` como efeito; cada janela com a sua view e o mesmo `State` ou um próprio | depois | `create_window` |
| Janela sem moldura | `App(frameless=True)` + `TitleBar()` com área de arrastar e botões de minimizar, maximizar e fechar | depois | `frameless`, `DRAG_REGION_SELECTOR`, `minimize`, `maximize` |
| Controle da janela | efeitos `minimize()`, `maximize()`, `fullscreen()`, `on_top()`, `set_title()`, `resize()` | v1 | métodos de `Window` |
| Confirmar ao fechar | `App(confirm_close=True)` ou `on_close=Dash.before_close` | v1 | `confirm_close` |
| Diálogos de arquivo | `open_file`, `save_file`, `pick_folder` (já nos efeitos) | v1 | `create_file_dialog` |
| Arrastar arquivos para a janela | `FileDrop(on_drop=Dash.import_files)` recebe caminhos | depois | ponte; **SUPOSIÇÃO**: o caminho completo do arquivo chega pelo pywebview |
| Telas | `screens()` para abrir a janela no monitor certo | depois | `webview.screens` |
| Bandeja do sistema (tray) | `Tray(icon, menu=[...])` | depois | **o pywebview não tem**; **SUPOSIÇÃO**: `QSystemTrayIcon` do Qt já instalado, ou `pystray` |
| Notificação do sistema | `notify(titulo, texto)` (diferente do `toast`, que fica dentro da janela) | depois | **o pywebview não tem**; **SUPOSIÇÃO**: Qt ou a API de Notification da WebView |

**Efeitos** (funções chamadas de dentro de um handler; ver seção 2)

| Função | O que faz | Fase |
|---|---|---|
| `toast(texto, tone=)` | aviso temporário | MVP |
| `confirm`, `prompt`, `choose`, `alert` | perguntas prontas; a resposta volta num método (`on_yes=`, `on_answer=`) | v1 |
| `background(fn, *args, on_done=, on_progress=)`, `cancel` | trabalho em thread; resultado e progresso voltam como eventos | MVP |
| `every(segundos, metodo)` | timer | v1 |
| `open_file`, `save_file`, `pick_folder` | diálogos nativos do sistema (do pywebview) | v1 |
| `copy(texto)` | área de transferência | v1 |
| `focus(id)`, `scroll_to(id)` | ações imperativas (o patch `call`) | v1 |
| `navigate(rota)` | trocar de página (seção abaixo) | v1 |
| `set_theme(modo)` | claro, escuro ou sistema | MVP |

**App e estrutura**
- `App(state, view, theme=, css=, js=, title=, size=)`; `App.run(web=False)`.
- `State`, `Field`; `lazy(fn, *args)` para reaproveitar subárvores; `key=` em qualquer componente.
- Páginas (v1): `App(..., pages={"/": dashboard, "/servers": servers})`. A rota fica no `State`
  (`self.route`), então trocar de página é só mais uma mudança de estado. Não há roteador à parte.
- Atalhos (v1): `App(..., keys={"ctrl+k": Dash.open_palette})`, mostrados no `CommandPalette`.
- Saídas de emergência: `Html(t"...")`, `Element("div", ...)` e `JsComponent` (seções 3 e 4).
- Testes: `Tester(App(...))` com `click`, `type`, `press` e `assert_state`, sem janela.

**Decidido:** aqui é `Column`, como no Flet e no NiceGUI. O tuitela continua com `Col`: os dois projetos
são independentes, e esta lib não muda nada lá.

**Ideias para o futuro** (fase "futuro": entram mais tarde, sem prazo)

Layout

| Componente | O que faz | Base |
|---|---|---|
| `Wrap` | itens que quebram linha (etiquetas, cards pequenos) | flexbox `wrap` |
| `Dock` | bordas fixas (topo, base, laterais) em volta do corpo, como o `Dock` do tuitela | CSS grid |
| `Container` | largura máxima centralizada (páginas de leitura, formulários) | CSS |
| `Sticky` | algo que gruda no topo ao rolar (cabeçalho de seção) | `position: sticky` |
| `Masonry` | grade de alturas diferentes (galeria, notas) | CSS grid / à mão |
| `DockLayout` | painéis que o usuário arrasta, junta em abas e divide, como no VS Code | à mão (o maior de todos) |
| `MasterDetail` | lista à esquerda e detalhe à direita; vira uma tela só quando estreito | `Resizable` + `Fit` |

Conteúdo e visualização

| Componente | O que faz | Base |
|---|---|---|
| `RelativeTime` | "há 3 min", atualizado no JS sem ida ao Python | `Intl.RelativeTimeFormat` |
| `Number`/`Money` (exibição) | número, moeda e porcentagem no formato do idioma | `Intl.NumberFormat` |
| `Highlight` | marca o trecho buscado dentro de um texto | `<mark>` |
| `Descriptions` | lista de "rótulo: valor" (detalhes de um servidor) | `<dl>` |
| `PropertyGrid` | inspetor editável de propriedades, típico de app desktop | à mão |
| `JsonView`, `Pretty` | qualquer valor Python em árvore expansível | `Tree` |
| `Traceback` | uma exceção formatada, com o código de cada quadro | `Code` |
| `Diff` | diferença entre dois textos, lado a lado ou em linha | diff no Python (`difflib`) |
| `QRCode` | QR de um texto | SVG gerado no Python |
| `Video`, `Audio` | mídia local | `<video>`, `<audio>` |
| `Gauge`, `Donut`, `Heatmap` | mais gráficos | SVG gerado no Python |
| `Clock`, `Countdown` | relógio e contagem regressiva | JS local |

Entrada

| Componente | O que faz | Base |
|---|---|---|
| `Search` | busca com sugestões vindas do Python e atalho (`/`) | `Combobox` |
| `TimePicker`, `DateRangePicker` | hora; intervalo de datas | Zag (`date-picker`) |
| `MaskedInput` | telefone, CPF, cartão | à mão |
| `PasswordStrength` | força da senha ao digitar | à mão |
| `Editable` | texto que vira campo ao clicar (renomear) | Zag (`editable`) |
| `KeyValueEditor` | linhas chave → valor editáveis (variáveis de ambiente) | à mão |
| `TransferList` | mover itens entre duas listas | à mão |
| `Cascader` | escolha em níveis (país → estado → cidade) | à mão |
| `FilterBuilder` | montar filtros ("status é online e latência > 100") | à mão |
| `ShortcutRecorder` | gravar uma combinação de teclas para configurar atalhos | à mão |
| `CodeEditor` | editor de código | `JsComponent` (ex.: CodeMirror) |
| `RichText` | texto com formatação | `JsComponent` (ex.: TipTap) |
| `SignaturePad`, `Drawing` | desenhar com mouse ou caneta | `<canvas>` |
| `ImageCrop` | recortar imagem | à mão |

Dados e apps

| Componente | O que faz | Base |
|---|---|---|
| `DataGrid` | tabela com edição de célula, colunas fixas e redimensionáveis | estende a `Table` |
| `TreeTable` | tabela com linhas que expandem | `Table` + `Tree` |
| `SortableList` | reordenar arrastando | à mão (pointer events) |
| `Kanban` | colunas com cartões arrastáveis | `SortableList` |
| `Scheduler` | agenda por dia e semana com eventos | à mão |
| `Gantt` | linha do tempo de tarefas | à mão |
| `Gallery` | grade de imagens com visualizador | `Grid` + `Dialog` |
| `FileExplorer` | árvore de pastas + lista de arquivos locais | `Tree` + `Table` |
| `Terminal` | um shell dentro da janela | `JsComponent` (ex.: xterm.js) |
| `PdfView` | ver PDF | `JsComponent` (ex.: pdf.js) |
| `NodeEditor`, `Diagram` | nós ligados por fios; diagramas | SVG / à mão |
| `Inbox` | central de notificações dentro do app | `List` + `Popover` |

Chat e IA

| Componente | O que faz | Base |
|---|---|---|
| `Chat` | lista de mensagens com rolagem que acompanha o fim | `List` |
| `StreamingText` | texto que chega aos poucos (resposta de um modelo) sem refazer o resto | patch `append` novo no protocolo |
| `ChatInput` | caixa com anexos, `Enter` envia, `shift+Enter` quebra linha | `TextArea` |
| `MarkdownLive` | markdown renderizado enquanto chega | `Markdown` + `StreamingText` |

Retorno e ajuda

| Componente | O que faz | Base |
|---|---|---|
| `Banner` | faixa fixa no topo (modo offline, atualização disponível) | à mão |
| `LoadingOverlay` | cobre uma área enquanto carrega | CSS |
| `UndoToast` | toast com "desfazer" que volta ao estado anterior (fácil: o estado é imutável) | `toast` + histórico |
| `Tour` | passo a passo apontando partes da tela na primeira vez | Zag (`tour`) |
| `FieldError` | mensagem de erro presa ao campo | à mão |

Desktop e sistema

| Recurso | O que faz | Base |
|---|---|---|
| `Splash` | tela de abertura enquanto o app carrega | janela sem moldura |
| `SingleInstance` | abrir o app de novo foca a janela já aberta | trava de arquivo / socket local |
| `DeepLink` | abrir o app por um link (`pinga://servidor/42`) | registro no sistema |
| `WindowState` | lembra tamanho e posição da janela | arquivo de configuração |
| `RecentFiles` | "abertos recentemente" no menu | menu nativo |
| `Print` | imprimir a tela ou um relatório | `window.print()` |
| `AutoUpdate` | avisa e instala versões novas | **SUPOSIÇÃO**: depende do empacotamento |
| `GlobalShortcut` | atalho que funciona com a janela escondida | depende do sistema |
| `i18n` | textos traduzidos, datas e números no idioma | `gettext` + `Intl` |

Geradores (montam telas a partir de um tipo)

| Recurso | O que faz | Base |
|---|---|---|
| `SettingsPage(MySettings)` | tela de configurações a partir de um `State` ou dataclass: o tipo de cada campo vira o controle certo | introspecção dos campos |
| `Crud(Host)` | tabela + formulário + dialog de excluir a partir de um tipo | `Table` + `Form` + `Dialog` |
| `AutoForm(Host)` | formulário com validação a partir das anotações | `Form` |
| `ThemePicker`, `About` | escolher tema; janela "sobre" | prontos |
