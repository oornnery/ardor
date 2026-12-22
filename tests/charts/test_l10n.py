"""Charts, Diff and the usage hint speak the app's language and write numbers by its locale."""

from __future__ import annotations

from html import unescape

from ardor import Diff, Locale
from ardor.components.charts import BarChart, LineChart, PieChart, RadialChart, Sparkline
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
