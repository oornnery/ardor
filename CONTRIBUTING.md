# Como a lib funciona por dentro (e como escrever um componente)

O desenho completo está em `docs/design.md`. Este arquivo é o contrato curto para quem mexe no código.

## Mapa

```text
src/ardor/
  state.py        State congelado, rascunho por evento, FieldRef (Dash.campo), Field, caminhos no estado
  tree.py         Node, Text, montagem da view (with/yield), bind(), lazy(), diff → patches
  session/        fila de eventos (1 por vez), handlers, async, background, timers, diálogos
  effects/        toast, confirm, prompt, background, every, open_file... (ContextVar do evento)
  app.py          App, Menu/Action, JsComponent, run() (nativo ou --web)
  html.py         Html (t-strings com escape) e Element
  theme.py        tokens do shadcn → variáveis CSS; contraste AA
  icons.py        Lucide (static/icons.json)
  testing.py      Tester: roda a app sem janela
  transport/      native.py (pywebview, sem porta) e web.py (stdlib: SSE + POST, 127.0.0.1 + token)
  components/     um arquivo por grupo; uma pasta quando o grupo tem vários (dataview/, blocks/)
  static/         GERADO por tools/build.py (não edite)
frontend/
  src/00-core.js  UI.kind, UI.build, patches, props comuns, tema, atalhos
  src/10-effects.js  toasts e diálogos prontos
  src/kinds/**/*.js  um arquivo por grupo de componentes (pasta quando tem vários)
  src/90-transport.js
  css/**/*.css    um arquivo por grupo, dentro de @layer components
```

## Um componente = 3 partes

### 1. Python (`src/ardor/components/<grupo>.py`)

```python
class Badge(Node):
    """Etiqueta curta. `tone` muda a cor."""

    kind = "badge"  # o nome do tipo no renderizador

    def __init__(self, text: str, *, tone: Tone = "default", **props: Any) -> None:
        super().__init__(text=text, tone=tone, **props)
```

- Props vão para `super().__init__(**props)` e precisam virar JSON. `None` some (o renderizador não recebe).
- Filhos: `super().__init__(*children, ...)`. Um contêiner aceita `with Card():` sozinho (vem de `Node`).
- Eventos: `self.on("click", on_click, value)`. `on_click=None` não liga nada. O renderizador só manda
  eventos que têm handler.
- Controle com valor: `current, setter = bind(target, kind="Slider")` e `self.on("change", on_change or setter,
  value)`. Assim funcionam `Slider(Dash.volume)`, `Input(s.name)` (Field) e `Slider(50, on_change=...)`.
- Ícone: `icon_svg(nome)` (de `..icons`) vira uma prop com o SVG interno; o JS desenha com `UI.icon(svg)`.
- Dados que não vão ao JS (linhas de tabela): `self.data = ...`. Um nó com `data` pode ter
  `slice_rows(start, end) -> {"rows": [...], "count": n}` (o JS pede fatias com `UI.transport.rows`) e
  `transform_event(name, data)` (troca o índice clicado pela linha antes do handler).
- Docstring curta com um exemplo de uso. Nomes em inglês, textos e comentários em português.

### 2. JS (`frontend/src/kinds/<grupo>.js`)

```js
UI.kind("badge", {
  leaf: true,                                   // true = o JS não põe filhos (o componente cuida)
  create(node) {                                // node = {id, t, p: props, c: filhos, on: eventos, k: key}
    const el = UI.h("span", `ui-badge ${node.p.tone}`, node.p.text);
    return el;
  },
  update(el, prop, value, node) {               // devolve true se tratou; senão o núcleo refaz o elemento
    if (prop === "text") { el.textContent = value ?? ""; return true; }
    if (prop === "tone") { el.className = `ui-badge ${value}`; return true; }
    return false;
  },
});
```

- Eventos: `UI.emit(el._node.id, "click", dados)`. Use `el._node.id` (não `node.id` capturado) dentro de
  listeners. Durante o `create` o `el._node` ainda não existe: ali use o `node` recebido.
- Onde os filhos entram: por padrão no próprio elemento; para outro lugar, `el._slot = interno`.
- Props comuns já tratadas pelo núcleo: `gap pad grow width height align justify hidden tooltip cls css`.
- Texto vindo do Python: sempre `textContent`, nunca `innerHTML` (só o `html` de t-string e os ícones da lib
  usam innerHTML).
- Helpers: `UI.h(tag, classe, texto)`, `UI.icon(svg, tamanho)`, `UI.size(v)`, `UI.field(node, controle)` (rótulo +
  descrição/erro), `UI.fieldHelp(wrap, props)`.
- Escreva para o motor Chromium/WebKit atual: `<dialog>`, atributo `popover`, `:has()`, CSS nesting não.

### 3. CSS (`frontend/css/<grupo>.css`)

- Tudo dentro de `@layer components { ... }`. Classes com prefixo `ui-`, e a classe base de um componente é só
  dele (`ui-pagination-item`, não `ui-page`): o build falha se a mesma `.ui-x {` aparecer em dois arquivos.
- Só variáveis do tema: `var(--primary)`, `var(--muted-foreground)`, `var(--border)`, `var(--radius)`,
  `var(--card)`, `var(--popover)`, `var(--accent)`, `var(--destructive)`, `var(--success)`, `var(--warning)`,
  `var(--info)`, `var(--ring)`, `var(--input)`, `var(--sidebar*)`. Nenhuma cor fixa.
- Visual do shadcn/ui: bordas de 1px `var(--border)`, raio `var(--radius)`, alturas 2rem/2.25rem/2.5rem,
  fonte 14px, foco com `outline: 2px solid var(--ring)`.

Depois de mexer em `frontend/`, rode `uv run python tools/build.py` (gera `src/ardor/static/`).

## Acessibilidade (obrigatório)

- Elemento nativo quando existe (`<button>`, `<input>`, `<dialog>`, `<details>`, `<progress>`).
- Teclado em tudo que é interativo: Tab chega, Enter/Espaço ativa, setas em listas/abas/sliders, Esc fecha.
- `role`/`aria-*` corretos (padrões WAI-ARIA: tabs, listbox, combobox, slider, switch, dialog, menu).
- Foco visível; quem abre um overlay devolve o foco ao fechar.

## Testes

```python
from ardor import App, State
from ardor.testing import Tester


def test_badge_changes_tone():
    t = Tester(App(S(), view))
    t.click("Trocar")
    assert t.find("status").props["tone"] == "success"
```

- `Tester` roda a app sem janela: `click`, `type`, `change`, `send(alvo, evento, dado)`, `press`, `answer`,
  `find(key ou texto)`, `texts()`, `state`, `patches`, `toasts`, `dialogs`.
- Teste o comportamento pela app inteira, não a construção do nó.

## Checagens

```bash
uv run ruff check && uv run ruff format --check   # lint e formato do Python
uv run ty check                                    # tipos
uv run pytest -q                                   # testes
npm run lint                                       # Biome no frontend/
uv run python tools/build.py --check               # static/ atualizado
```

Funções com menos de 50 linhas, arquivos com menos de 800. Comentários dizem o porquê.
