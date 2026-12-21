"""QR codes: the matrix is computed in Python (`qr_encode`) and drawn as one SVG `<path>`; no JS, no dependency."""

from __future__ import annotations

import html
import re
from typing import Any

from ..html import Html, raw
from .qr_encode import qr_matrix

__all__ = ["QRCode", "qr_matrix", "qr_svg", "wifi_qr"]

QUIET_ZONE = 4  # modules of light margin the standard asks for around the symbol
MAX_BORDER = 16
DEFAULT_LABEL = "QR code"
DEFAULT_SIZE = 160
WIFI_SECURITY = ("WPA", "WEP", "nopass")
WIFI_SPECIAL = re.compile(r"""([\\;,:"])""")
COLOR = re.compile(r"[#\w(),.%/ -]+")  # a CSS colour or var(): nothing that can leave the attribute


def _color(value: str, what: str) -> str:
    if not COLOR.fullmatch(value):
        raise ValueError(f"QR code: {what} must be a plain CSS colour, got {value!r}")
    return value


def qr_svg(
    text: str,
    *,
    level: str = "M",
    border: int = QUIET_ZONE,
    color: str = "#000",
    background: str = "#fff",
    size: int | None = None,
    label: str = DEFAULT_LABEL,
) -> str:
    """The QR code of `text` as an SVG string: `background` plate, then one `<path>` with the dark modules.

    `border` is the margin in modules (the standard asks for 4); `size` fixes width and height in px, else the
    SVG scales to its container. `label` is the accessible name. `level` and errors: see `qr_matrix`.
    """
    if not 0 <= border <= MAX_BORDER:
        raise ValueError(f"QR code: border must be from 0 to {MAX_BORDER}, got {border!r}")
    fill, plate = _color(color, "color"), _color(background, "background")
    matrix = qr_matrix(text, level=level)
    total = len(matrix) + 2 * border
    runs = (  # one horizontal run of dark modules per segment: "M x y h w v1 h-w z"
        f"M{x + border} {y + border}h{end - x}v1h{x - end}z"
        for y, row in enumerate(matrix)
        for x, end in _dark_runs(row)
    )
    box = f' width="{size}" height="{size}"' if size else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}"{box} shape-rendering="crispEdges" '
        f'role="img" aria-label="{html.escape(label)}">'
        f'<rect width="{total}" height="{total}" fill="{plate}"/><path fill="{fill}" d="{"".join(runs)}"/></svg>'
    )


def _dark_runs(row: tuple[bool, ...]) -> list[tuple[int, int]]:
    """`(start, end)` of each run of dark modules in a row."""
    runs, start = [], None
    for x, dark in enumerate((*row, False)):
        if dark and start is None:
            start = x
        elif not dark and start is not None:
            runs.append((start, x))
            start = None
    return runs


def wifi_qr(ssid: str, password: str | None = None, security: str = "WPA") -> str:
    """The text a phone reads as a Wi-Fi login: `WIFI:T:WPA;S:name;P:secret;;` (`\\ ; , : "` escaped).

    `security` is `WPA` (also WPA2/WPA3), `WEP` or `nopass` (open network: no password).
    """
    if security not in WIFI_SECURITY:
        raise ValueError(f"wifi_qr: security must be one of {', '.join(WIFI_SECURITY)}, got {security!r}")
    if not ssid:
        raise ValueError("wifi_qr: the network name is empty")

    def escape(value: str) -> str:
        return WIFI_SPECIAL.sub(r"\\\1", value)

    secret = "" if security == "nopass" else f"P:{escape(password or '')};"
    return f"WIFI:T:{security};S:{escape(ssid)};{secret};"


class QRCode(Html):
    """A QR code: `QRCode("https://example.com")`. Needs no network and no library.

    `text` is anything up to 7089 digits or 2953 bytes (fewer with a higher `level`); longer raises `ValueError`.
    `level` is the error correction, `L` `M` `Q` `H` (about 7%, 15%, 25%, 30% of the code can be damaged); a higher
    level makes a denser code. `size` is the side in px: pick a multiple of the module count (+ 2 * `border`)
    for the sharpest edges. `border` is the quiet zone in modules (4, the standard); less makes some scanners fail.

    `label` is what a screen reader says (default "QR code"). The content is never used as the label, as it
    may be a secret (a Wi-Fi password, a token).

    Colours: by default the code uses the theme (`foreground` on `background`) and in the dark theme swaps them to
    dark modules on a light plate, because many scanners cannot read light-on-dark. With `color` and `background`
    (any CSS colour) you decide: keep the modules clearly darker than the plate, and a strong contrast (about 4:1
    or more), or the code will not scan.
    """

    def __init__(
        self,
        text: str,
        *,
        level: str = "M",
        size: int = DEFAULT_SIZE,
        border: int = QUIET_ZONE,
        label: str | None = None,
        color: str | None = None,
        background: str | None = None,
        **props: Any,
    ) -> None:
        if size < 1:
            raise ValueError(f"QRCode: size must be at least 1, got {size!r}")
        svg = qr_svg(
            text,
            level=level,
            border=border,
            color=color or "var(--qr-dark)",
            background=background or "var(--qr-light)",
            size=size,
            label=label or DEFAULT_LABEL,
        )
        super().__init__(t'<span class="ui-qr">{raw(svg)}</span>', **props)
