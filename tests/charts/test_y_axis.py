"""Cartesian charts label the value axis, in the app's number format, and leave room for the labels."""

import re

import pytest

from ardor.components.charts import AreaChart, BarChart, LineChart
from ardor.l10n import L10n, using

DATA = {"Revenue": (1000, 2400, 1800)}
LABELS = ("Jan", "Feb", "Mar")
CHARTS = {
    "line": lambda **kw: LineChart(DATA, LABELS, **kw),
    "area": lambda **kw: AreaChart(DATA, LABELS, **kw),
    "bar": lambda **kw: BarChart(DATA, LABELS, **kw),
}


def ticks(svg: str) -> list[tuple[float, str]]:
    """The value labels: text anchored at the end (the category ones of upright charts are centered)."""
    found = re.findall(r'<text class="tick" x="([\d.]+)" y="[\d.]+" text-anchor="end"[^>]*>([^<]*)</text>', svg)
    return [(float(x), text) for x, text in found]


@pytest.mark.parametrize("kind", CHARTS)
def test_the_value_axis_shows_a_label_at_each_grid_line(kind):
    svg = CHARTS[kind]().props["svg"]
    assert [text for _, text in ticks(svg)] == ["0", "1,000", "2,000", "3,000"][: len(ticks(svg))]
    assert len(ticks(svg)) == len(re.findall(r'class="grid"', svg))


@pytest.mark.parametrize("kind", CHARTS)
def test_y_axis_false_hides_the_labels(kind):
    assert ticks(CHARTS[kind](y_axis=False).props["svg"]) == []


@pytest.mark.parametrize("kind", CHARTS)
def test_the_labels_fit_inside_the_chart(kind):
    assert min(x for x, _ in ticks(CHARTS[kind]().props["svg"])) > 6 * len("3,000")  # the widest label starts past 0


def test_the_labels_follow_the_locale():
    with using(L10n.build("pt-BR")):
        svg = LineChart(DATA, LABELS).props["svg"]
    assert "1.000" in [text for _, text in ticks(svg)]


def test_horizontal_bars_keep_the_category_labels_only():
    svg = BarChart(DATA, LABELS, horizontal=True).props["svg"]
    assert [text for _, text in ticks(svg)] == list(LABELS)
