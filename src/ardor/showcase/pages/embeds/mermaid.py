"""The Mermaid page."""

from __future__ import annotations

from ardor import Mermaid, Select, TextArea

from ...components import demo, page
from ...registry import docs
from .state import EmbedsState

FLOW = """graph LR
    A[Order] --> B{In stock?}
    B -->|Yes| C[Pick]
    B -->|No| D[Restock]
    C --> E[Ship]
    D --> C"""


SEQUENCE = """sequenceDiagram
    participant U as User
    participant A as App
    participant B as Database
    U->>A: Clicks Save
    A->>B: INSERT order
    B-->>A: ok
    A-->>U: Success notice"""


STATES = """stateDiagram-v2
    [*] --> Draft
    Draft --> Review: submit
    Review --> Published: approve
    Review --> Draft: request changes
    Published --> [*]"""


GANTT = """gantt
    title Launch
    dateFormat YYYY-MM-DD
    section Product
    Prototype : done, 2026-12-01, 7d
    Testing   : active, 2026-12-08, 8d
    section Marketing
    Website   : 2026-12-12, 6d"""


DIAGRAMS = {"flow": FLOW, "sequence": SEQUENCE, "states": STATES, "gantt": GANTT}
DIAGRAM_OPTIONS = [("flow", "Flowchart"), ("sequence", "Sequence"), ("states", "States"), ("gantt", "Gantt")]


def mermaid_basic(s):
    yield Select(EmbedsState.diagram, DIAGRAM_OPTIONS, label="Diagram type")
    yield Mermaid(DIAGRAMS[s.embeds.diagram], label="Sample diagram")


def mermaid_live(s):
    yield TextArea(s.embeds.code, label="Mermaid code", rows=4, debounce=400)
    yield Mermaid(s.embeds.code.value, label="Diagram written by the user")


@docs("embeds", "Mermaid")
def mermaid(s):
    shown = (
        demo(
            mermaid_basic,
            "Default",
            "Flowchart, sequence, states, Gantt... Follows the light and dark theme.",
            width=48,
        ),
        demo(mermaid_live, "Live editing", "Invalid syntax shows the message in place of the diagram.", width=34),
    )
    yield page(
        "Mermaid",
        "Diagrams written as text (mermaid ships in the package and loads only when it appears).",
        *shown,
        props={
            "code": "The diagram text, in mermaid syntax.",
            "label": "Description for screen readers.",
        },
    )
