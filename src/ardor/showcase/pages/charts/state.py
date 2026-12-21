"""The charts group state: what its demos change."""

from __future__ import annotations

from ardor import ChartPick, State, export_chart


class ChartsState(State):
    smooth: bool = False
    y_axis: bool = True
    period: str | None = "6m"
    stacked: bool = True
    horizontal: bool = False
    donut: bool = True
    goal: int = 72
    metric: str | None = "orders"
    ranking: str | None = "all"
    dataset: str | None = "browsers"
    bar_pick: ChartPick | None = None
    line_pick: ChartPick | None = None
    area_pick: ChartPick | None = None
    pie_pick: ChartPick | None = None
    radial_pick: ChartPick | None = None

    def pick_bar(self, mark: ChartPick) -> None:
        self.bar_pick = mark

    def pick_line(self, mark: ChartPick) -> None:
        self.line_pick = mark

    def pick_area(self, mark: ChartPick) -> None:
        self.area_pick = mark

    def pick_pie(self, mark: ChartPick) -> None:
        self.pie_pick = mark

    def pick_radial(self, mark: ChartPick) -> None:
        self.radial_pick = mark

    def save_png(self) -> None:
        export_chart("regions", name="regions.png")

    def save_svg(self) -> None:
        export_chart("regions", name="regions.svg", format="svg")
