# Changelog

Versões marcadas com tags no git. Até a 0.0.4 o pacote se chamava `leve` (nome provisório).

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
