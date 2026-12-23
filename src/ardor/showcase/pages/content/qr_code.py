"""The QRCode page."""

from __future__ import annotations

from ardor import Alert, Column, Input, QRCode, Row, Select, Text, wifi_qr

from ...components import demo, page
from ...registry import docs
from .state import ContentState

LEVELS = (("L", "7%"), ("M", "15%"), ("Q", "25%"), ("H", "30%"))
# name: (modules, plate, does it scan?)
PALETTES = {
    "navy": ("#1e3a8a", "#fef3c7", True),
    "pale": ("#cbd5e1", "#ffffff", False),
    "inverted": ("#f8fafc", "#0f172a", False),
}


def qr_basic(s):
    yield Input(s.content.qr_text, label="Text or link", max_length=200)
    if s.content.qr_text.value:
        yield QRCode(s.content.qr_text.value, label="QR code of the typed text")
    else:
        yield Text("Type something to get its code.", muted=True, size="sm")


def qr_levels():
    with Row(gap=4, wrap=True):
        for level, damage in LEVELS:
            with Column(gap=2, align="center", key=level):
                yield QRCode("https://example.com/invoice/2048", level=level, size=128)
                yield Text(f"{level}: {damage}", size="sm", muted=True)


def qr_sizes():
    with Row(gap=4, align="end", wrap=True):
        for size in (66, 99, 132, 198):
            yield QRCode("hello", size=size, border=2, label=f"QR code, {size} px")


def qr_wifi(s):
    yield Input(s.content.qr_ssid, label="Network name", max_length=32)
    yield Input(s.content.qr_password, label="Password", max_length=63)
    if s.content.qr_ssid.value:
        text = wifi_qr(s.content.qr_ssid.value, s.content.qr_password.value)
        yield QRCode(text, level="Q", label="Wi-Fi login QR code")
    yield Text("A phone camera offers to join the network.", muted=True, size="sm")


def qr_colors(s):
    modules, plate, scans = PALETTES[s.content.qr_palette]
    yield Select(
        ContentState.qr_palette,
        [("navy", "Navy on cream"), ("pale", "Pale grey on white"), ("inverted", "Light on dark")],
    )
    yield QRCode("https://example.com", color=modules, background=plate)
    if scans:
        yield Alert("Strong contrast", "Dark modules on a light plate: scanners read it.", tone="success")
    else:
        yield Alert(
            "May not scan", "Low contrast or light modules on a dark plate: many scanners fail.", tone="warning"
        )


@docs("content", "QRCode")
def qr_code_page(s):
    yield page(
        "QRCode",
        "A QR code drawn from any text, with no library and no network.",
        demo(
            qr_basic,
            "Default",
            "Type and the code follows. It uses the theme: dark modules on a light plate.",
            width=24,
        ),
        demo(
            qr_levels, "Error correction", "`level` L, M, Q or H: a higher level survives more damage and gets denser."
        ),
        demo(
            qr_sizes,
            "Sizes",
            "`size` is in px; a multiple of the module count (plus the border) keeps the edges sharp.",
        ),
        demo(qr_wifi, "Wi-Fi login", "`wifi_qr` builds the text phones read to join a network.", width=24),
        demo(
            qr_colors,
            "Custom colors",
            "Keep the modules much darker than the plate; light-on-dark often fails.",
            width=24,
        ),
        also=("wifi_qr", "qr_svg", "qr_matrix"),
        props={
            "wifi_qr()": "Wi-Fi login text: `wifi_qr(ssid, password, security)`; security is `WPA`, `WEP` or `nopass`.",
            "qr_svg()": "The code as an SVG string: `qr_svg(text, level=, border=, color=, background=, size=)`.",
            "qr_matrix()": "The code as rows of booleans (`True` is dark), for your own drawing.",
            "text": "What the code holds. Up to 7089 digits or 2953 bytes; longer raises `ValueError`.",
            "level": "Error correction: `L`, `M` (default), `Q` or `H`.",
            "size": "Side in px (160).",
            "border": "Quiet zone in modules (4, the standard); 0 to 16.",
            "label": 'What a screen reader says ("QR code"). Never the content, which may be a secret.',
            "color": "Color of the modules: any CSS color. Default follows the theme.",
            "background": "Color of the plate. Default follows the theme.",
        },
    )
