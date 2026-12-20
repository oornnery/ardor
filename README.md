# ardor

[![CI](https://github.com/oornnery/ardor/actions/workflows/ci.yml/badge.svg)](https://github.com/oornnery/ardor/actions/workflows/ci.yml)

UI desktop em Python com o visual do shadcn/ui. A janela é do pywebview, sem servidor e sem porta, e a mesma
app também abre no navegador com `--web`. Você escreve o estado e a view em Python, e a lib cuida do resto: os
eventos chegam como handlers, a tela muda por diff.

![Vitrine de componentes do ardor no tema escuro: barra lateral com todos os componentes, busca e a página do Kanban com preview e código](docs/img/showcase.png)

A vitrine mostra cada componente com preview, variações e código. Para abrir sem clonar o repositório:

```bash
uvx --from "pyardor[qt] @ git+https://github.com/oornnery/ardor" ardor-demo
```

No repositório: `uv run ardor-demo` (`--web` abre no navegador).

```python
from ardor import App, Button, Column, Row, State, Switch, Text, toast


class Counter(State):
    count: int = 0
    dark: bool = False

    def inc(self) -> None:
        self.count += 1  # dentro de um handler o estado aceita atribuição

    def reset(self) -> None:
        self.count = 0
        toast("Zerado")  # efeitos são funções soltas


def view(s: Counter):
    with Column(align="center", gap=4):
        yield Text(str(s.count), size="xl")
        with Row():
            yield Button("Zerar", on_click=Counter.reset, variant="ghost")
            yield Button(icon="plus", on_click=Counter.inc, tooltip="Aumentar")
        yield Switch(Counter.dark, "Escuro")  # ligado ao campo: lê e grava sozinho


App(Counter(), view, title="Contador").run()  # --web abre no navegador
```

Precisa de Python 3.14+ (t-strings, PEP 750). No Linux a janela usa Qt:
`uv sync --extra qt`.

## Como funciona

- **Estado**: uma `State` é um dataclass congelado. Cada evento recebe um rascunho, roda o handler e congela de
  novo. Fora de um handler, `s.set(campo=valor)` devolve uma cópia. Erro no handler descarta o rascunho.
- **View**: uma função que recebe o estado e dá `yield` nos componentes; `with Row():` abre um contêiner.
  `yield sub_view(x)` também vale. A view roda inteira a cada mudança e um diff com `key=` manda só o que mudou.
  `lazy(fn, *args)` reaproveita uma subárvore cara.
- **Handlers**: `on_click=Dash.save` (método da classe). Para itens de lista, `on_click=Dash.remove, value=item`
  ou o método do próprio item, `on_change=item.toggle`. Handler `async def` grava o estado a cada `await`.
- **Controles com valor**: `Switch(Dash.dark)` liga a um campo da classe, `Input(s.name)` a um `Field`, ou
  `Slider(50, on_change=Dash.set_volume)`.
- **Efeitos** (dentro de handlers): `toast`, `confirm`, `prompt`, `choose`, `alert`, `background`, `cancel`, `every`, `stop_every`,
  `set_theme`, `copy`, `focus`, `scroll_to`, `open_file`, `save_file`, `pick_folder`, `set_title`, `window`, `open_window`, `close_window`, `window_open`,
  `quit_app`.
- **Seu HTML/CSS/JS**: `Html(t"<p>{nome}</p>")` escapa tudo que vem de `{...}` e só aceita função Python em
  `onclick=`; `App(css=[...], js=[...])`; `JsComponent` registra um tipo novo no renderizador
  (`examples/custom_html.py`). O CSS do usuário fica em `@layer user` e ganha do da lib sem `!important`.
- **Tema**: tokens do shadcn (`theme.py`), `theme="light" | "dark" | "system"`, `tokens={...}` para trocar
  cores; contraste abaixo de AA vira aviso no log.

## Arquitetura

O estado, a lógica e o diff ficam no Python. A WebView só desenha: recebe a árvore uma vez, depois só os
patches, e devolve os eventos. Entre os dois passa só JSON, e trocar de modo (janela nativa ou navegador) é
trocar o transporte.

```mermaid
flowchart TB
  subgraph py["Processo Python"]
    direction LR
    session["Session<br/>fila, um evento por vez"] --> handler["handler<br/>no rascunho do State"]
    handler --> state["novo State<br/>congelado"] --> view["view(state)<br/>yield e with"]
    view --> diff["diff por key<br/>tree.py"]
  end
  subgraph tr["Transporte: só JSON"]
    direction LR
    native["nativo: pywebview<br/>js_api + evaluate_js, sem porta"]
    web["--web: só stdlib<br/>SSE + POST, 127.0.0.1 + token"]
  end
  subgraph wv["WebView"]
    direction LR
    core["renderer.js<br/>monta e aplica patches"] --> kinds["kinds/*.js<br/>um arquivo por grupo"]
    kinds -.-> css["ardor.css<br/>variáveis do tema"]
  end
  py -- "mount e patch" --> tr
  tr -- "mount e patch" --> wv
  wv -- "ready, event, rows" --> tr
  tr -- "ready, event, rows" --> py
```

O ciclo de um evento, do clique até o DOM mudar:

```mermaid
sequenceDiagram
  autonumber
  participant U as Usuário
  participant JS as renderer.js
  participant T as Transporte
  participant S as Session
  participant H as Handler
  U->>JS: clique
  JS->>T: event(id, click, dado)
  T->>S: entra na fila, um evento por vez
  S->>H: chama o handler num rascunho do State
  H-->>S: termina, ou dá erro e o rascunho é descartado
  S->>S: congela o State, roda a view, diff com a árvore anterior
  S->>T: um lote de patches e efeitos
  T->>JS: UI.receive(lote)
  JS->>U: DOM atualizado
```

| Peça | Onde | O que faz |
|---|---|---|
| Estado | `state.py` | `State` congelado, rascunho por evento, `Field`, ligação `Switch(Dash.dark)` |
| Árvore | `tree.py` | `Node`, montagem com `yield`/`with`, `lazy()`, diff por key que gera os patches |
| Sessão | `session.py` | fila de eventos, handlers (síncronos e `async`), timers, `background()` |
| Efeitos | `effects.py` | `toast`, `confirm`, `open_file`... achados pelo evento atual num `ContextVar` |
| App | `app.py` | `App`, `Menu`, `JsComponent`, `run()` e as flags `--web`, `--dev`, `--smoke`, `--headless`, `--screenshot` |
| Transportes | `transport/` | `native.py` (pywebview, sem porta) e `web.py` (stdlib, SSE + POST) |
| Componentes | `components/` | um arquivo Python por grupo; cada componente tem par em `frontend/src/kinds/` e `frontend/css/` |
| Renderizador | `frontend/` → `static/` | JS e CSS sem framework; `tools/build.py` junta os arquivos, sem Node |
| Testes | `testing.py` | `Tester`: a app inteira sem janela, com um transporte falso |

**Protocolo.** A primeira mensagem é `mount`, com a árvore inteira; depois vêm só lotes `patch`. Os patches da
árvore são `set` (troca uma prop), `insert`, `remove`, `order` (reordena filhos com key) e `replace` (o tipo
mudou). No mesmo lote vão os efeitos: `toast`, `dialog`, `theme`, `focus`, `scroll`, `copy`. Do JS para o
Python há três chamadas: `ready`, `event` (sem resposta, a mudança volta como patch) e `rows`, a única que
responde, com uma fatia de uma tabela virtual.

**Threads.** Os eventos são tratados um por vez numa thread própria (`ardor-worker`), na ordem em que
chegam. Handlers `async def` rodam num loop `asyncio` separado e gravam o estado a cada `await`.
`background()` e os diálogos de arquivo usam um pool de 4 threads. O resultado de qualquer um deles volta
pela mesma fila, então o estado nunca é gravado por duas threads ao mesmo tempo.

## Componentes

Todos saem de `from ardor import ...` (196 nomes).

| Grupo | Componentes |
|---|---|
| Layout | `Row`, `Column`, `Grid`, `Span`, `Stack`, `Center`, `Spacer`, `Page`, `PageHeader` (título, descrição, ações e "‹ voltar"), `Sidebar` (`icon=`, `subtitle=`; recolhida mostra só o logo) + `SidebarGroup`/`SidebarFooter` (preso no fim), `SidebarTrigger` (o botão de recolher, no cabeçalho), `NavItem`, `Fit` (`Fit({0: estreito, 720: largo})` troca o arranjo pela largura do contêiner), `Scroll`, `Tabs`, `Accordion`, `Collapsible`, `Separator`, `Header`, `StatusBar`, `Toolbar`, `Breadcrumb`, `AspectRatio`, `Carousel`, `NavigationMenu` + `NavGroup`/`NavLink` |
| Conteúdo | `Text` (`mono=`), `Heading`, `Card` (`icon=`, `meta=`) + `CardAction`/`CardFooter`, `Stat` (`size="sm"`, `dot=`), `Badge` (`dot=`), `Icon` (1951 ícones Lucide), `Avatar`, `Image`, `Link`, `Kbd`, `Code` (`lang=` destaca python, js, json e bash; botão de copiar), `Markdown` (subconjunto seguro, feito no Python), `Empty`, `Skeleton`, `Alert`, `Progress`, `Spinner`, `Timeline`, `Stepper` |
| Entrada | `Button`, `Input`, `TextArea`, `Number`, `Switch`, `Checkbox`, `RadioGroup`, `Slider` (valor ou faixa), `Toggle`, `ToggleGroup`, `Form` |
| Escolha | `Select`, `Combobox` (com busca, `multi=`), `Tags`, `Calendar`, `DatePicker` (popover com o calendário), `ColorPicker`, `InputOTP`, `Rating`, `SortableList` (arrastar ou ↑/↓ ordena; "+" põe o que ficou de fora) |
| Dados | `DataTable` + `TableState` (a tabela pronta do shadcn: filtro, menu por coluna com ordem e busca, colunas que se arrastam, ordenação, seleção com checkbox, paginação e ações por linha, numa chamada), `Table` + `TableColumn` (virtual, ordenação, seleção; `format=`, `align=`, `badge=`, colunas redimensionáveis), `List`, `Pagination`, `Log`, `Tree` + `TreeItem` |
| Chat | `Chat` (conversa que rola e acompanha o fim), `ChatMessage` (papéis `user`, `assistant` e `system`, texto em Markdown, avatar, hora, `pending=` com os três pontos, ações abaixo), `ChatInput` (Enter envia, Shift+Enter quebra a linha, `loading=` troca enviar por parar) |
| Sobreposição | `Dialog`, `Sheet`, `Drawer` (arrastar fecha), `Popover`, `Tooltip`, `HoverCard`, `DropdownMenu`, `ContextMenu`, `Menubar` + `MenubarMenu`, `CommandPalette` (abre com Ctrl+K, grupos e rodapé de teclas), `MenuItem`, `MenuSeparator`, `MenuLabel` (título de grupo) |
| Moldura | `TitleBar` (barra de título de janela sem moldura: arrasta pelo título, minimizar, maximizar e fechar), `ThemeToggle` (a lua/sol do canto; `ThemeToggle(S.dark)` também grava o campo), `SearchButton` (campo do cabeçalho que abre a paleta), `Fab` (botão redondo no canto), `Shortcuts` (lista de atalhos por grupo), `Appearance` (modo, cor base, destaque, raio, escala e animações, ligado a um `Look`) |
| Editores e quadros | `BlockEditor` (texto em blocos: menu `/`, atalhos de markdown, arrastar, `blocks_to_markdown`), `DataGrid` (grade editável com tipo por coluna, teclado de planilha, copiar e colar TSV), `Whiteboard` (quadro infinito: formas, setas, lápis, texto, zoom, desfazer), `FlowEditor` (nós ligados por cabos, minimapa, `auto_layout`, `palette=`), `Graph` (grafo de forças em canvas, até milhares de nós) |
| Extras | `Banner` (faixa de aviso com fechar), `Fieldset` (grupo de campos com legenda; `disabled=` desliga os filhos), `DescriptionList` (pares rótulo e valor), `RelativeTime` ("há 3 min", calculado no Python), `FileDrop` (área que abre o diálogo de arquivo no clique e aceita arquivo solto; só no nativo), `FileUpload` (área tracejada de soltar ou escolher, lista dos arquivos, `accept=`, `max_size=`, `multiple=`), `TransferList` (duas listas com marcar, buscar e mover), `Kanban` + `KanbanColumn`/`KanbanCard`/`KanbanMove` (cartões arrastados entre colunas, por mouse ou teclado), `Tour` + `TourStep` (passo a passo que recorta o elemento e põe um balão ao lado), `TimePicker` (hora digitada ou em colunas roláveis; `step=`, `min=`/`max=`, `hour12=`, `seconds=`; guarda `datetime.time`), `Input(mask=)` (`"000.000.000-00"` ou `cpf`, `cnpj`, `phone`, `cep`, `date`) com `unmask()`, `Diff` (diferença de código unificada ou lado a lado, calculada com `difflib`), `AvatarGroup` (avatares sobrepostos com "+N"), `TreeTable` + `TreeRow` (tabela com linhas em árvore: recuo e seta na primeira coluna, teclado de tree grid) |
| Grupos | `ButtonGroup` (botões colados), `InputGroup` (campo com ícone, texto, botão ou `Kbd` na mesma borda), `Item` + `ItemGroup` (linha com mídia, título, descrição e ações), `Resizable` (N painéis com divisores arrastáveis) |
| Gráficos | `Sparkline`, `LineChart`, `AreaChart`, `BarChart` (`horizontal=`, `stacked=`), `PieChart` (`donut=`), `RadialChart`: SVG gerado no Python, cores `--chart-1..5`, `legend=`, tooltip no mouse e no teclado |
| Com lib externa (extras) | `Mermaid` (diagramas; o bloco ` ```mermaid ` do `Markdown` também), `Map` + `Marker` (Leaflet com OpenStreetMap, clique no mapa e nos marcadores) |
| Próprios | `Html` (t-strings), `Element`, `JsComponent` |

Todo campo aceita `info="..."`, que põe um ⓘ com a dica ao lado do rótulo; `Switch(..., description=)` vira a
linha de ajuste (texto à esquerda, switch à direita). `App(density="compact")` encolhe alturas, espaços e o
texto base (14 → 13px) para telas densas.

Opções de `Select`/`Combobox` aceitam um terceiro item: um ícone ou `"dot:<tom>"` (bolinha de estado). O
AlertDialog do shadcn é o efeito `confirm(texto, handler, title=, yes=, destructive=True)`. `Appearance(S.look)`
aplica na hora enquanto estiver na tela; guardar a escolha entre execuções fica com a app. As cores base são o
tema neutral com o matiz de cada uma (aproximação), e a escala não mexe em tamanhos fixos em px.

O menu nativo da janela usa os mesmos itens: `App(menu=[Menu("Arquivo", [MenuItem("Abrir", Dash.open,
shortcut="ctrl+o"), MenuSeparator()])])`; o `shortcut` vira atalho da app.

As libs JS de fora não vêm no pacote base. Cada uma é um pacote extra, carregado só quando o componente
aparece na tela:

```bash
pip install 'pyardor[mermaid]'   # Mermaid (2,6 MB)
pip install 'pyardor[map]'       # Map, com Leaflet (o mapa busca as imagens do OpenStreetMap pela rede)
pip install 'pyardor[all]'
```

Sem o extra, criar o componente dá erro com o comando de instalação.

## Páginas

Uma app com várias telas declara as páginas e a moldura; a página atual fica na sessão, sem campo no `State`:

```python
def shell(s):
    with Row():
        with Sidebar(title="Loja"):
            yield NavItem("Início", to="home")  # ativo sozinho, sem handler
            yield NavItem("Pedidos", to="orders")
        yield Outlet()  # o lugar da página


App(Shop(), pages={"home": home, "orders": orders}, layout=shell).run()
```

Num handler, `navigate("orders")` troca de página, `navigate(-1)` volta e `navigate(1)` refaz (os botões
laterais do mouse fazem o mesmo). Na view, `current_page()` diz
onde está. `to=` vale em `NavItem`, `Button`, `Link`, `MenuItem` e `NavLink`; no `Breadcrumb`, `to=True`.
`App(state, view)` continua igual.

## Várias janelas

```python
App(Notes(), view, windows={"inspector": inspector_view}, frameless=True).run()


def toggle(self):  # num handler
    close_window("inspector") if window_open("inspector") else open_window("inspector", title="Inspetor")
```

As janelas mostram o mesmo `State`: uma mudança atualiza todas. Toast, diálogo, foco e cópia vão para a janela
de onde veio o evento; o tema vai para todas; timer, `background` e menu falam com a principal. Fechar a
principal fecha todas. Com `frameless=True`, ponha uma `TitleBar` no topo. No `--web` há uma janela só e a
`TitleBar` vira uma barra com o título. Arrastar a janela de verdade ainda não tem teste automático.

## Exemplos

```bash
uv run python examples/counter.py
uv run python examples/todo.py --web
```

| Exemplo | Mostra |
|---|---|
| `ardor.showcase` (em `src/ardor/showcase/`) | a vitrine da lib, no estilo do site do shadcn: uma página por componente, demos com abas Preview e Código, tabela de propriedades, busca com Ctrl+K, personalização do tema ao vivo, páginas de Temas, Atalhos e Ajustes. `uv run ardor-demo` |
| `admin.py` | a Aurora, painel de loja completo para servir de ponto de partida: visão geral com métricas e gráficos, pedidos em `DataTable`, clientes com formulário validado, relatório em Markdown com diagrama, ajustes de aparência, Ctrl+K |
| `projects.py` | o Pilar, gestor de projetos: quadro `Kanban` com filtro e nova tarefa em `Drawer`, equipe com `TransferList` e campos com máscara, revisão de código com `Diff`, anexos com `FileUpload` e `Tour` de boas-vindas |
| `dashboard.py` | o Pinga: barra lateral recolhível, cartões, gráficos, tabela, diálogo, menu nativo, Ctrl+K, checagem periódica |
| `windows.py` | janela sem moldura com `TitleBar` e uma segunda janela (inspetor) no mesmo estado |
| `logs.py` | leitor de logs: abre arquivo, filtra por nível e texto, acompanha o arquivo crescendo, Ctrl+K (sem JS nem Html) |
| `counter.py` | o mínimo: botões, texto, `ThemeToggle` |
| `todo.py` | `Field`, `Checkbox` com o handler do item, filtro em `ToggleGroup`, `confirm`, atalho de teclado |
| `background.py` | `background` com progresso, handler `async`, `every` |
| `custom_html.py` | t-strings, `JsComponent`, CSS próprio |
| `gallery_layout.py` | todos os componentes de layout, conteúdo, sobreposição e gráficos |
| `gallery_inputs.py` | todos os de entrada e dados, com uma tabela de 50 mil linhas |
| `datatable.py` | `DataTable` com 5 mil pedidos: filtro, colunas, seleção, paginação, Badge por status e menu de ações |
| `embeds.py` | diagrama Mermaid, Markdown com bloco mermaid e mapa com marcadores |
| `charts.py` | painel só de gráficos: área, linha, barras, pizza, donut e radial |
| `painel.py` | painel denso no modo compacto: cartões com ação, mini estatísticas, pílulas de estado, formulário com dicas ⓘ, barra lateral com grupo e rodapé, busca, paleta agrupada, painel de aparência, atalhos (Ctrl+/), lista ordenável |

| | |
|---|---|
| ![Painel denso no tema escuro e modo compacto, com estatísticas e lista de servidores](docs/img/painel.png) `painel.py` | ![Leitor de logs com busca, filtro por nível e tabela de linhas](docs/img/logs.png) `logs.py` |
| ![Galeria de layout com abas, alerta, estatísticas, badges e cartões](docs/img/gallery_layout.png) `gallery_layout.py` | ![Galeria de entrada com campos, seleção, slider, calendário e paginação](docs/img/gallery_inputs.png) `gallery_inputs.py` |
| ![Lista de tarefas com checkbox e filtro Todas, Pendentes e Feitas](docs/img/todo.png) `todo.py` | ![Painel de loja com barra lateral, quatro cartões de métrica, gráfico de área e atividade recente](docs/img/admin.png) `admin.py` |
| ![Tabela de pedidos com filtro, seleção, status em Badge e paginação](docs/img/datatable.png) `datatable.py` | ![Painel de gráficos: área, linha, barras, pizza, donut e radial](docs/img/charts.png) `charts.py` |
| ![Gestor de projetos no tema escuro: quadro Kanban de quatro colunas com cartões, responsável e prazo](docs/img/projects.png) `projects.py` | ![Dashboard de servidores: barra lateral, cartões de estatística e cartões com gráfico de latência](docs/img/dashboard.png) `dashboard.py` |

Flags de linha de comando em qualquer app: `--web`, `--port N`, `--dev` (erros completos na tela e recarregar ao salvar: vigia os `.py` do projeto, mantém o estado quando
os campos do `State` não mudaram, recomeça com aviso quando mudaram, e segue na versão anterior se o arquivo
salvo tiver erro; as DevTools da janela só abrem com `ARDOR_DEVTOOLS=1`, porque ligam uma porta de depuração em localhost),
`--smoke SEGUNDOS` (abre, confere que montou e fecha), `--headless` (janela nativa sem aparecer na tela; com
`--web`, não abre o navegador), `--screenshot ARQUIVO.png` (abre sem aparecer, salva um print e fecha) e
`--size LxA`. Headless e print só no Linux com Qt. Os prints deste README saem de
`uv run python tools/screenshots.py`.

## Testar uma app

```python
from ardor.testing import Tester

t = Tester(App(Todo(), view))
t.type("entry", "Pão")  # pela key= ou pelo texto
t.click("Adicionar")
assert t.state.tasks[-1].title == "Pão"
```

## Empacotar (Linux)

Com PyInstaller, num venv com `pyardor[qt]` instalado. `--collect-data ardor` leva o renderizador junto:

```bash
pyinstaller --onedir --name minha-app --collect-data ardor minha_app.py
```

Testado com o `counter.py` (PyInstaller 6.22, PySide6 6.12): a pasta `dist/minha-app` roda sem Python
nem venv e abre a janela. O peso vem do Qt WebEngine (o Chromium embutido): 639 MB na pasta, 249 MB
em `tar.gz`. Empacotar no Windows e no macOS não foi testado.

## Fonte

A pilha padrão começa por Geist, a fonte do shadcn, e cai na do sistema quando ela não está instalada.
Para levar a fonte junto com a app, use `@font-face` em `css=` e, se quiser outra, troque o token:
`App(..., tokens={"font_sans": "Inter, system-ui, sans-serif"})` (há também `font_mono`).

## Desenvolvimento

```bash
uv sync --extra qt && npm install
uv run python tools/build.py      # junta frontend/ em src/ardor/static/
uv run ruff check && uv run ruff format --check && uv run ty check && uv run pytest -q && npm run lint
uv run pytest -m native -s        # janela nativa sem aparecer na tela; ARDOR_SHOW=1 mostra as janelas
```

## Desempenho

Medido na janela nativa (pywebview 6.2 + Qt WebEngine, Linux), do clique até o DOM mudar, 150 cliques
(`tests/native_driver.py`):

| Cenário | p50 | p95 |
|---|---|---|
| contador (troca um texto) | 3 ms | 5 ms |
| dashboard trocando de aba (remonta cartões ou tabela) | 11 ms | 12–15 ms |

Memória (RSS do processo e dos filhos do Qt WebEngine) e abertura com 500 servidores, comparando com
as variantes do Pinga medidas na mesma máquina (`pinga/tools/measure.py`, 2 rodadas cada):

| App | RSS | abrir e fechar |
|---|---|---|
| ardor, aba Tabela (32 nós; a tabela é virtual) | 571 MB | 0,5 s |
| ardor, aba Cartões (3.532 nós, 500 sparklines) | 616 MB | 0,6 s |
| Pinga V1 (pywebview + HTML à mão) | 737–750 MB | 0,9–1,9 s |
| Pinga V4 (FastAPI + navegador embutido) | 828–833 MB | 3,2 s |

O Pinga lê os 500 servidores de um SQLite e o ardor os gera na memória, então a diferença de abertura
é em parte isso; a de memória não.

Renderizador com o catálogo inteiro: `renderer.js` 158 KB (36 KB gzip) e `ardor.css` 77 KB (13 KB gzip).

## Decisões

O desenho completo, com as alternativas pesadas e as medições dos protótipos, está em
[`docs/design.md`](docs/design.md). As que moldam a lib:

| Decisão | Por quê |
|---|---|
| Estado e lógica só no Python: `State` congelado, rascunho por evento, view que faz `yield` | `if` e `for` comuns na view, sem `cond`/`foreach`; mexer no estado fora de um handler dá erro; dá para testar sem janela |
| A view roda inteira a cada mudança e o Python faz o diff por key | é mais simples que reatividade por campo e mediu 0,6 ms para ~300 nós e 7 ms para ~3000; `lazy()` corta subárvores caras |
| Renderizador em JS puro, sem React, Preact ou Solid | o diff já foi feito no Python; um VDOM ou sinais no JS refariam o mesmo trabalho |
| Janela nativa sem porta: `js_api` e `evaluate_js` do pywebview | nada escuta na rede; o NiceGUI, por exemplo, mantém um servidor mesmo no modo nativo |
| Modo web só com a stdlib (SSE + POST), em 127.0.0.1 com token por execução | o desenho previa WebSocket com Starlette num extra `pyardor[web]`; para um usuário local a stdlib basta e não há dependência a mais |
| `Select`, `Combobox`, menus e a paleta em JS próprio, sobre `<dialog>` e `popover` nativos | o desenho previa Zag.js e Floating UI; ficaram de fora por ser uma dependência a menos, e o MVP não precisava das máquinas de estado inteiras |
| Frontend sem etapa de Node: `tools/build.py` só junta `frontend/` em `static/` | quem usa a lib não precisa de Node (o desenho previa TypeScript com esbuild); o Node só serve ao Biome e para atualizar os ícones |
| Tema em variáveis CSS com os nomes do shadcn, geradas no Python, com checagem de contraste AA | componentes da lib e CSS do usuário leem as mesmas variáveis |
| HTML próprio com t-strings (PEP 750), com escape conforme o lugar | texto, atributo, `on*=` e URL escapados sem o usuário lembrar; é por isso que a lib pede Python 3.14 |
| Tabelas grandes fora da árvore: o JS pede fatias ao Python | 50 mil linhas com ~130 nós no DOM; fatia em 3,1 ms p50 no protótipo |
| Efeitos como funções soltas (`toast()`, `confirm()`), sem `self` nem `return` | funcionam igual num método do `State` ou numa função comum |
| Um evento por vez; `async def` grava o estado a cada `await`; erro descarta o rascunho | ordem garantida e estado nunca pela metade; se dois handlers `async` gravam o mesmo campo, vale o último |
| Handler de item de lista pelo próprio item: `on_change=item.toggle`, além de `value=item` | o item é achado pela identidade, sem lambda nem índice |

## Estado do projeto

Versão 0.0.31. No PyPI o pacote se chama `pyardor` (`pip install 'pyardor[qt]'`); o import é `ardor`. Histórico por versão no [`CHANGELOG.md`](CHANGELOG.md).

### O que já tem

- **Núcleo**: `State` com rascunho, view com `yield`/`with`, diff por key, `lazy()`, handlers síncronos e
  `async`, `background()`, `every()` e os efeitos listados em [Como funciona](#como-funciona).
- **196 nomes públicos**: todos os componentes das fases MVP e v1 do desenho e boa parte da fase "depois"
  (Calendar, DatePicker, Drawer, HoverCard, Menubar, Carousel, Tree, Log, gráficos), além de peças que o
  desenho deixava para o futuro, como a `SortableList`.
- **Dois modos**: janela nativa (pywebview, sem porta) e navegador (`--web`), com o mesmo código da app.
- **Desktop**: várias janelas no mesmo estado (`App(windows=...)`, `open_window`), janela sem moldura
  (`App(frameless=True)` + `TitleBar`), menu nativo com atalhos, diálogos de arquivo, controle da janela (`window()`), confirmar ao fechar, atalhos de
  teclado da app (`keys=`).
- **Animações**: entrada e saída no estilo do shadcn em diálogos, painéis, menus, dicas, listas e avisos;
  altura animada em `Accordion` e `Collapsible`; desligam no `Appearance` e com `prefers-reduced-motion`.
- **Realce de sintaxe** em `Code` e `Markdown`: python, js, json, bash, html, css, toml, yaml e sql.
- **Tema**: claro, escuro e sistema; tokens próprios; `Appearance` em tempo real; modo compacto; Geist.
- **Saídas de emergência**: `Html`, `Element`, `JsComponent`, `css=`/`js=` com o CSS do usuário em
  `@layer user`.
- **Testes**: `Tester` sem janela, 697 testes na rodada padrão e 16 na janela nativa (headless por padrão), que também medem digitação rápida
  (30 teclas seguidas, texto e cursor certos, nenhum eco atrasado), memória (2000 cliques: +94 KB no Python,
  DOM estável) e a
  latência.
- **Empacotamento** com PyInstaller testado no Linux, e 15 exemplos, cinco deles apps reais (`showcase/`, `admin.py`, `projects.py`, `dashboard.py` e
  `logs.py`).

### O que falta

- **Plataformas**: no CI a janela abre e os testes de clique passam no Linux (Qt WebEngine), no Windows (WebView2)
  e no macOS (WKWebView), e `--headless` e `--screenshot` funcionam nos três. Fora do Linux ficam sem teste: soltar
  arquivo com caminho real, segunda janela e empacotar. No Linux só o Qt WebEngine foi usado (WebKitGTK não).
  O modo celular do desenho (WebView dentro de um app Briefcase) não começou.
- **Publicação**: pacote no PyPI e CI.
- **Desktop**: bandeja e notificação do
  sistema (o pywebview não tem as duas últimas). Soltar arquivo na `FileDrop` está pronto e testado com eventos
  sintéticos, mas falta um teste com arrasto real do gerenciador de arquivos.
- **Limites conhecidos no código**: o
  `Input` manda cada tecla ao Python, a menos que receba `debounce=`; tabela virtual só com linhas de altura fixa; o modo web
  atende um usuário por processo, sem login.
- **Medição que o desenho pedia e ainda não foi feita**: teste com leitor de tela.

### Planos para o futuro

Nada disto está implementado. Fica registrado com o que cada item precisa.

- **Sites públicos, renderização no servidor e SEO.** A árvore já existe no Python antes de ir ao JS. Falta
  gerar o HTML dela no servidor (cada componente com a sua saída em HTML), o renderizador assumir essa
  página em vez de montar do zero, rotas com URL própria e as tags de SEO por página (título, descrição,
  Open Graph).
- **Servidor web para muitos usuários.** Hoje o `--web` atende um usuário por processo, em 127.0.0.1 e sem
  login. Falta uma `Session` por aba ou usuário, um gancho para a app plugar a autenticação, CSRF, limite de
  requisições e um jeito de fazer deploy (vários processos atrás de um proxy).
- **Celular com widgets nativos**, como o React Native. O protocolo é só JSON, então outra interface pode
  desenhar a mesma árvore com os widgets do sistema no lugar da WebView: um renderizador por plataforma, com
  um exemplo funcionando no celular. O visual shadcn teria que ser refeito com esses widgets. O caminho mais
  curto até o celular continua sendo a WebView dentro de um app (em [O que falta](#o-que-falta)).
- **Libs externas de JS e CSS.** Continua sem exigir JS, CSS ou Node de quem usa, mas quem quiser deve
  conseguir usar uma lib pronta (gráficos, editor de código, mapas). Hoje `js=`, `css=` e `JsComponent`
  aceitam só arquivo local ou código, que vão embutidos na página: não há `import` de pacote npm nem URL.
  Mermaid e Leaflet já funcionam assim, como pacotes extras (`pyardor[mermaid]`, `pyardor[map]`). Falta o
  mesmo caminho para uma lib qualquer escolhida por quem usa (módulos ES com import map, ou o bundle do
  pacote).

- **Criador de interfaces com agente**, dentro da vitrine. Um projeto é uma pasta de verdade, com
  `pyproject.toml` e `uv`. Três partes: um gerenciador de arquivos do projeto, um construtor que monta e
  edita telas e componentes com a lib e roda a app, e um chat com um agente de LLM que usa o mesmo
  construtor (criar, editar, rodar). Tudo o que o agente faz a pessoa também faz à mão, sem ele.

A lista longa de ideias para depois (DataGrid, Kanban, Chat, editor de código, geradores de formulário...)
está no apêndice B do [desenho](docs/design.md#apêndice-b-catálogo-completo-mapa).

Como escrever um componente: [`CONTRIBUTING.md`](CONTRIBUTING.md).
