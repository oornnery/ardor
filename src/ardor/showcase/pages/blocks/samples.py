"""Sample data of the blocks pages."""

from __future__ import annotations

from ardor import Block

from ...data.media import PHOTO, sample_folder

DOC = (
    Block("t", "h1", "Sprint notes"),
    Block(
        "p",
        "paragraph",
        "Write in **blocks**: *italic*, `code` and [links](https://example.com) fit in each line.",
    ),
    Block("c", "callout", "Type / in an empty block to pick the type, or use # , - , 1. , [] , > and ---."),
    Block("h", "h2", "To do"),
    Block("k1", "todo", "Review the type menu", checked=True),
    Block("k2", "todo", "Drag a block by the handle on the left"),
    Block("l1", "bullet", "List items"),
    Block("l2", "bullet", "Tab indents, Shift+Tab outdents", indent=1),
    Block("q", "quote", "Whoever writes in blocks never loses their place."),
    Block("x", "code", 'def hello(name):\n    return f"Hello, {name}"', language="python"),
    Block("d", "divider"),
    Block("e", "paragraph", "The end."),
)

ZOOM = (
    Block("z1", "h1", "Project plan"),
    Block("z2", "toggle", "Design", open=True),
    Block("z3", "todo", "Sketch the screens", parent="z2"),
    Block("z4", "toggle", "Review", open=True, parent="z2"),
    Block("z5", "paragraph", "Pick one block, open its menu from the handle and choose Focus.", parent="z4"),
    Block("z6", "toggle", "Build", open=True),
    Block("z7", "bullet", "Backend first", parent="z6"),
    Block("z8", "bullet", "Then the page", parent="z6"),
    Block("z9", "paragraph", "The breadcrumb above the blocks goes back up."),
)
REPORT = (
    Block("r1", "h2", "Sales report"),
    Block("r2", "paragraph", "The chart below is a component of the app, drawn between two paragraphs."),
    Block("chart1", "view"),
    Block("r3", "columns", cols=2),
    Block("r4", "paragraph", "A view fits in a column too, next to its text.", parent="r3"),
    Block("chart2", "view", parent="r3", col=1),
    Block("r5", "paragraph", "Type / here and pick Insert chart."),
)
SYNCED = (
    Block("sy1", "h2", "Sprint 12"),
    Block("sy2", "toggle", "Ground rules", open=True),
    Block("sy3", "bullet", "Small changes, fast reviews.", parent="sy2"),
    Block("sy4", "bullet", "Nothing ships on Friday.", parent="sy2"),
    Block("sy5", "h2", "Sprint 13"),
    Block("sy6", "synced", ref="sy2"),
    Block("sy7", "paragraph", "The block above is a copy: edit its text there or in Sprint 12."),
    Block("sy8", "synced", ref="shared"),
)
SHARED = (Block("shared", "callout", "Support hours: 9 to 17, Monday to Friday."),)

AUDIO = str(sample_folder() / "tone.wav")  # made at start, like the sample PDF: the demo needs no network
VIDEO = str(sample_folder() / "clip.webm")
FILES = (
    Block("f1", "h2", "Attachments"),
    Block("f2", "file", name="Quarterly report.xlsx", size=48_213, src="/documents/quarterly-report.xlsx"),
    Block("f3", "pdf", name="Sample.pdf", size=2_480, src=str(sample_folder() / "sample.pdf")),
    Block("f4", "file", name="Release.zip", size=15_700_000, src="/documents/release.zip"),
    Block("f5", "h2", "Links and media"),
    Block(
        "f6",
        "bookmark",
        name="Example Domain",
        description="The app fills the title and the description: the editor never fetches the network.",
        src="https://example.com/",
    ),
    Block("f7", "audio", "A one-second tone", src=AUDIO),
    Block("f9", "video", "A two-second test pattern", src=VIDEO),
    Block("f10", "h2", "Equation"),
    Block("f11", "equation", r"x = \frac{-b \pm \sqrt{b^{2} - 4ac}}{2a}"),
    Block("f12", "paragraph", "Type `/` and pick a type; an empty one asks for a web address."),
)

PAGES = (  # (id, title, icon, path)
    ("roadmap", "Roadmap Q3", "file-text", "Projects/Atlas/Planning"),
    ("meeting-notes", "Meeting notes", None, "Team/2025/Weekly"),
    ("ideas", "Ideas", None, "Personal"),
    ("retro", "Retro", None, "Team/2025/Sprint 12/Retrospective"),
)
PEOPLE = (("ana", "Ana Souza, design"), ("bruno", "Bruno Lima, backend"), ("carla", "Carla Reis, product"))
TITLES = {pid: title for pid, title, *_ in PAGES}

NOTES = (
    Block("n1", "h1", "Weekly sync"),
    Block(
        "n2", "paragraph", "Talk to [@ana](mention:ana) about the [Roadmap Q3](page:roadmap): **two items** slipped."
    ),
    Block(
        "n3",
        "paragraph",
        "Select text to *format* it: ~~old plan~~, <u>underline</u>, ==highlight==, [new date](color:success), `code`.",
    ),
    Block("n4", "toggle", "Agenda", open=True),
    Block("n5", "todo", "Review the [Roadmap Q3](page:roadmap) draft", parent="n4"),
    Block("n6", "todo", "Plan the [retro](page:retro)", checked=True, parent="n4"),
    Block("n7", "h2", "Status"),
    Block(
        "n8",
        "table",
        rows=(("Area", "Owner", "State"), ("Design", "Ana", "Done"), ("Backend", "Bruno", "Late")),
        header=True,
    ),
    Block("n9", "image", "A caption goes here", src=PHOTO, width=50),
    Block("n10", "h2", "Two views"),
    Block("n11", "columns"),
    Block("n12", "paragraph", "Left column: what shipped.", parent="n11", col=0),
    Block("n13", "paragraph", "Right column: what is next, see [Ideas](page:ideas).", parent="n11", col=1),
)

GUIDE = (
    Block("g1", "h1", "Field guide"),
    Block("g2", "paragraph", "Edit a heading here and the outline beside it follows."),
    Block("g3", "h2", "Getting started"),
    Block(
        "g4", "paragraph", "Install the package, open a window and put a component in it. The first run is the slowest."
    ),
    Block("g5", "h3", "Install"),
    Block("g6", "paragraph", "One command, no build step on your side: the renderer ships with the library."),
    Block("g7", "h3", "First window"),
    Block("g8", "paragraph", "A state class, a view function and `App(...)`. That is the whole shape of an app."),
    Block("g9", "h2", "Everyday use"),
    Block("g10", "paragraph", "Handlers are named on the state class, so a click reads like a method call."),
    Block("g11", "h3", "Forms"),
    Block("g12", "paragraph", "A field bound to state writes by itself; use `on_change` only when you need the value."),
    Block("g13", "h2", "Going further"),
    Block("g14", "paragraph", "Pages, windows, shortcuts and the system tray all live in the same frame."),
    Block("g15", "paragraph", "That is the end of the guide."),
)

LOREM = (
    "A short paragraph so each section has some height to scroll through. It repeats on purpose: the point is the "
    "length. Keep scrolling and the highlighted item in the outline follows the heading at the top."
)
WIKI = (
    (
        "home",
        (
            Block("h1", "h1", "Home"),
            Block(
                "h2",
                "paragraph",
                "Start with the [Roadmap](page:roadmap) or collect loose thoughts in [Ideas](page:ideas).",
            ),
            Block("h3", "h2", "How this wiki works"),
            Block(
                "h4",
                "paragraph",
                "Type `[[` to link a page. Every link shows up as a backlink on the page it points to.",
            ),
            Block("h5", "h2", "Where things live"),
            Block("h6", "paragraph", LOREM),
            Block("h7", "h2", "Rules of thumb"),
            Block("h8", "paragraph", LOREM),
            Block("h9", "h2", "Next steps"),
            Block("h10", "paragraph", "Read the [Roadmap](page:roadmap) first."),
        ),
    ),
    (
        "roadmap",
        (
            Block("r1", "h1", "Roadmap"),
            Block(
                "r2",
                "paragraph",
                "What ships and when. Back to [Home](page:home); loose thoughts are in [Ideas](page:ideas).",
            ),
            Block("r3", "h2", "This quarter"),
            Block("r4", "bullet", "Notes app: outline, backlinks and previews"),
            Block("r5", "bullet", "Database views"),
            Block("r6", "h2", "Later"),
            Block("r7", "paragraph", LOREM),
            Block("r8", "h2", "Risks"),
            Block("r9", "paragraph", LOREM),
        ),
    ),
    (
        "ideas",
        (
            Block("i1", "h1", "Ideas"),
            Block("i2", "paragraph", "Anything goes. The good ones move to the [Roadmap](page:roadmap)."),
            Block("i3", "h2", "Maybe"),
            Block("i4", "paragraph", LOREM),
            Block("i5", "h2", "Not now"),
            Block("i6", "paragraph", LOREM),
        ),
    ),
)

OUTLINE_MD = """# Handbook

How the team works, in short.

## Setup

Clone the repository and run the checks once.

```python
print("hello")
```

## Daily flow

Pick a task, branch, push, review.

### Branches

Work lands on `dev`.

### Reviews

Small changes, fast answers.

## Releases

Each release is the next patch.

## Handbook

A repeated title gets its own id.
"""

REVIEW = (
    Block("h", "h2", "Interview notes"),
    Block("a", "paragraph", "Setup took **two days**, most of it waiting for access."),
    Block("b", "paragraph", "The team wants one place for the reports."),
    Block("c", "bullet", "Search finds the page but not the line"),
    Block("d", "bullet", "Export to a spreadsheet every Friday"),
)
