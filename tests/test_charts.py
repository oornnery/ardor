import json
import re
from html import unescape

import pytest

from ardor import App, State
from ardor.components.charts import AreaChart, BarChart, LineChart, PieChart, RadialChart
from ardor.testing import Tester
from ardor.theme import DARK, LIGHT

SERIES = {"Desktop": (186, 305, 237), "Mobile <b>": (80, 200, 120)}
LABELS = ("Jan", "Fev", "<i>Mar</i>")


class Demo(State):
    pass


def svg_of(node) -> str:
    def view(s: Demo):
        yield node

    t = Tester(App(Demo(), view))
    return t.find("c").props["svg"]


def render(node_cls, *args, **kwargs) -> str:
    return svg_of(node_cls(*args, key="c", **kwargs))


def tips(svg: str) -> list[list]:
    return [json.loads(unescape(m)) for m in re.findall(r'data-tip="([^"]*)"', svg)]


def view_height(svg: str) -> float:
    match = re.search(r'viewBox="0 0 \S+ (\S+)"', svg)
    assert match
    return float(match.group(1))


def test_chart_tokens_exist_in_both_themes():
    for n in range(1, 6):
        assert f"chart-{n}" in LIGHT
        assert f"chart-{n}" in DARK


@pytest.mark.parametrize(
    ("cls", "kwargs"),
    [
        (LineChart, {}),
        (AreaChart, {}),
        (AreaChart, {"stacked": True}),
        (BarChart, {}),
        (BarChart, {"horizontal": True}),
        (BarChart, {"stacked": True}),
    ],
)
def test_multi_series_has_tooltip_data_per_category_and_escapes_text(cls, kwargs):
    svg = render(cls, SERIES, LABELS, legend=True, **kwargs)
    assert svg.count("data-tip=") == 3
    assert "<script" not in svg
    assert "<b>" not in svg
    assert "<i>" not in svg
    assert "&lt;i&gt;Mar&lt;/i&gt;" in svg
    assert "var(--chart-1)" in svg
    assert "var(--chart-2)" in svg
    title, rows = tips(svg)[1]
    assert title == "Fev"
    assert [r[0] for r in rows] == ["Desktop", "Mobile <b>"]
    assert [r[1] for r in rows] == ["305", "200"]
    assert 'role="img"' in svg
    assert 'tabindex="0"' in svg
    assert 'class="key"' in svg
    assert "#" not in re.sub(r"url\(#ardor-fill-\d\)|id=\"ardor-fill-\d\"", "", svg)  # nenhuma cor fixa


def test_legend_is_optional():
    assert 'class="key"' not in render(LineChart, SERIES, LABELS)
    assert 'class="key"' in render(LineChart, SERIES, LABELS, legend=True)


def test_area_has_gradient_and_stacking_sums_series():
    svg = render(AreaChart, SERIES, LABELS, stacked=True)
    assert "<linearGradient" in svg
    assert "url(#ardor-fill-0)" in svg
    # the tooltip shows each series' value, not the cumulative one
    assert tips(svg)[0][1][1][1] == "80"


def test_stacked_rejects_negative_values():
    with pytest.raises(ValueError, match="non-negative"):
        AreaChart({"a": (1, -2)}, stacked=True)


def test_bar_pairs_still_work_and_horizontal_grows_with_categories():
    svg = render(BarChart, [("A", 4), ("B", 7)])
    assert svg.count('class="bar"') == 2
    tall = render(BarChart, [(str(n), n) for n in range(10)], horizontal=True)
    short = render(BarChart, [(str(n), n) for n in range(2)], horizontal=True)
    assert view_height(tall) > view_height(short)
    assert 'class="bar h"' in tall


def test_pie_donut_center_and_slices():
    svg = render(
        PieChart, {"Chrome": 275, "Safari": 200, "Zero": 0}, donut=True, center=("475", "visitas"), legend=True
    )
    assert svg.count('class="slice"') == 2
    assert ">475<" in svg
    assert ">visitas<" in svg
    assert tips(svg)[0] == ["", [["Chrome", "275", 1]]]
    assert "Chrome 275 (57.89%)" in svg
    assert 'class="big"' not in render(PieChart, {"A": 1}, center="x")


def test_pie_single_slice_and_empty():
    assert 'class="slice"' in render(PieChart, {"A": 5})
    assert "<path" not in render(PieChart, {})
    with pytest.raises(ValueError, match="negative"):
        PieChart({"A": -1})


def test_radial_single_and_rings():
    one = render(RadialChart, 72)
    assert ">72%<" in one
    assert 'class="ring-arc"' in one
    rings = render(RadialChart, {"A": 80, "B": 40}, legend=True)
    assert rings.count('class="ring"') == 2
    assert tips(rings)[1] == ["", [["B", "40", 2]]]
    assert "ring-arc" not in render(RadialChart, 0)
    with pytest.raises(ValueError, match="rings"):
        RadialChart({str(n): n for n in range(6)})
    with pytest.raises(ValueError, match="maximum"):
        RadialChart(1, maximum=0)


def test_empty_and_single_point_do_not_crash():
    assert svg_of(LineChart({}, key="c")).startswith("<svg")
    assert "<circle" in render(LineChart, {"a": (3,)})
    assert svg_of(AreaChart({"a": (1, 2)}, key="c", legend=True)).count("<text") >= 1


def test_aria_label_summarizes_series():
    svg = render(LineChart, {"Receita": (10, 12, 9)}, label="Vendas")
    assert 'aria-label="Vendas. Receita: from 9 to 12"' in svg


def test_aspect_makes_the_chart_shorter() -> None:
    def height(chart: AreaChart | BarChart) -> float:
        return float(re.search(r'viewBox="0 0 \S+ (\S+)"', chart.props["svg"])[1])  # ty: ignore[not-subscriptable]

    series = {"A": (1, 2, 3)}
    assert height(AreaChart(series, aspect=4)) < height(AreaChart(series)) == 240
    assert height(BarChart(series, ("x", "y", "z"), aspect=4)) < height(BarChart(series, ("x", "y", "z")))
