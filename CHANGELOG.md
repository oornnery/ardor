# Changelog

Versões marcadas com tags no git. Até a 0.0.4 o pacote se chamava `leve` (nome provisório).

## 0.0.31 (2026-12-20)

Novo:

- `BlockEditor`: editor de texto em blocos (parágrafo, títulos, listas, tarefa, citação, código, aviso,
  divisor), com menu `/`, atalhos de markdown, arrastar para reordenar e `blocks_to_markdown` /
  `markdown_to_blocks`.
- `DataGrid`: grade editável com tipo por coluna (`GridColumn`: texto, número, caixa, seleção, várias,
  data, link), teclado de planilha, intervalo, copiar e colar TSV; cada edição chega validada em `GridEdit`.
- `Whiteboard`: quadro infinito com formas, setas, lápis, texto, notas, pan, zoom e desfazer.
- `FlowEditor`: nós ligados por cabos (`FlowNode`, `FlowEdge`, `FlowChange`), minimapa, ligação por
  teclado, `palette=` para criar nós e `auto_layout`.
- `Graph`: grafo de forças em canvas (`GraphNode`), com lista por teclado ao lado.
- `ardor-demo`: a vitrine passou a ir dentro do pacote (`ardor.showcase`);
  `uvx --from "pyardor[qt] @ git+https://github.com/oornnery/ardor" ardor-demo` abre sem clonar.
  `uv run python examples/showcase` deixou de existir.
- Um tipo de componente pode definir `removed(el)` no JS: roda antes de o nó sair da página.
- No PyPI o pacote se chama `pyardor` (`ardor` não é aceito lá): `pip install 'pyardor[qt]'`. O import
  continua `import ardor`.
- CI de publicação: uma tag de versão monta e publica `pyardor`, `ardor-mermaid` e `ardor-leaflet` no PyPI
  por Trusted Publishing; pelo botão "Run workflow" publica-se um pacote só (`.github/workflows/publish.yml`).

Corrigido:

- `Select` e `Combobox` marcam a opção escolhida com um check (no múltiplo não dava para ver o que estava
  escolhido); o placeholder some quando há chips.
- `SortableList` arrasta por ponteiro: o arrastar nativo travava a janela Qt.
- `Calendar` e `DatePicker`: mês e ano usam o Select da lib, não o `<select>` do sistema.
- `Empty` dentro de `Card` não desenha a moldura tracejada.
- No modo web, uma alteração que o servidor recusa ou que não chega mostra um aviso em vez de sumir.

## 0.0.30 (2026-12-20)

Fecha o que a auditoria da 0.0.29 tinha deixado de fora.

Novo:

- Handler `async` em item de lista (`on_click=item.save`): grava a cada `await` e reencontra o item pela
  identidade se a lista mudar no meio; se o item sair da lista, o handler para com erro.
- `Input(mask=)` aceita uma tupla de máscaras, da menor para a maior; `phone` passa a aceitar fixo e celular,
  e há o atalho `cpf_cnpj`.
- `Drawer(content=)`: largura da coluna do conteúdo (`sm`, `md`, `lg`, `xl`, `full`).
- `TreeTable` sem `expanded` ligado a um campo abre e fecha sozinha na página.
- `Diff` diz no cabeçalho quando só o fim das linhas mudou (CRLF e LF, ou a quebra no fim do arquivo).

Segurança:

- Arquivo solto: o transporte nativo só entrega caminho que o sistema passou num arrasto de verdade; um
  `drop` forjado por script na página, com o caminho que quisesse, é ignorado.
- `Image` e `Avatar` recusam `src` em `localhost`, na rede interna ou com esquema que não seja `http(s)`,
  `file:` ou `data:image/…` (`trusted=True` libera); a imagem remota vai sem `Referer`.

## 0.0.29 (2026-12-20)

Revisão e auditoria independentes do que entrou desde a 0.0.25.

Novo:

- `Kanban(filter=)`: esconde cartões sem tirá-los dos dados; o `index` do movimento vale na coluna inteira.

Segurança:

- `highlight` (usado por `Code`, `Diff` e blocos de código do `Markdown`) sai sem destaque em linha acima de
  2 mil caracteres: uma linha enorme com aspas sem fechar travava a sessão por segundos.
- `Diff`: `difflib` com `autojunk` acima de 2 mil linhas e marca dentro da linha só até 200 caracteres por linha
  (8 mil linhas repetidas levavam 17 s; agora 0,03 s).
- `--dev` não liga mais as DevTools sozinho (abrem uma porta de depuração em localhost): use `ARDOR_DEVTOOLS=1`.
- Lista de escolhas vinda da página maior que as opções é recusada.

Corrigido:

- `FileUpload` e `ChatInput`: arquivo do sistema com `\` ou caractere invisível no nome travava a tela no
  desenho seguinte; lista do estado com mais de 10 arquivos também. `accept` não diferencia maiúsculas.
- `TimePicker`: `on_change` recebe um `time` já validado (antes, o texto cru); `step` que não divide 60
  desabilitava horas; valor recusado pelo Python volta ao anterior na tela.
- `Input(mask=)`: valor guardado sem pontuação é posto na máscara ao mostrar (antes levantava `ValueError`);
  Delete diante de um literal apaga o próximo dígito.
- `Tour`: Esc e setas funcionam depois de clicar no fundo; removido da árvore aberto, solta os ouvintes.
- `TreeTable`: com a seleção numa linha recolhida a tabela continua alcançável por Tab.
- `TransferList`: movimento recusado pelo Python volta atrás na tela; `value` repetido não duplica item.
- `Diff`: abrir uma dobra não perde o foco. `Kanban`: id que não é texto levanta `ValueError`; palavra longa
  quebra dentro do cartão. Submenu: o temporizador é cancelado quando o menu fecha.

## 0.0.28 (2026-12-20)

Novo:

- `TreeTable` (`TreeRow`): tabela com linhas em árvore, com as colunas da `Table` e o teclado do tree grid.
- Exemplo `examples/projects.py`: gestor de projetos com `Kanban`, `TransferList`, `Diff`, `FileUpload`,
  `TimePicker`, máscara e `Tour`.

Corrigido (achado ao montar o exemplo):

- `Kanban`: as colunas encolhem antes de o quadro rolar para o lado (quatro colunas cabem em 1280 px).
- `AvatarGroup`: as iniciais não ficam mais cobertas pelo vizinho; o "+N" recebe foco e mostra a dica.
- `TransferList`: os dois painéis ficam com a mesma altura e o título longo não quebra a linha.
- `DatePicker` e `TimePicker` não passam mais da célula numa `Grid` estreita.
- Tamanho de arquivo em MB com uma casa ("1,4 MB" em vez de "1 MB").

## 0.0.27 (2026-12-19)

Novo:

- `TimePicker`: hora digitada (`hh:mm`) ou escolhida em colunas roláveis; `step=`, `min=`/`max=`, `hour12=`,
  `seconds=`, `clearable=`. O estado guarda `datetime.time`.
- `Input(mask=)`: máscara de digitação (`0` dígito, `A` letra, `*` qualquer) e os atalhos `cpf`, `cnpj`,
  `phone`, `cep` e `date`; `unmask(texto)` devolve só letras e dígitos.
- `Diff`: diferença entre dois textos, unificada ou lado a lado, com destaque de sintaxe, trecho alterado
  marcado dentro da linha e blocos iguais recolhidos. Calculada no Python com `difflib`.
- `AvatarGroup`: avatares sobrepostos; os que passam de `max=` viram "+N" com os nomes na dica.

Corrigido:

- `Kanban`: rolar a página no meio do arrasto não desalinha mais o encaixe do cartão.

## 0.0.26 (2026-12-19)

Novo:

- `FileUpload`: área tracejada de soltar ou escolher arquivos, com a lista dos escolhidos; `accept=`,
  `max_size=` e `multiple=` conferidos no Python.
- `TransferList`: duas listas com marcar, buscar em cada lado e mover entre elas; teclado completo.
- `Kanban` (`KanbanColumn`, `KanbanCard`, `KanbanMove`): cartões arrastados dentro da coluna e entre colunas,
  por mouse ou teclado, com anúncio para leitor de tela.
- `Tour` (`TourStep`): passo a passo guiado que recorta o elemento do passo e põe um balão ao lado.
- `Drawer` ganhou `size=` (altura máxima) e `dismissable=False`, como `Dialog` e `Sheet`.

Corrigido:

- Submenu não fecha mais quando o mouse vai na diagonal até ele cruzando outros itens.
- Nome de anexo do `ChatInput` com `/`, `\`, `..` ou caractere de controle é recusado.

## 0.0.25 (2026-12-19)

Novo:

- `--headless` e `--screenshot` no Windows (janela fora da tela, print pelo WebView2) e no macOS (janela
  transparente, print pelo WKWebView). Antes só no Linux.
- CI no GitHub Actions: lint, tipos, `bandit`, `pip-audit`, pytest em Linux, Windows e macOS (Python 3.14 e
  3.15) e os testes de janela nos três.

Corrigido:

- `--web` demorava segundos para subir no macOS (busca reversa de DNS do servidor HTTP).
- Windows: o ouvinte de arquivo solto falhava ao registrar quando o WebView2 ainda não respondia.

## 0.0.24 (2026-12-19)

Segurança (auditoria):

- **Crítico, janela nativa:** a página chegava a `os.system` pela ponte do pywebview (`getattr` encadeado sobre o
  objeto `js_api`, sem barrar `_`). A ponte agora são três funções expostas pelo nome exato, sem objeto para
  percorrer.
- Link para fora (`Html`, `Element`) não navega mais dentro da janela da app, onde o site de destino receberia a
  ponte; abre no navegador do sistema. `<form action>` não envia.
- `Markdown`: cabeçalho e link com regex de custo cúbico e quadrático congelavam a app com 2 KB de texto; agora
  lineares.
- `Html`: valor dentro de uma tag fora de aspas (`class=item-{x}`, `href = {x}`, `<div {x}>`) levanta
  `ValueError`; ali o escape não impedia criar atributos.
- `Input`, `InputGroup` e `Switch` ligados a campo recusam valor de tipo errado vindo da página.
- Área de transferência só para a própria app (arquivo local).
- `--web`: recusa `Host` que não seja 127.0.0.1/localhost (DNS rebinding), `nosniff` e
  `frame-ancestors 'none'` nos estáticos, tempo limite por conexão, `Content-Length` negativo e token não ASCII
  tratados.
- `bandit` e `pip-audit` no grupo `dev`.

## 0.0.23 (2026-12-19)

Novo:

- `ChatInput`: anexos (`attachments=`, `on_attach=`, `on_remove=`) com clipe, colar imagem e arrastar arquivo;
  envia com anexo e texto vazio.
- `ChatMessage`: ações prontas `on_copy=`, `on_retry=`, `on_edit=` (mensagem do usuário vira campo) e
  `on_feedback=` com `feedback=`.
- `Chat`: botão para voltar ao fim; mensagem nova do usuário sempre leva ao fim.
- `ChatThinking` (raciocínio recolhível), `ChatTool` (chamada de ferramenta com estado, entrada e saída) e
  `ChatSuggestions` (chips de sugestão).

Corrigido:

- Fora do Linux a janela nativa importava Qt ao carregar a página; a liberação de rede e de área de
  transferência agora só roda no Qt.
- Tema claro: borda de checkbox e radio desmarcados (e desabilitados) visível; item de menu focado sem contorno
  duplo.

## 0.0.22 (2026-12-19)

Novo:

- Menus (`DropdownMenu`, `ContextMenu`, `Menubar`): `MenuSub` (submenu), `MenuCheck` (marcar sem fechar o menu),
  `MenuRadio` (escolha única) e ir ao item digitando a letra.
- `DataTable`: o menu da coluna lista os valores dela com caixas de marcar (um ou vários; `TableState.picks`) e
  mostra a ordem como dois ícones ao lado da busca. Mover a coluna é só arrastar: o cabeçalho tem alça de
  pontinhos, a coluna segue o ponteiro e as vizinhas deslizam. Saíram os itens "mover" do menu.
- `Table`: `facets=`, `picks=` e `on_picks=`.
- `Tooltip`: posicionado pela página (não é cortado, vira de lado sem espaço), `align=`, `delay=`, Esc fecha.
- `Dialog` e `Sheet`: `size=` e `dismissable=False`.
- `Input`: olho na senha, `clearable=`, `icon_right=`, `readonly=`, `max_length=`, `autocomplete=`.
  `InputGroup(debounce=)`.
- `RadioGroup`: `orientation="horizontal"` e descrição por opção. `ToggleGroup`: setas, Home e End.
- `Slider`: `show_value=` (valor sobre o cursor) e `orientation="vertical"`.
- `Select` e `Combobox`: grupos com rótulo, opção desabilitada, lista que acompanha `options`. `Select(size=,
  max_height=)`; `Combobox(allow_create=, loading=)`.
- `Calendar` e `DatePicker`: `mode="range"`, seletores de mês e ano, botão "Hoje", `first_day=`; o `DatePicker`
  aceita digitar `dd/mm/aaaa`. `ColorPicker`: campo para digitar o hex.
- `Tabs`: aba com ícone, aba desabilitada, `orientation="vertical"`, `variant="line"`.
- `Stepper`: `on_change=` (passos clicáveis), `orientation="vertical"`, `error=`.
- `Carousel`: pontos, arrastar, `autoplay=`. `Timeline`: ícone e tom por evento.
- `List`: `disabled=`, PageUp/PageDown e busca por letra.

Corrigido:

- Arrastar coluna da tabela usava o arrastar-e-soltar nativo, suspeito de travar a janela no Wayland; agora usa
  eventos de ponteiro.
- `Calendar` e `DatePicker` validam `min`/`max` no Python.

## 0.0.21 (2026-12-19)

Novo:

- Chat: `Chat` (rola e acompanha o fim, a menos que a pessoa suba para ler), `ChatMessage` (papéis `user`,
  `assistant` e `system`, Markdown com bloco de código, avatar, nome, hora, `pending=`, ações abaixo) e
  `ChatInput` (Enter envia, Shift+Enter quebra a linha, `loading=` troca enviar por parar com `on_stop=`).
- `DataTable`: segurar e arrastar um cabeçalho troca a coluna de lugar; o cabeçalho abre um menu com ordem
  crescente e decrescente, busca só naquela coluna, mover e ocultar. `TableState` ganha `order` e `filters`.
- `Table`: `order=`, `on_reorder=`, `filters=`, `on_filter=` e `on_hide=` (o mesmo cabeçalho, com o estado por
  conta da app).
- `Popover` e `DropdownMenu`: `side=` e `align=`; sem espaço no lado pedido o painel vira para o oposto.
- `Accordion(single=True)`: abrir uma seção fecha as outras.
- `Alert(on_close=)`: botão de fechar.
- `Progress(label=, show_value=)`: nome para leitor de tela e a porcentagem ao lado.
- `Tags`: vírgula e colar texto com vírgulas criam etiquetas; o texto digitado vira etiqueta ao sair do campo.

Corrigido:

- `Avatar`: imagem que não carrega cai para as iniciais.
- `Rating`: a seta para a esquerda chega a zero.
- `Log`: não puxa para o fim quando a pessoa subiu para ler.
- Campos: a ajuda e o erro ficam ligados ao controle por `aria-describedby`.

## 0.0.20 (2026-12-19)

Novo:

- `Tooltip(side=)`: `top` (padrão), `bottom`, `left` ou `right`.
- `navigate(1)` refaz o que o `navigate(-1)` voltou; os botões laterais do mouse (voltar e avançar) andam
  no histórico de páginas.
- Realce de sintaxe: bash marca o comando e as opções; python e js marcam chamadas e argumentos nomeados;
  palavra-chave ganha cor própria.
- Tudo o que se clica mostra o cursor de mão; barra de rolagem fina, na cor do tema.

Corrigido:

- Texto da janela nativa não dava para selecionar nem copiar (o pywebview desliga a seleção por padrão).
- O botão de copiar não copiava na janela nativa e soltava um erro do pywebview com o PySide6: o pedido de
  permissão da área de transferência agora é respondido pela lib.
- `Map` sem tiles e imagem por URL em branco na janela nativa: o Qt bloqueava a rede para página local.
- Toast: o tom vai num ícone colorido, sem a faixa na borda esquerda.
- `Tooltip` usa as cores de `--popover`, com borda, no claro e no escuro.
- `prompt()`: o campo usa a caixa padrão do `Input`; um `Input` dentro de `Dialog` não ganha borda dupla.
- `CommandPalette` com altura máxima de 26rem e campo de busca mais baixo.
- Desabilitado visível em `Input`, `Number`, `TextArea`, `DatePicker`, `Slider` (trilho) e `SortableList`;
  `Checkbox` e `Radio` desmarcados têm fundo no escuro.
- Código em linha no título de `Alert`, `Banner` e outras descrições ganha o fundo de código.
- Rótulo da linguagem alinhado com o botão de copiar no bloco de código.
- Vitrine: demos do `Popover` (o controle muda uma camada visível) e do `JsComponent` (centralizada).

## 0.0.19 (2026-12-19)

Novo:

- Transições de entrada e saída (fade, zoom, deslizar) em `Dialog`, `Sheet`, `Drawer`, `Popover`, menus,
  `HoverCard`, `Tooltip`, `Select`, `Combobox`, `CommandPalette`, toast, `Alert` e `Banner`; altura animada em
  `Accordion` e `Collapsible`; fade na troca de aba e de página; `Sidebar` com largura animada. Variáveis
  `--duration-fast`, `--duration-base`, `--duration-slow` e `--ease-out`. Um tipo JS próprio sai animado com
  `leave: true`.
- Realce de sintaxe: python mais rico (decorador, nome de função, constantes, f-string) e html, css, toml,
  yaml e sql. `true`, `false` e `None` passam da classe `tk-k` para `tk-b`.
- Vitrine: 35 demos passam a funcionar de verdade (estado muda, resultado aparece).
- No modo dev, patch para um nó que não existe avisa no console.

Corrigido:

- `Table` e `DataTable`: as linhas vão até a borda; sem divisórias soltas no cabeçalho.
- Links em `Alert`, `Banner` e outras descrições usam a cor primária.
- `Page(height=)` vale dentro de uma `Column`; gatilho do `DatePicker` alinhado à esquerda; reticências do
  `Pagination` centralizadas; `Combobox` com a seta do `Select`; `Tags` desabilitado esmaece; `Toolbar` segue o
  alinhamento do pai; `InputGroup` na altura do `Input`; espaço do `Fieldset`; botão contorno no escuro.
- O item ativo da barra lateral não fica mais atrás do rodapé preso.
- O aviso `qt.qpa.wayland.textinput` do Qt fica calado.

## 0.0.18 (2026-12-19)

Quebra de API:

- `Sidebar(on_toggle=)` e o botão interno saem: ponha `SidebarTrigger(S.collapsed)` no cabeçalho.

Novo:

- Várias janelas no mesmo estado: `App(windows={...})`, `open_window`, `close_window`, `window_open`.
- Janela sem moldura: `App(frameless=True)` e `TitleBar`; `window("toggle_maximize")`.
- `SidebarTrigger`; a barra recolhida mostra o logo; `SidebarFooter` fica preso no fim.
- `Kbd("Ctrl+K")` desenha uma tecla por chip com "+", também em menus, paleta e `SearchButton`.
- `Popover(open=, variant=, size=)`.
- Vitrine: temas e atalhos viram flutuantes; Atalhos e Ajustes no fim da barra.

Corrigido:

- Depois de abrir uma `DataTable`, toda página seguinte ficava vazia: as linhas usavam o atributo `data-id`
  dos nós e a limpeza apagava nós vivos.
- `Page` volta ao topo ao trocar de página.
- Os patches saem antes das ações (`navigate`, `open_window`), na ordem certa.
- A página `raw` da vitrine abre.

## 0.0.17 (2026-12-19)

Quebra de API:

- `Split` removido: use `Resizable(a, b, sizes=(68, 32), minimum=..., orientation=...)`.
- `ItemActions`, `ItemContent`, `ItemDescription`, `ItemMedia` e `ItemTitle` deixam de ser públicos:
  `Item(title=, description=, media=, actions=)` cobre.

Novo:

- `Fit({0: estreito, 720: largo})`: troca o arranjo pela largura do próprio contêiner.
- `--dev` recarrega ao salvar, mantendo o estado quando os campos do `State` não mudaram.
- Soltar arquivo na `FileDrop` (nativo); `Tester.drop`.
- Markdown em linha no título e na descrição de `Empty`, `PageHeader`, `Dialog`, `Sheet`, `Drawer` e `Item`.

Corrigido:

- `Input` e `TextArea`: um eco atrasado do Python não reescreve mais o campo em digitação muito rápida.
- Vazamento de ~0,3 KB por mensagem no transporte nativo (o `evaluate_js` do pywebview guarda um callback
  por chamada); agora usa `run_js`.

## 0.0.16 (2026-12-19)

- `Button(to=)` navega para uma página (`to=-1` volta).
- `ThemeToggle(on_change=)`: roda depois de trocar o tema e recebe "light" ou "dark".
- `Appearance(on_change=)` recebe o `Look` já validado (antes vinha o dicionário cru da página).

## 0.0.15 (2026-12-19)

- `Separator(orientation="vertical")`, `Avatar(size=)`, `ToggleGroup(required=True)`.
- Descrições aceitam Markdown em linha (código, negrito, itálico, link http/https/mailto) em `Alert`,
  `Switch`, `Card`, `Fieldset`, `InputGroup` e nos campos de formulário. Texto sem marcação sai igual.
- A barra lateral rola até o item ativo.
- `width=`/`height=` como texto só de dígitos (`"18"`) valem como número.
- Vitrine: navegação por `to=`, tema com uma fonte só, página própria do efeito `alert`.

## 0.0.14 (2026-12-19)

- Vitrine da lib em `examples/showcase`: 127 páginas (todos os componentes e efeitos), demos com Preview e
  Código, tabela de propriedades, Ctrl+K, tema ao vivo.
- `current_page()` funciona dentro de handler.
- `Markdown` sem margem sobrando no começo e no fim.
- Arquivos grandes do renderizador e dos gráficos divididos por assunto, sem mudar comportamento.

## 0.0.13 (2026-12-19)

- Páginas declaradas: `App(pages=, layout=, start=)`, `Outlet`, `navigate`, `current_page`; `to=` em `NavItem`,
  `Link`, `MenuItem`, `NavLink` e `Breadcrumb`. `admin.py` usa.
- Handler `async` funciona em sub-estados.
- `debounce=` em `Input` e `TextArea`.
- Gráficos largos: texto e traço ficam do tamanho normal em vez de crescer com a largura.

## 0.0.12 (2026-12-19)

- `LineChart`, `AreaChart` e `BarChart` com `aspect=` (largura:altura): gráfico mais baixo em cartão largo.
- `Header` sem título: as ações ocupam a linha e `Spacer()` empurra o resto para a direita.
- `Appearance(heading=False)` tira o título do painel.
- `Skeleton` visível no tema claro.
- Diagramas `Mermaid` com as cores e a fonte do tema, no claro e no escuro.

## 0.0.11 (2026-12-19)

- `Banner`, `Fieldset`, `DescriptionList`, `RelativeTime` e `FileDrop` (clique abre o diálogo de arquivo).
- Corrigido o cenário nativo da galeria de entrada, quebrado pelas abas da 0.0.10.

## 0.0.10 (2026-12-19)

- Exemplo `admin.py`: painel de loja completo (visão geral, pedidos, clientes, relatório, ajustes).
- Exemplos polidos por print nos dois temas; galerias divididas em abas; `logs.py` ignora as opções da lib.
- Prints novos em `docs/img` (`admin`, `datatable`, `charts`).

## 0.0.9 (2026-12-19)

- `Mermaid` e `Map` (+ `Marker`), com as libs em pacotes extras: `ardor[mermaid]`, `ardor[map]`, `ardor[all]`.
  O pacote base não leva mermaid nem Leaflet; a lib carrega só quando o componente aparece.
- O bloco ` ```mermaid ` do `Markdown` vira diagrama.
- Repositório vira um workspace do uv com `packages/ardor-mermaid` e `packages/ardor-leaflet`.

## 0.0.8 (2026-12-19)

- `DataTable` + `TableState`: a tabela pronta do shadcn (filtro, menu de colunas, ordenação, seleção com
  checkbox, paginação, ações por linha); filtro e ordenação rodam no Python.
- `TableColumn` com `format=` (number, money, percent, date, datetime ou função), `align=` e `badge=`;
  colunas redimensionáveis; exemplo `datatable.py`.

## 0.0.7 (2026-12-19)

- Gráficos no padrão do shadcn: `AreaChart`, `PieChart` (com `donut=`) e `RadialChart` novos; `LineChart` e
  `BarChart` com várias séries, `legend=`, tooltip, `horizontal=` e `stacked=`; cores `--chart-1..5`;
  exemplo `charts.py`.
- `ButtonGroup`, `InputGroup`, `Item` + `ItemGroup` e `Resizable`.
- Efeitos `choose` e `cancel` (`background` devolve a chave da tarefa); `App(on_close=, confirm_close=)`.
- Testes nativos rodam sem aparecer na tela (`ARDOR_SHOW=1` mostra as janelas).

## 0.0.6 (2026-12-19)

- Modo headless: `--headless` roda a janela nativa sem aparecer e `--screenshot ARQUIVO.png` salva um print e
  fecha (Linux com Qt); `--size LxA`; `tools/screenshots.py` refaz os prints do README.
- `Markdown`: subconjunto seguro, convertido no Python (títulos, listas, citação, links http/https/mailto,
  blocos de código).
- `Code(lang=)` com destaque de sintaxe para python, js, json e bash, e botão de copiar.
- README com arquitetura (mermaid), decisões, estado do projeto e planos para o futuro; prints dos exemplos.

## 0.0.5 (2026-12-18)

- Nome definitivo: a lib passa de `leve` para `ardor` (pacote, imports, `ARDOR_NO_BROWSER`, cabeçalho
  `X-Ardor-Token`, `ardor.css`).
- Arquivo `LICENSE` (MIT) e este changelog.

## 0.0.4 (2026-12-18)

- Moldura do app: `Appearance`/`Look` (modo, cor base, destaque, raio, escala, animações), `SearchButton`,
  `CommandPalette` com grupos, `Shortcuts`, `Fab`, `SortableList`, `Select` com `dot:<tom>`.
- Sidebar com logo, `SidebarGroup` e `SidebarFooter`; destaques com contraste AA nos dois modos.
- `ThemeToggle` (lua/sol) e todos os exemplos com ele no cabeçalho; tarefas com checkbox e filtro.

## 0.0.3 (2026-12-18)

- `Calendar`, `DatePicker` com popover, `Drawer`, `HoverCard`, `Menubar`, `NavigationMenu` e `Carousel`.
- Modo compacto (`App(density="compact")`) e peças de painel denso: `Card` com `icon=`/`meta=`, `CardAction`,
  pontos de estado em `Badge`/`Stat`, dica `info=` em todo campo, `PageHeader`.
- Exemplo `painel.py`.

## 0.0.2 (2026-12-18)

- Visual fiel ao shadcn/ui (medidas, foco, checkbox/radio/slider desenhados, ícones Lucide no lugar de
  caracteres) e correções de espaçamento.
- Teclado no padrão shadcn (Ctrl+K, foco no modal, atalhos fora de campos), fonte Geist e receita de
  empacotamento no Linux.
- Sidebar recolhível no modo ícone e exemplo `logs.py`.

## 0.0.1 (2026-12-17)

- MVP: estado congelado com rascunho por evento, view com `yield`/`with`, diff por key, handlers async.
- Transportes: janela nativa do pywebview (sem porta) e modo navegador com a stdlib (`--web`).
- 74 componentes com visual shadcn, HTML próprio com t-strings, tema com aviso de contraste e ícones Lucide.
- `Tester` para testar apps sem janela e testes ponta a ponta na janela nativa (`pytest -m native`).
