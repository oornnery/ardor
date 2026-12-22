"""Charts: picking a mark (`on_pick`, `selected`), the dashed comparison series, `chart_svg` and `export_chart`."""

import json
import re
import time
from html import unescape
from pathlib import Path
from xml.parsers import expat

import pytest

from ardor import App, AreaChart, BarChart, ChartPick, LineChart, PieChart, RadialChart, State, chart_svg, export_chart
from ardor.testing import Tester

SERIES = {"Revenue": (1200, 900, 1500), "Cost": (400, 500, 450)}
LABELS = ("Jan", "Feb", "Mar")
PIE = {"Chrome": 275, "Safari": 200}
ARGS: dict = {}  # what the test passes to `export_chart`


class Page(State):
    picked: ChartPick | None = None

    def pick(self, mark: ChartPick) -> None:
        self.picked = mark

    def save(self) -> None:
        export_chart("c", **ARGS)


def make(chart, state: Page | None = None) -> Tester:
    def view(s: Page):
        yield chart

    return Tester(App(state or Page(), view))


def svg_of(chart) -> str:
    return make(chart).find("c").props["svg"]


def marks(svg: str) -> list[list]:
    return [json.loads(unescape(m)) for m in re.findall(r'data-pick="([^"]*)"', svg)]


CHARTS = {
    "bar": lambda **kw: BarChart(SERIES, LABELS, key="c", **kw),
    "stacked": lambda **kw: BarChart(SERIES, LABELS, stacked=True, key="c", **kw),
    "horizontal": lambda **kw: BarChart(SERIES, LABELS, horizontal=True, key="c", **kw),
    "line": lambda **kw: LineChart(SERIES, LABELS, key="c", **kw),
    "area": lambda **kw: AreaChart(SERIES, LABELS, stacked=True, key="c", **kw),
}


@pytest.mark.parametrize("kind", CHARTS)
def test_every_point_of_a_cartesian_chart_is_a_focusable_named_button(kind):
    svg = svg_of(CHARTS[kind](on_pick=Page.pick))
    assert sorted(marks(svg)) == sorted([name, i] for name in SERIES for i in range(3))
    assert svg.count('role="button"') == 6
    assert 'aria-label="Mar, Revenue: 1,500"' in svg
    assert svg.count('tabindex="0"') == 6  # the columns are not tab stops of their own: the marks are


def test_a_chart_without_on_pick_has_no_pick_marks_and_keeps_its_columns_focusable():
    svg = svg_of(CHARTS["bar"]())
    assert "data-pick" not in svg
    assert 'role="button"' not in svg
    assert svg.count('tabindex="0"') == 3


def test_pie_slices_and_radial_rings_are_picked_by_position_with_the_name_as_label():
    assert marks(svg_of(PieChart(PIE, key="c", on_pick=Page.pick))) == [["", 0], ["", 1]]
    assert marks(svg_of(RadialChart({"Goal": 60, "Done": 30}, key="c", on_pick=Page.pick))) == [["", 0], ["", 1]]
    assert 'aria-label="Safari: 200"' in svg_of(PieChart(PIE, key="c", on_pick=Page.pick))


def test_pick_gives_the_handler_the_label_and_value_python_holds():
    t = make(BarChart(SERIES, LABELS, key="c", on_pick=Page.pick))
    t.send("c", "pick", ["Cost", 1])
    assert t.state.picked == ChartPick("Cost", 1, "Feb", 500.0)


def test_a_one_series_bar_chart_and_a_pie_pick_with_an_empty_series_name():
    t = make(BarChart([("North", 4), ("South", 7)], key="c", on_pick=Page.pick))
    t.send("c", "pick", ["", 1])
    assert t.state.picked == ChartPick("", 1, "South", 7.0)
    t = make(PieChart(PIE, key="c", on_pick=Page.pick))
    t.send("c", "pick", ["", 0])
    assert t.state.picked == ChartPick("", 0, "Chrome", 275.0)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "Revenue",
        ["Revenue"],
        ["Nope", 0],
        ["Revenue", 3],
        ["Revenue", -1],
        ["Revenue", True],
        ["Revenue", "0"],
        [1, 0],
    ],
)
def test_a_pick_the_chart_does_not_hold_is_refused(bad):
    clean = CHARTS["line"](on_pick=Page.pick).events["pick"].clean
    assert clean is not None
    with pytest.raises(ValueError, match="mark"):
        clean(bad)


def test_selected_marks_exactly_one_mark_and_dims_the_others():
    svg = svg_of(CHARTS["bar"](selected=("Cost", 2)))
    assert svg.count('data-sel="true"') == 1
    assert 'data-picked="true"' in svg
    svg = svg_of(CHARTS["bar"](on_pick=Page.pick, selected=("Cost", 2)))
    assert re.search(r'aria-label="Mar, Cost: 450"[^>]*data-sel="true" aria-pressed="true"', svg)
    assert "data-picked" not in svg_of(CHARTS["bar"]())


@pytest.mark.parametrize("chart", [BarChart, LineChart, AreaChart])
@pytest.mark.parametrize("selected", [("Nope", 0), ("Cost", 3), ("Cost", -1)])
def test_selected_must_be_a_mark_of_the_chart(chart, selected):
    with pytest.raises(ValueError, match="selected"):
        chart(SERIES, LABELS, selected=selected)


def test_a_slice_can_be_selected():
    assert svg_of(PieChart(PIE, key="c", selected=("", 1))).count('data-sel="true"') == 1
    with pytest.raises(ValueError, match="selected"):
        PieChart(PIE, selected=("", 2))


def test_dashed_series_are_drawn_dimmed_with_their_own_legend_swatch_and_tooltip_row():
    svg = svg_of(LineChart(SERIES, LABELS, key="c", legend=True, dashed=("Cost",)))
    assert svg.count("stroke-dasharray") == 1
    assert svg.count('opacity="0.45"') == 1  # the legend swatch
    tips = [json.loads(unescape(m)) for m in re.findall(r'data-tip="([^"]*)"', svg)]
    assert [row[0] for row in tips[0][1]] == ["Revenue", "Cost"]


def test_a_dashed_bar_series_is_a_light_bar_with_a_dashed_edge():
    svg = svg_of(BarChart(SERIES, LABELS, key="c", dashed=("Cost",)))
    assert svg.count('stroke-dasharray="4 3"') == 3


@pytest.mark.parametrize("chart", [BarChart, LineChart, AreaChart])
def test_a_dashed_name_that_is_not_a_series_is_refused(chart):
    with pytest.raises(ValueError, match="dashed"):
        chart(SERIES, LABELS, dashed=("Previous",))


# ---------------------------------------------------------------- chart_svg


def test_chart_svg_is_a_standalone_document_with_the_theme_resolved():
    node = make(LineChart(SERIES, LABELS, key="c", legend=True, on_pick=Page.pick)).find("c")
    light, dark = chart_svg(node), chart_svg(node, theme="dark")
    for svg in (light, dark):
        expat.ParserCreate().Parse(svg, True)  # well-formed XML
        assert re.match(r'<svg width="480" height="\d+" ', svg)
        assert "var(" not in svg
        assert "oklch" not in svg
        assert "data-tip" not in svg
        assert "tabindex" not in svg
        assert "<style>" in svg
    assert 'fill="#ffffff"' in light  # the card
    assert 'fill="#171717"' in dark  # dark card, oklch(0.205 0 0)
    assert light != dark


def test_chart_svg_refuses_a_node_that_is_not_a_chart_and_an_unknown_theme():
    t = make(LineChart(SERIES, LABELS, key="c"))
    with pytest.raises(ValueError, match="not a chart"):
        chart_svg(t.tree)
    with pytest.raises(ValueError, match="theme"):
        chart_svg(t.find("c"), theme="neon")


# ---------------------------------------------------------------- export_chart


def run(t: Tester) -> None:
    t.session.apply_handler(Page.save)
    t.settle()


def job(t: Tester) -> dict:
    return next(p[1] for p in reversed(t.patches) if p[0] == "png")


def exporting(**args) -> Tester:
    ARGS.clear()
    ARGS.update(args)
    return make(LineChart(SERIES, LABELS, key="c"))


def test_export_chart_sends_the_resolved_svg_to_the_page_for_a_png():
    t = exporting(name="sales.png", scale=3, theme="dark")
    run(t)
    asked = job(t)
    assert (asked["name"], asked["scale"], asked["format"]) == ("sales.png", 3, "png")
    assert asked["id"].startswith("png-")
    assert "var(" not in asked["svg"]


def test_export_chart_uses_the_theme_of_the_app_when_none_is_given():
    t = exporting()
    t.session.theme = "dark"
    run(t)
    assert 'fill="#171717"' in job(t)["svg"]


def test_in_the_browser_the_chart_is_downloaded_and_python_hears_nothing():
    t = exporting()
    t.transport.native = False
    run(t)
    assert "id" not in job(t)


def test_a_native_svg_is_saved_by_python_without_asking_the_page(tmp_path: Path):
    t = exporting(name="sales.svg", format="svg")
    target = tmp_path / "sales.svg"
    t.transport.file_answers.append(str(target))
    run(t)
    deadline = time.monotonic() + 3
    while not (target.exists() and target.stat().st_size) and time.monotonic() < deadline:
        time.sleep(0.01)
    t.settle()
    expat.ParserCreate().Parse(target.read_text(), True)
    assert not [p for p in t.patches if p[0] == "png"]


@pytest.mark.parametrize(
    "args",
    [
        {"scale": 0},
        {"scale": 9},
        {"scale": True},
        {"name": "a/b.png"},
        {"name": "x.svg"},
        {"format": "gif"},
        {"theme": "neon"},
    ],
)
def test_export_chart_checks_its_arguments_before_anything_is_sent(args):
    with pytest.raises(ValueError, match=r"scale|name|format|theme"):
        export_chart("c", **args)


def test_export_chart_names_a_key_that_is_not_on_screen():
    ARGS.clear()
    t = make(LineChart(SERIES, LABELS, key="other"))
    with pytest.raises(ValueError, match="no chart"):
        run(t)
