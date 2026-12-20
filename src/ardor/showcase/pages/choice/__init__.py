"""Choice: one module per page; importing the package registers the pages."""

from . import (
    calendar,
    color_picker,
    combobox,
    date_picker,
    input_otp,
    rating,
    sortable_list,
    tags,
    time_picker,
    transfer_list,
)

__all__ = [
    "calendar",
    "color_picker",
    "combobox",
    "date_picker",
    "input_otp",
    "rating",
    "sortable_list",
    "tags",
    "time_picker",
    "transfer_list",
]
