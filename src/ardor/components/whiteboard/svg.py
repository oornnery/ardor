"""SVG export of `Whiteboard` shapes: a standalone document, no CSS variables, scripts or external resources."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from html import escape
from typing import Any

from ...l10n import t
from .connect import snap_connectors

# Theme tokens as hex (SVG files opened elsewhere have no CSS variables; hex works in every renderer).
PALETTE = {
    "light": {
        "background": "#ffffff",
        "foreground": "#0a0a0a",
        "muted": "#737373",
        "border": "#e5e5e5",
        "default": "#0a0a0a",
        "primary": "#171717",
        "destructive": "#e7000b",
        "success": "#16864a",
        "warning": "#bf7a00",
        "info": "#2d73c9",
    },
    "dark": {
        "background": "#0a0a0a",
        "foreground": "#fafafa",
        "muted": "#a1a1a1",
        "border": "#2b2b2b",
        "default": "#fafafa",
        "primary": "#e5e5e5",
        "destructive": "#ff6467",
        "success": "#3fc97a",
        "warning": "#f1b434",
        "info": "#69a9ee",
    },
}
ARROW = 14  # length of the arrow tip, as the board draws it
CHAR_W = 8.5  # average width of a letter, as the board estimates it
LINE_H = 21
TITLE_H = 24  # height of the strip of a frame title, above its top edge
PAD_X, PAD_Y = 12, 8  # inner padding of a markdown card, as the board draws it
FILE_ICON = 16  # side of the icon of a file card; the name starts after it and an 8 unit gap
FILE_PATHS = (
    "M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.7.7l3.6 3.6A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z",
    "M14 2v5a1 1 0 0 0 1 1h5",
)
FONT = 'font-family="system-ui, -apple-system, \'Segoe UI\', sans-serif" font-size="14"'
SAFE_IMAGE = re.compile(
    r"^(data:image/(png|jpeg|gif|webp|svg\+xml);base64,[A-Za-z0-9+/=]+|https?://[^\s\"'<>]+)$", re.I
)
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")  # not allowed in XML
DEFAULT_SIZE = {"image": (160, 120), "embed": (200, 120), "file": (160, 56), "markdown": (200, 120)}


def field(shape: Any, name: str, default: Any = "") -> Any:
    """Read a field that may not exist yet in older `Shape` versions."""
    return getattr(shape, name, default)


def visible(shapes: Iterable[Any]) -> list[Any]:
    return [s for s in shapes if not field(s, "hidden", False)]


def box(s: Any) -> tuple[float, float, float, float]:
    """x, y, width, height of a shape, always positive (lines may have negative w and h)."""
    if s.type == "pen" and s.points:
        xs = [s.x + p[0] for p in s.points]
        ys = [s.y + p[1] for p in s.points]
        return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    if s.type in DEFAULT_SIZE and not (s.w and s.h):
        s_w, s_h = DEFAULT_SIZE[s.type]
        return s.x, s.y, s.w or s_w, s.h or s_h
    return min(s.x, s.x + s.w), min(s.y, s.y + s.h), abs(s.w), abs(s.h)


def _titled(b: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """The box of a frame with the strip of its title above it."""
    return b[0], b[1] - TITLE_H, b[2], b[3] + TITLE_H


def bounds(shapes: Iterable[Any]) -> tuple[float, float, float, float]:
    """x, y, width, height that holds every shape; zero-size at the origin when empty."""
    boxes = [box(s) if s.type != "frame" else _titled(box(s)) for s in shapes]
    if not boxes:
        return 0, 0, 0, 0
    x = min(b[0] for b in boxes)
    y = min(b[1] for b in boxes)
    return x, y, max(b[0] + b[2] for b in boxes) - x, max(b[1] + b[3] for b in boxes) - y


def _mix(a: str, b: str, t: float) -> str:
    """`t` of colour `a` over colour `b`, both `#rrggbb`."""
    ca, cb = (int(a[i : i + 2], 16) for i in (1, 3, 5)), (int(b[i : i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(x * t + y * (1 - t)):02x}" for x, y in zip(ca, cb, strict=True))


def _num(n: float) -> str:
    return f"{round(n, 2):g}"


def _wrap(text: str, width: float) -> list[str]:
    """Break text into lines of at most `width` units, by the board's own width estimate."""
    per_line = max(1, int(width // CHAR_W))
    lines: list[str] = []
    for paragraph in CONTROL.sub("", text).split("\n"):
        line = ""
        for word in paragraph.split(" "):
            while len(word) > per_line:  # a word longer than a line is cut
                if line:
                    lines.append(line)
                    line = ""
                lines.append(word[:per_line])
                word = word[per_line:]
            joined = f"{line} {word}" if line else word
            if len(joined) > per_line:
                lines.append(line)
                line = word
            else:
                line = joined
        lines.append(line)
    return lines


def _text(
    s: Any,
    text: str,
    fill: str,
    *,
    centered: bool = True,
    inset: float = 8,
    pad: tuple[float, float] = (0, 0),
    middle: bool | None = None,
) -> str:
    """The `<text>` of a shape; lines that do not fit the height are dropped. `pad`: left and top of left aligned text;
    `middle` centres the lines vertically (as `centered` does unless told otherwise)."""
    x, y, w, h = box(s)
    lines = _wrap(text, max(w - 2 * inset - pad[0], CHAR_W))
    if h:
        lines = lines[: max(1, int((h - pad[1]) // LINE_H))]
    top = y + (h - len(lines) * LINE_H) / 2 if (centered if middle is None else middle) and h else y + pad[1]
    anchor, tx = ("middle", x + w / 2) if centered else ("start", x + pad[0])
    attrs = f'text-anchor="{anchor}" fill="{fill}" xml:space="preserve" {FONT}'
    # one <text> a line: QtSvg (PNG and PDF export) ignores the x and y of a <tspan>
    return "".join(
        f'<text x="{_num(tx)}" y="{_num(top + (i + 0.75) * LINE_H)}" {attrs}>{escape(line)}</text>'
        for i, line in enumerate(lines)
    )


def _arrow_head(s: Any) -> str:
    x2, y2 = s.x + s.w, s.y + s.h
    a = math.atan2(s.h, s.w)

    def side(d: float) -> str:
        return f"{_num(x2 - ARROW * math.cos(a + d))} {_num(y2 - ARROW * math.sin(a + d))}"

    return f"M{side(0.45)} L{_num(x2)} {_num(y2)} L{side(-0.45)}"


def _stroke(color: str, width: float = 2) -> str:
    return f'stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"'


def _outline(s: Any, fill: str, stroke: str, width: float = 2) -> str:
    """The body of rect-like shapes (rect, ellipse, diamond, note, frame, markdown)."""
    x, y, w, h = box(s)
    attrs = f'fill="{fill}" {_stroke(stroke, width)}'
    if s.type == "ellipse":
        return f'<ellipse cx="{_num(x + w / 2)}" cy="{_num(y + h / 2)}" rx="{_num(w / 2)}" ry="{_num(h / 2)}" {attrs}/>'
    if s.type == "diamond":
        top, right, bottom, left = (_num(v) for v in (y, x + w, y + h, x))
        mid_x, mid_y = _num(x + w / 2), _num(y + h / 2)
        pts = f"{mid_x},{top} {right},{mid_y} {mid_x},{bottom} {left},{mid_y}"
        return f'<polygon points="{pts}" {attrs}/>'
    rx = 2 if s.type == "note" else 6
    return f'<rect x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}" rx="{rx}" {attrs}/>'


def _image(s: Any) -> str:
    src = field(s, "src")
    x, y, w, h = box(s)
    if not isinstance(src, str) or not SAFE_IMAGE.match(src):
        return ""  # javascript:, file:, relative paths and the like are never written out
    return f'<image x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}" xlink:href="{escape(src)}"/>'


def _card(s: Any, pal: dict[str, str], fill: str, stroke: str, width: float = 2, dashed: bool = False) -> str:
    """The box of image, markdown, file and embed."""
    x, y, w, h = box(s)
    dash = ' stroke-dasharray="4 3"' if dashed else ""
    return (
        f'<rect x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}" rx="6" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"{dash}/>'
    )


def _file(s: Any, pal: dict[str, str], color: str, text: str) -> str:
    """A file card: icon and name side by side, as the board draws it."""
    x, y, w, h = box(s)
    text = text or t("whiteboard.untitled")
    fits = max(1, int((w - 2 * PAD_X - FILE_ICON - 8) // CHAR_W))
    if len(text) > fits:  # one line, cut with an ellipsis like the board
        text = text[: fits - 1] + "…"
    scale = FILE_ICON / 24
    move = f"translate({_num(x + PAD_X)} {_num(y + (h - FILE_ICON) / 2)}) scale({_num(scale)})"
    icon = "".join(f'<path d="{d}"/>' for d in FILE_PATHS)
    icon = f'<g transform="{move}" fill="none" {_stroke(color, 2)}>{icon}</g>'
    name = _text(
        s, text, pal["foreground"], centered=False, middle=True, inset=PAD_X / 2, pad=(PAD_X + FILE_ICON + 8, 0)
    )
    return _card(s, pal, pal["background"], color) + icon + name


def _line(s: Any, color: str) -> str:
    """A line, with its tip when it is an arrow."""
    d = f'<line x1="{_num(s.x)}" y1="{_num(s.y)}" x2="{_num(s.x + s.w)}" y2="{_num(s.y + s.h)}" {_stroke(color)}/>'
    return d + (f'<path d="{_arrow_head(s)}" fill="none" {_stroke(color)}/>' if s.type == "arrow" else "")


def _pen(s: Any, color: str) -> str:
    d = " ".join(f"{'L' if i else 'M'}{_num(s.x + px)} {_num(s.y + py)}" for i, (px, py) in enumerate(s.points))
    return f'<path d="{d}" fill="none" {_stroke(color)}/>' if s.points else ""


def _label(s: Any, pal: dict[str, str], text: str) -> str:
    """The centred text inside a shape."""
    return _text(s, text, pal["foreground"]) if text else ""


def _embed(s: Any, pal: dict[str, str], text: str) -> str:
    """The component is not drawn: a dashed card with its key."""
    label = _text(s, field(s, "embed") or text or s.id, pal["muted"])
    return _card(s, pal, pal["background"], pal["border"], dashed=True) + label


def _frame(s: Any, pal: dict[str, str], color: str, text: str) -> str:
    out = _outline(s, _mix(color, pal["background"], 0.06), _mix(color, pal["background"], 0.55), 1.5)
    x, y = box(s)[:2]
    # the board puts the title in a 24 unit strip above the frame, 3 above its bottom
    at = f'x="{_num(x + 2)}" y="{_num(y - 8)}" fill="{pal["muted"]}" font-weight="500"'
    title = f"<text {at} {FONT}>{escape(text)}</text>"
    return out + (title if text else "")


def _note(s: Any, pal: dict[str, str], color: str, text: str) -> str:
    color = pal["warning"] if s.color == "default" else color
    fill, stroke = _mix(color, pal["background"], 0.28), _mix(color, pal["background"], 0.55)
    return _outline(s, fill, stroke, 1) + _label(s, pal, text)


def _markdown(s: Any, pal: dict[str, str], color: str, text: str) -> str:
    """A card with the source of the Markdown as plain text."""
    body = _card(s, pal, pal["background"], color)
    return body + (_text(s, text, pal["foreground"], centered=False, inset=PAD_X, pad=(PAD_X, PAD_Y)) if text else "")


def _shape(s: Any, pal: dict[str, str]) -> str:
    color = pal[s.color] if s.color in pal else pal["default"]
    text = s.text if isinstance(s.text, str) else ""
    match s.type:
        case "line" | "arrow":
            return _line(s, color)
        case "pen":
            return _pen(s, color)
        case "text":
            return _text(s, text, pal["foreground"], centered=False, inset=0) if text else ""
        case "image":
            return _image(s)
        case "embed":
            return _embed(s, pal, text)
        case "file":
            return _file(s, pal, color, text)
        case "frame":
            return _frame(s, pal, color, text)
        case "note":
            return _note(s, pal, color, text)
        case "markdown":
            return _markdown(s, pal, color, text)
    fill = _mix(color, pal["background"], 0.16) if s.fill else "none"
    return _outline(s, fill, color) + _label(s, pal, text)


def shapes_to_svg(shapes: Iterable[Any], *, padding: float = 16, theme: str = "light", background: bool = True) -> str:
    """A standalone SVG document of the board. Hidden shapes are skipped; `theme` is "light" or "dark"."""
    if theme not in PALETTE:
        raise ValueError(f"unknown theme {theme!r}; use {', '.join(PALETTE)}")
    pal = PALETTE[theme]
    items = visible(snap_connectors(tuple(shapes)))
    x, y, w, h = bounds(items)
    x, y, w, h = x - padding, y - padding, w + 2 * padding, h + 2 * padding
    view = f"{_num(x)} {_num(y)} {_num(w)} {_num(h)}"
    back = f'<rect x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}" fill="{pal["background"]}"/>'
    body = "".join(f"<g>{_shape(s, pal)}</g>" for s in items)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="{view}" width="{_num(w)}" height="{_num(h)}">'
        f"{back if background else ''}{body}</svg>\n"
    )
