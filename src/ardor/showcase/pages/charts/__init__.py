"""Charts: one module per page; importing the package registers the pages."""

from . import (
    area_chart,
    bar_chart,
    line_chart,
    pie_chart,
    radial_chart,
    sparkline,
)

__all__ = [
    "area_chart",
    "bar_chart",
    "line_chart",
    "pie_chart",
    "radial_chart",
    "sparkline",
]
