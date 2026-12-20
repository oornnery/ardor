"""O registro da vitrine: os grupos, quais componentes cada um cobre e as páginas já escritas.

Uma página se registra com `@docs("actions", "Button")` (ver `kit.py`). O que ainda não tem página aparece
nos cartões do Início como "faltam"; a barra lateral, a busca (Ctrl+K) e o anterior/próximo só listam o que existe.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Group:
    key: str
    title: str
    icon: str
    blurb: str
    names: tuple[str, ...]  # todos os componentes (ou funções) do grupo, na ordem da barra lateral


GROUPS: dict[str, Group] = {
    g.key: g
    for g in (
        Group(
            "actions",
            "Ações",
            "mouse-pointer-click",
            "Botões, toggles e links: o que o usuário aciona.",
            ("Button", "ButtonGroup", "Toggle", "ToggleGroup", "Link", "Fab"),
        ),
        Group(
            "inputs",
            "Entrada",
            "text-cursor-input",
            "Campos de texto, números, caixas, seletores e formulário.",
            (
                "Input",
                "TextArea",
                "Number",
                "InputGroup",
                "Checkbox",
                "RadioGroup",
                "Switch",
                "Select",
                "Slider",
                "Fieldset",
                "Form",
            ),
        ),
        Group(
            "choice",
            "Escolha",
            "list-checks",
            "Busca, datas, cores, etiquetas e listas ordenáveis.",
            (
                "Combobox",
                "Tags",
                "Calendar",
                "DatePicker",
                "TimePicker",
                "ColorPicker",
                "InputOTP",
                "Rating",
                "SortableList",
                "TransferList",
            ),
        ),
        Group(
            "layout",
            "Layout",
            "layout-panel-left",
            "Linhas, colunas, grades, barras, abas e painéis.",
            (
                "Row",
                "Column",
                "Grid",
                "Stack",
                "Center",
                "Spacer",
                "Page",
                "PageHeader",
                "Sidebar",
                "SidebarTrigger",
                "NavItem",
                "Resizable",
                "SidePanel",
                "Fit",
                "Scroll",
                "Tabs",
                "Accordion",
                "Collapsible",
                "Separator",
                "Header",
                "StatusBar",
                "Toolbar",
                "Breadcrumb",
                "AspectRatio",
                "Carousel",
                "NavigationMenu",
            ),
        ),
        Group(
            "content",
            "Conteúdo",
            "file-text",
            "Texto, cartões, etiquetas, avisos, progresso e listas visuais.",
            (
                "Text",
                "Heading",
                "Card",
                "Stat",
                "Badge",
                "Icon",
                "Avatar",
                "Image",
                "Kbd",
                "Code",
                "Diff",
                "Markdown",
                "Empty",
                "Skeleton",
                "Alert",
                "Banner",
                "Progress",
                "Spinner",
                "Timeline",
                "Stepper",
                "Item",
                "DescriptionList",
                "RelativeTime",
            ),
        ),
        Group(
            "data",
            "Dados",
            "table",
            "Tabelas, listas, paginação, logs e árvores.",
            ("DataTable", "DataGrid", "Table", "List", "Pagination", "Log", "Tree", "TreeTable"),
        ),
        Group(
            "board",
            "Quadros",
            "kanban",
            "Quadro de cartões que se arrastam e passo a passo guiado sobre a página.",
            ("Kanban", "Tour", "Whiteboard"),
        ),
        Group(
            "blocks",
            "Editor",
            "file-text",
            "Editor de texto em blocos: títulos, listas, tarefas, citação, código e aviso.",
            ("BlockEditor",),
        ),
        Group(
            "flow",
            "Fluxo e grafo",
            "git-branch",
            "Editor de fluxo de nós ligados por cabos e grafo interativo de notas.",
            ("FlowEditor", "Graph"),
        ),
        Group(
            "chat",
            "Chat",
            "message-square",
            "Conversa, mensagens e o campo de envio.",
            ("Chat", "ChatMessage", "ChatInput"),
        ),
        Group(
            "overlay",
            "Sobreposição",
            "layers",
            "Diálogos, painéis, menus, dicas e a paleta de comandos.",
            (
                "Dialog",
                "Sheet",
                "Drawer",
                "Popover",
                "Tooltip",
                "HoverCard",
                "DropdownMenu",
                "ContextMenu",
                "Menubar",
                "CommandPalette",
            ),
        ),
        Group(
            "chrome",
            "Moldura",
            "app-window",
            "Peças da moldura de uma app: tema, busca, atalhos e aparência.",
            ("ThemeToggle", "SearchButton", "Shortcuts", "Appearance", "FileDrop", "FileUpload", "TitleBar"),
        ),
        Group(
            "charts",
            "Gráficos",
            "chart-column",
            "SVG gerado no Python, com as cores do tema.",
            ("Sparkline", "LineChart", "AreaChart", "BarChart", "PieChart", "RadialChart"),
        ),
        Group("embeds", "Externos", "puzzle", "Componentes com lib de fora (extras opcionais).", ("Mermaid", "Map")),
        Group(
            "effects",
            "Efeitos",
            "zap",
            "Funções soltas que um handler chama: avisos, diálogos, janela, tempo.",
            (
                "toast",
                "confirm",
                "prompt",
                "choose",
                "alert",
                "background",
                "every",
                "cancel",
                "stop_every",
                "navigate",
                "current_page",
                "Outlet",
                "set_theme",
                "set_title",
                "window",
                "open_window",
                "copy",
                "focus",
                "scroll_to",
                "open_file",
                "save_file",
                "pick_folder",
                "open_path",
                "quit_app",
                "lazy",
            ),
        ),
        Group(
            "custom",
            "Próprios",
            "code",
            "As saídas de emergência: seu HTML, seus elementos, seu JS.",
            ("Html", "Element", "JsComponent", "raw"),
        ),
    )
}

# Peças que moram na página de outro componente (a página do pai mostra todas).
COVERED: dict[str, str] = {
    "Span": "Grid", "CardAction": "Card", "CardFooter": "Card", "SidebarGroup": "Sidebar",
    "SidebarFooter": "Sidebar", "InputGroupAddon": "InputGroup", "ItemGroup": "Item",
    "MenuItem": "DropdownMenu", "MenuLabel": "DropdownMenu", "MenuSeparator": "DropdownMenu",
    "MenuSub": "DropdownMenu", "MenuCheck": "DropdownMenu", "MenuRadio": "DropdownMenu",
    "MenubarMenu": "Menubar", "NavGroup": "NavigationMenu", "NavLink": "NavigationMenu", "TableColumn": "Table",
    "TableState": "DataTable", "ChatThinking": "ChatMessage", "ChatTool": "ChatMessage",
    "ChatSuggestions": "Chat", "TreeItem": "Tree", "TreeRow": "TreeTable", "Marker": "Map", "Look": "Appearance",
    "close_window": "open_window", "window_open": "open_window",
    "AvatarGroup": "Avatar",
    "reveal_path": "open_path", "focus_window": "window", "keep_open": "quit_app", "ScrollEvent": "Scroll",
    "unmask": "Input",
    "FlowNode": "FlowEditor", "FlowEdge": "FlowEditor", "FlowChange": "FlowEditor", "auto_layout": "FlowEditor",
    "GraphNode": "Graph",
    "GridColumn": "DataGrid", "GridEdit": "DataGrid",
    "Block": "BlockEditor", "blocks_to_markdown": "BlockEditor", "markdown_to_blocks": "BlockEditor",
    "KanbanCard": "Kanban", "KanbanColumn": "Kanban", "KanbanMove": "Kanban", "TourStep": "Tour",
    "Shape": "Whiteboard",
}  # fmt: skip
# Nomes públicos que não são componentes (a base da lib).
INFRA = frozenset({"App", "Menu", "State", "Field", "FieldRef", "FrozenStateError", "Node"})


# As páginas que não são de um componente: (título, ícone).
FIXED: dict[str, tuple[str, str]] = {
    "inicio": ("Início", "house"),
    "ajustes": ("Ajustes", "settings"),
}


@dataclass(frozen=True, slots=True)
class Doc:
    slug: str
    name: str
    group: str
    view: Callable[[Any], Any]


DOCS: dict[str, Doc] = {}


def slugify(name: str) -> str:
    """`ButtonGroup` → `button-group`; `set_theme` → `set-theme`."""
    return re.sub(r"(?<!^)(?=[A-Z])", "-", name).replace("_", "-").lower()


def slug_of(name: str) -> str:
    """O slug de uma página. Uma função (minúscula) que só difere de um componente na caixa (`alert`, `Alert`)
    ganha o sufixo `-effect`: `alert-effect`."""
    slug = slugify(name)
    taken = any(n != name and slugify(n) == slug for g in GROUPS.values() for n in g.names)
    return f"{slug}-effect" if taken and name.islower() else slug


def docs(group: str, name: str) -> Callable[[Callable[[Any], Any]], Callable[[Any], Any]]:
    """Registra a view como a página do componente `name`, no grupo `group`."""
    if name not in GROUPS[group].names:
        raise ValueError(f"{name!r} não está na lista do grupo {group!r} (registry.py)")

    def register(view: Callable[[Any], Any]) -> Callable[[Any], Any]:
        doc = Doc(slug_of(name), name, group, view)
        if doc.slug in DOCS:
            raise ValueError(f"a página {name!r} já foi registrada")
        DOCS[doc.slug] = doc
        return view

    return register


def ordered(group: str | None = None) -> list[Doc]:
    """As páginas registradas, na ordem dos grupos e da lista de nomes de cada um."""
    by_name = {d.name: d for d in DOCS.values()}
    keys = [group] if group else list(GROUPS)
    return [by_name[n] for k in keys for n in GROUPS[k].names if n in by_name]


def neighbours(slug: str) -> tuple[Doc | None, Doc | None]:
    """(anterior, próxima) de uma página de componente, na ordem da barra lateral."""
    seq = ordered()
    index = next((i for i, d in enumerate(seq) if d.slug == slug), None)
    if index is None:
        return None, None
    return (seq[index - 1] if index else None), (seq[index + 1] if index + 1 < len(seq) else None)


def all_slugs() -> list[str]:
    """Todas as páginas na ordem de andar com Alt+←/→: o início, os componentes e, por último, os ajustes."""
    first, *rest = FIXED
    return [first, *(d.slug for d in ordered()), *rest]
