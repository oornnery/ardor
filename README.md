# ardor

UI desktop em Python com o visual do shadcn/ui. A janela é do pywebview, sem servidor e sem porta, e a mesma
app também abre no navegador com `--web`. Você escreve o estado e a view em Python, e a lib cuida do resto: os
eventos chegam como handlers, a tela muda por diff.

![Dashboard de servidores feito com ardor: barra lateral, cartões de estatística e cartões com gráfico de latência](docs/img/dashboard.png)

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
- **Efeitos** (dentro de handlers): `toast`, `confirm`, `prompt`, `alert`, `background`, `every`, `stop_every`,
  `set_theme`, `copy`, `focus`, `scroll_to`, `open_file`, `save_file`, `pick_folder`, `set_title`, `window`,
  `quit_app`.
- **Seu HTML/CSS/JS**: `Html(t"<p>{nome}</p>")` escapa tudo que vem de `{...}` e só aceita função Python em
  `onclick=`; `App(css=[...], js=[...])`; `JsComponent` registra um tipo novo no renderizador
  (`examples/custom_html.py`). O CSS do usuário fica em `@layer user` e ganha do da lib sem `!important`.
- **Tema**: tokens do shadcn (`theme.py`), `theme="light" | "dark" | "system"`, `tokens={...}` para trocar
  cores; contraste abaixo de AA vira aviso no log.

## Componentes

Todos saem de `from ardor import ...` (127 nomes).

| Grupo | Componentes |
|---|---|
| Layout | `Row`, `Column`, `Grid`, `Span`, `Stack`, `Center`, `Spacer`, `Page`, `PageHeader` (título, descrição, ações e "‹ voltar"), `Sidebar` (`icon=`, `subtitle=`) + `SidebarGroup`/`SidebarFooter`, `NavItem`, `Split`, `Scroll`, `Tabs`, `Accordion`, `Collapsible`, `Separator`, `Header`, `StatusBar`, `Toolbar`, `Breadcrumb`, `AspectRatio`, `Carousel`, `NavigationMenu` + `NavGroup`/`NavLink` |
| Conteúdo | `Text` (`mono=`), `Heading`, `Card` (`icon=`, `meta=`) + `CardAction`/`CardFooter`, `Stat` (`size="sm"`, `dot=`), `Badge` (`dot=`), `Icon` (1951 ícones Lucide), `Avatar`, `Image`, `Link`, `Kbd`, `Code`, `Empty`, `Skeleton`, `Alert`, `Progress`, `Spinner`, `Timeline`, `Stepper` |
| Entrada | `Button`, `Input`, `TextArea`, `Number`, `Switch`, `Checkbox`, `RadioGroup`, `Slider` (valor ou faixa), `Toggle`, `ToggleGroup`, `Form` |
| Escolha | `Select`, `Combobox` (com busca, `multi=`), `Tags`, `Calendar`, `DatePicker` (popover com o calendário), `ColorPicker`, `InputOTP`, `Rating`, `SortableList` (arrastar ou ↑/↓ ordena; "+" põe o que ficou de fora) |
| Dados | `Table` + `TableColumn` (virtual, ordenação, seleção), `List`, `Pagination`, `Log`, `Tree` + `TreeItem` |
| Sobreposição | `Dialog`, `Sheet`, `Drawer` (arrastar fecha), `Popover`, `Tooltip`, `HoverCard`, `DropdownMenu`, `ContextMenu`, `Menubar` + `MenubarMenu`, `CommandPalette` (abre com Ctrl+K, grupos e rodapé de teclas), `MenuItem`, `MenuSeparator`, `MenuLabel` (título de grupo) |
| Moldura | `ThemeToggle` (a lua/sol do canto; `ThemeToggle(S.dark)` também grava o campo), `SearchButton` (campo do cabeçalho que abre a paleta), `Fab` (botão redondo no canto), `Shortcuts` (lista de atalhos por grupo), `Appearance` (modo, cor base, destaque, raio, escala e animações, ligado a um `Look`) |
| Gráficos | `Sparkline`, `LineChart`, `BarChart` (SVG gerado no Python) |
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

## Exemplos

```bash
uv run python examples/counter.py
uv run python examples/todo.py --web
```

| Exemplo | Mostra |
|---|---|
| `dashboard.py` | o Pinga: barra lateral recolhível, cartões, gráficos, tabela, diálogo, menu nativo, Ctrl+K, checagem periódica |
| `logs.py` | leitor de logs: abre arquivo, filtra por nível e texto, acompanha o arquivo crescendo, Ctrl+K (sem JS nem Html) |
| `counter.py` | o mínimo: botões, texto, `ThemeToggle` |
| `todo.py` | `Field`, `Checkbox` com o handler do item, filtro em `ToggleGroup`, `confirm`, atalho de teclado |
| `background.py` | `background` com progresso, handler `async`, `every` |
| `custom_html.py` | t-strings, `JsComponent`, CSS próprio |
| `gallery_layout.py` | todos os componentes de layout, conteúdo, sobreposição e gráficos |
| `gallery_inputs.py` | todos os de entrada e dados, com uma tabela de 50 mil linhas |
| `painel.py` | painel denso no modo compacto: cartões com ação, mini estatísticas, pílulas de estado, formulário com dicas ⓘ, barra lateral com grupo e rodapé, busca, paleta agrupada, painel de aparência, atalhos (Ctrl+/), lista ordenável |

| | |
|---|---|
| ![Painel denso no tema escuro e modo compacto, com estatísticas e lista de servidores](docs/img/painel.png) `painel.py` | ![Leitor de logs com busca, filtro por nível e tabela de linhas](docs/img/logs.png) `logs.py` |
| ![Galeria de layout com abas, alerta, estatísticas, badges e cartões](docs/img/gallery_layout.png) `gallery_layout.py` | ![Galeria de entrada com campos, seleção, slider, calendário e paginação](docs/img/gallery_inputs.png) `gallery_inputs.py` |
| ![Lista de tarefas com checkbox e filtro Todas, Pendentes e Feitas](docs/img/todo.png) `todo.py` | |

Flags de linha de comando em qualquer app: `--web`, `--port N`, `--dev` (erros completos na tela) e
`--smoke SEGUNDOS` (abre, confere que montou e fecha).

## Testar uma app

```python
from ardor.testing import Tester

t = Tester(App(Todo(), view))
t.type("entry", "Pão")  # pela key= ou pelo texto
t.click("Adicionar")
assert t.state.tasks[-1].title == "Pão"
```

## Empacotar (Linux)

Com PyInstaller, num venv com `ardor[qt]` instalado. `--collect-data ardor` leva o renderizador junto:

```bash
pyinstaller --onedir --name minha-app --collect-data ardor minha_app.py
```

Testado com o `counter.py` (PyInstaller 6.22, PySide6 6.12): a pasta `dist/minha-app` roda sem Python
nem venv e abre a janela. O peso vem do Qt WebEngine (o Chromium embutido): 639 MB na pasta, 249 MB
em `tar.gz`. Windows e macOS não foram testados.

## Fonte

A pilha padrão começa por Geist, a fonte do shadcn, e cai na do sistema quando ela não está instalada.
Para levar a fonte junto com a app, use `@font-face` em `css=` e, se quiser outra, troque o token:
`App(..., tokens={"font_sans": "Inter, system-ui, sans-serif"})` (há também `font_mono`).

## Desenvolvimento

```bash
uv sync --extra qt && npm install
uv run python tools/build.py      # junta frontend/ em src/ardor/static/
uv run ruff check && uv run ruff format --check && uv run ty check && uv run pytest -q && npm run lint
uv run pytest -m native -s        # abre janelas de verdade: cenários clicados pelo JS e medição de latência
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

Renderizador com o catálogo inteiro: `renderer.js` 120 KB (26 KB gzip) e `ardor.css` 55 KB (9 KB gzip).


Como escrever um componente: `CONTRIBUTING.md`. O desenho completo, com as decisões e as medições:
`docs/design.md`.

## Diferenças em relação ao desenho

- `Select`, `Combobox`, menus e a paleta são JS próprio, sem Zag nem Floating UI: menos uma dependência, e o MVP não precisava das máquinas de
  estado inteiras.
- O modo web usa só a stdlib: SSE para Python → JS e POST para JS → Python, em 127.0.0.1 com um token por
  execução. Um usuário por processo, sem login: não é para servir a outras pessoas.
- Handler de item de lista: além de `value=item`, vale `item.toggle` (o item é achado pela identidade).
