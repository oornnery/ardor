# Como escrever páginas da vitrine

Uma página por componente, num módulo por grupo em `pages/<grupo>.py`. Os grupos e os nomes que cada um cobre
estão em `registry.py` (`GROUPS`): é a lista do que falta escrever.

1. Se o grupo é novo, crie `pages/<grupo>.py`, importe-o em `pages/__init__.py` e ponha o sub-estado dele em
   `state.py` (`inputs: InputsState = InputsState()`). O estado das demos mora num `State` do próprio módulo.
2. Escreva cada exemplo como uma view pequena. O preview a desenha; a aba Código mostra o corpo dela:

   ```python
   def sizes(s):
       with Row():
           yield Button("Pequeno", size="sm")
           yield Button("Grande", size="lg")


   @docs("actions", "Button")
   def button(s):
       yield page("Button", "Dispara uma ação.", demo(sizes, "Tamanhos"), props={"size": "Altura."})
   ```

3. Regras: só componentes da lib (sem `Html` nem JS); o estado de uma demo vai no sub-estado do grupo
   (`s.inputs.name`, `Input(s.inputs.name)`), nunca em variável solta; handlers nomeados nesse `State`; a primeira
   demo é o exemplo principal e as outras variações (tamanhos, tons, estados, desabilitado); 3 a 6 demos por página.
   `demo(fn, width=22)` dá largura ao palco de campos. `props` mapeia parâmetro a descrição; tipo e padrão vêm da
   assinatura. Textos em português, nomes em inglês; descrições aceitam `código` em Markdown.
4. Sub-peças (`CardAction`, `MenuItem`...) ficam na página do pai: `page(..., also=("CardAction",))` e a lista
   `COVERED` do registro. `tests/test_showcase.py` falha se um nome público ficar fora dos grupos.

Fotografar (nunca abre janela):

```bash
SHOWCASE_PAGE=button SHOWCASE_THEME=dark SHOWCASE_TAB=code \
  uv run python examples/showcase --screenshot /tmp/button.png --size 1280x900
```

`SHOWCASE_COLLAPSED=1` começa com a barra recolhida e `SHOWCASE_OPEN=temas|atalhos|paleta` abre o flutuante.
`SHOWCASE_PAGE` é o slug (`button-group`, `text-area`...), `SHOWCASE_TAB` é `preview` ou `code`. Use uma altura maior
(`1280x2800`) para ver a página inteira.

Navegação e tema: link para outra página usa `to=` (`NavItem`, `Link`, `MenuItem`, `Breadcrumb(to=True)`); a página atual
é `current_page()`, sem campo no estado. O modo claro/escuro mora só em `Showcase.look.mode`: uma demo que mude o tema
usa `set_app_mode` (em `kit.py`) como handler, nunca `set_theme` direto.
