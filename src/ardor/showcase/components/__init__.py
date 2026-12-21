"""The showcase's own reusable pieces. Pages import from here, never from a sibling page."""

from .demo import Demo, demo
from .intro import intro
from .page import page
from .props import fmt_type, props_table
from .prose import prose
from .style import BOX, FRAME, READING, STAGE
from .theme import reset_look, set_app_mode
from .ui_state import DemoUi

__all__ = [
    "BOX",
    "FRAME",
    "READING",
    "STAGE",
    "Demo",
    "DemoUi",
    "demo",
    "fmt_type",
    "intro",
    "page",
    "props_table",
    "prose",
    "reset_look",
    "set_app_mode",
]
