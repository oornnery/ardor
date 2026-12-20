"""The Text page."""

from __future__ import annotations

from ardor import Column, Text

from ...components import demo, page
from ...registry import docs


def text_basic():
    with Column(gap=1):
        yield Text("Text at the default size.")
        yield Text("Muted text, for support.", muted=True)
        yield Text("Highlighted text.", weight="semibold")


def text_sizes():
    with Column(gap=1, align="center"):
        for size in ("xs", "sm", "base", "lg", "xl", "2xl"):
            yield Text(f"Size {size}", size=None if size == "base" else size)


def text_mono_truncate():
    with Column(gap=2, width=80):
        yield Text("a3f9c2e1-7b44-4d10-9a2e-0c5e8d1f6b73", mono=True, size="sm")
        yield Text("Quarterly sales report for the southern region, final reviewed version", truncate=True)


@docs("content", "Text")
def text_page(s):
    yield page(
        "Text",
        "Plain text. A `str` yielded by the view already becomes a `Text`; the component sets size, weight and color.",
        demo(text_basic, "Default", "`muted` fades the color and `weight` thickens the letters."),
        demo(text_sizes, "Sizes", "From `xs` to `4xl`; without `size` it is the base size."),
        demo(
            text_mono_truncate,
            "Code and truncation",
            "`mono` suits IDs; `truncate` cuts with an ellipsis and hover shows the whole text.",
        ),
        props={
            "text": "The content; any value becomes text.",
            "size": "`xs`, `sm`, `lg`, `xl`, `2xl`, `3xl` or `4xl`; with no value, the base size.",
            "weight": "`medium`, `semibold` or `bold`.",
            "muted": "Faded color, for supporting text.",
            "mono": "Monospaced font.",
            "truncate": "Cuts what overflows the width, with an ellipsis; while cut, the whole text is the hover hint.",
        },
    )
