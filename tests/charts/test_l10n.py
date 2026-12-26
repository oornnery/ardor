"""Charts, Diff and the usage hint speak the app's language and write numbers by its locale."""

from __future__ import annotations

from html import unescape
from typing import Any, cast

import pytest

from ardor import Diff, Locale
from ardor.components.charts import AreaChart, BarChart, LineChart, PieChart, RadialChart, Sparkline
from ardor.components.chat.llm import ChatUsage
from ardor.l10n import L10n, using


def aria(node) -> str:
    return unescape(node.props["svg"].split('aria-label="', 1)[1].split('"', 1)[0])


def test_chart_default_labels_follow_the_language():
    with using(L10n.build("en")):
        assert aria(Sparkline([1, 2])) == "Sparkline"
        assert aria(PieChart({"A": 1})).startswith("Pie chart.")
    with using(L10n.build("pt-BR")):
        assert aria(Sparkline([1, 2])) == "Minigráfico"
        assert aria(LineChart({"A": (1, 2)})).startswith("Gráfico de linhas. A: de 1 a 2")
        assert aria(BarChart([("a", 1)])).startswith("Gráfico de barras")
        assert aria(RadialChart(72)).startswith("Gráfico radial. valor 72 de 100")


def test_a_label_passed_to_the_chart_wins_over_the_catalogue():
    with using(L10n.build("pt-BR")):
        assert aria(Sparkline([1, 2], label="Sales")) == "Sales"


def test_chart_numbers_use_the_locale_separators():
    with using(L10n.build(Locale("de"))):
        svg = PieChart({"A": 1234.5, "B": 1234.5}).props["svg"]
    assert "1.234,5" in svg
    assert "50\u00a0%" in svg
    with using(L10n.build("en")):
        assert "1,234.5" in PieChart({"A": 1234.5, "B": 1234.5}).props["svg"]


def test_diff_note_follows_the_language():
    with using(L10n.build("pt-BR")):
        assert Diff("a\nb", "a\nb\n").props["note"] == "Só a quebra de linha no fim do arquivo mudou"


def test_usage_counts_follow_the_locale():
    with using(L10n.build("pt-BR")):
        assert ChatUsage(12400, 200000).props["text"] == "12,4k de 200k tokens (6%)"
    with using(L10n.build("en")):
        assert ChatUsage(12400, 200000).props["text"] == "12.4k of 200k tokens (6%)"


def test_format_writes_the_values_of_the_axis_the_tooltip_and_the_screen_reader_text():
    with using(L10n.build("pt-BR")):
        for chart in (LineChart, AreaChart, BarChart):
            svg = unescape(chart({"Sales": (1000, 2500)}, ("Jan", "Feb"), format="money").props["svg"])
            assert svg.count("R$\u00a02.500,00") >= 2, chart  # the tooltip and the summary
            assert ">R$\u00a02.000,00</text>" in svg, chart  # the axis
    with using(L10n.build("en")):
        assert ">50%</text>" in LineChart({"Rate": (0, 100)}, ("a", "b"), format="percent").props["svg"]
        assert "8 h" in PieChart({"Ann": 8, "Ben": 2}, format=lambda value: f"{value:g} h").props["svg"]
        assert ">$1,200.00</text>" in RadialChart(1200, maximum=2000, format="money").props["svg"]


def test_what_a_format_function_returns_is_escaped_and_an_unknown_name_is_refused():
    svg = BarChart([("a", 1)], format=lambda value: "<b>").props["svg"]
    assert "<b>" not in svg
    with pytest.raises(ValueError, match="format is one of number, money, percent"):
        BarChart([("a", 1)], format=cast("Any", "euros"))
