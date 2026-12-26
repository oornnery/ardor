"""Choice and special values: Select, Combobox, Tags, calendar and date, color, code (OTP) and rating."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date
from typing import Any

from ..icons import icon_svg
from ..l10n import current
from ..tree import UNSET, Node, bind
from ._validate import (
    _choice_cleaner,
    _clean_color,
    _clean_date,
    _clean_rating,
    _clean_tags,
    _digits_cleaner,
    _options,
    _same,
    _today,
    _values,
)
from .markdown import inline_html

type Handler = Callable[..., Any]

_MAX_CREATED = 100
_SELECT_SIZES = ("sm", "md")
_DATE_MODES = ("single", "range")


def _pick_options(options: Iterable[Iterable[Any]]) -> list[dict[str, Any]]:
    """Select/Combobox options: `(value, label[, icon][, {"disabled": True}])` and groups `("Group", [options])`.

    Comes out as a flat list; an option in a group carries `group` and a disabled one carries `disabled`.
    """
    out: list[dict[str, Any]] = []
    for raw in options:
        option = tuple(raw)
        if len(option) == 2 and isinstance(option[1], (list, tuple)):
            out.extend({**item, "group": str(option[0])} for item in _pick_options(option[1]))
            continue
        extra = option[-1] if len(option) > 2 and isinstance(option[-1], dict) else {}
        (item,) = _options([option[: len(option) - bool(extra)]])
        if extra.get("disabled"):
            item["disabled"] = True
        out.append(item)
    return out


def _first_day(first_day: int | None) -> int:
    """`first_day` (0 Sunday, 1 Monday ... 6 Saturday); left out, the week start of the app's locale."""
    if first_day is None:
        return current().locale.first_day
    if isinstance(first_day, bool) or first_day not in range(7):
        raise ValueError("first_day is a weekday from 0 (Sunday) to 6 (Saturday)")
    return first_day


def _date_setup(mode: str, lo: str | None, hi: str | None) -> Callable[[Any], Any]:
    """Validate the calendar arguments and return the cleaner of the value that comes from the page."""
    if mode not in _DATE_MODES:
        raise ValueError(f"mode must be one of {_DATE_MODES}")
    low, high = _clean_date(lo or ""), _clean_date(hi or "")

    def one(data: Any) -> str:
        iso = _clean_date(data)
        if iso and ((low and iso < low) or (high and iso > high)):
            raise ValueError("date outside min/max")
        return iso

    def clean(data: Any) -> Any:
        if mode == "single":
            return one(data)
        if not isinstance(data, (list, tuple)) or len(data) != 2:
            raise ValueError("(start, end) range expected")
        start, end = one(data[0]), one(data[1])
        if bool(start) != bool(end) or start > end:
            raise ValueError("invalid range")
        return (start, end)

    return clean


def _date_value(current: Any, mode: str) -> Any:
    """Value for the JS: ISO text, or the `[start, end]` list in range mode."""
    if mode == "single":
        return str(current or "")
    ok = isinstance(current, (list, tuple)) and len(current) == 2
    return [str(item or "") for item in current] if ok else ["", ""]


def _enabled(options: list[dict[str, Any]]) -> list[Any]:
    return _values([option for option in options if not option.get("disabled")])


def _creating_cleaner(options: list[dict[str, Any]], *, multi: bool) -> Callable[[Any], Any]:
    """Like `_choice_cleaner`, but also accepts a new text (non-empty, up to 100 characters)."""
    known = _values(options)
    base = _choice_cleaner(_enabled(options))

    def one(item: Any) -> Any:
        if any(_same(item, value) for value in known):
            return base(item)  # an option that exists: the normal rule applies (disabled raises)
        if isinstance(item, str) and 0 < len(item.strip()) <= _MAX_CREATED:
            return item.strip()
        raise ValueError("invalid option")

    def clean(data: Any) -> Any:
        if not multi:
            return one(data)
        if not isinstance(data, (list, tuple)):
            raise ValueError("list expected")
        out: list[Any] = []
        for item in map(one, data):
            if not any(_same(item, seen) for seen in out):
                out.append(item)
        return tuple(out)

    return clean


class Select(Node):
    """Dropdown list with keyboard (own `role=listbox`, no lib). Value of the options type.

    An option is `(value, label)`, with an icon or `"dot:<tone>"` as the third item and `{"disabled": True}` as the
    last;
    `("Fruits", [options])` groups under a label. `size="sm"` shrinks the trigger; `max_height="12rem"` limits the list,
    which scrolls. Changing `options` from Python updates the open list.
    """

    kind = "select"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        placeholder: str | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        size: str = "md",
        max_height: str | None = None,
        disabled: bool | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        if size not in _SELECT_SIZES:
            raise ValueError(f"size must be one of {_SELECT_SIZES}")
        opts = _pick_options(options)
        current, setter = bind(target, kind="Select")
        clean = _choice_cleaner(_enabled(opts))
        super().__init__(
            value=current,
            options=opts,
            size=None if size == "md" else size,
            max_height=max_height,
            placeholder=placeholder,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean, echo=on_change is not None)


class Combobox(Node):
    """Select with a search field. `multi=True` → the value is a tuple.

    Same options, groups and disabled option as `Select`. `allow_create=True` offers "Create “text”" when nothing
    matches and delivers the new text (up to 100 characters); `loading=True` shows a spinner in the list while
    options arrive.
    """

    kind = "combobox"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        multi: bool = False,
        allow_create: bool = False,
        loading: bool = False,
        placeholder: str | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        disabled: bool | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        opts = _pick_options(options)
        current, setter = bind(target, kind="Combobox")
        make_clean = _creating_cleaner if allow_create else lambda o, multi: _choice_cleaner(_enabled(o), multi=multi)
        clean = make_clean(opts, multi=multi)
        if multi:
            current = list(current) if isinstance(current, (list, tuple)) else []
        super().__init__(
            value=current,
            options=opts,
            multi=True if multi else None,
            allow_create=True if allow_create else None,
            loading=True if loading else None,
            placeholder=placeholder,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean, echo=on_change is not None)


class SortableList(Node):
    """Ordered list reordered by dragging (or with ↑/↓ on the handle); × removes and the "+" chips below put back.

    `SortableList(S.codecs, [("pcma", "PCMA"), ("pcmu", "PCMU"), ("g722", "G722")], label="Codecs")`: the value is the
    tuple of the chosen ones, in order; the options left out become the chips.
    """

    kind = "sortable-list"

    def __init__(
        self,
        target: Any = (),
        options: Iterable[Iterable[Any]] = (),
        *,
        label: str | None = None,
        description: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        opts = _options(options)
        current, setter = bind(target, kind="SortableList")
        chosen = list(current) if isinstance(current, (list, tuple)) else []
        super().__init__(
            value=chosen,
            options=opts,
            label=label,
            description=description,
            description_html=inline_html(description),
            disabled=disabled,
            grip_icon=icon_svg("grip-vertical"),
            plus_icon=icon_svg("plus"),
            **props,
        )
        self.on("change", on_change or setter, value, clean=_choice_cleaner(_values(opts), multi=True))


class Tags(Node):
    """Editable tags: Enter adds, empty Backspace or × removes. Value is a tuple of texts."""

    kind = "tags"

    def __init__(
        self,
        target: Any = (),
        *,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="Tags")
        tags = [str(item) for item in current] if isinstance(current, (list, tuple)) else []
        super().__init__(
            value=tags,
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=_clean_tags, echo=on_change is not None)


class Calendar(Node):
    """Month calendar, like the shadcn one. ISO value (`YYYY-MM-DD`); the month switch stays in the JS.

    `Calendar(Agenda.day, min="2026-01-01")`. Arrows walk the days, PageUp/PageDown switch the month; the header has
    month and year selectors and the footer the "Today" button. `today=date(2026, 1, 15)` fixes the day "today" is
    (default: the browser clock), for pictures that do not change. `mode="range"` picks a range: the value is the tuple
    `(start, end)`, the first click marks the start and the second the end. `first_day=1` starts the week on Monday;
    left out, it is the locale's `week_start` (Sunday with no locale).
    """

    kind = "calendar"

    def __init__(
        self,
        target: Any = "",
        *,
        min: str | None = None,
        max: str | None = None,
        mode: str = "single",
        first_day: int | None = None,
        today: date | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        clean = _date_setup(mode, min, max)
        current, setter = bind(target, kind="Calendar")
        super().__init__(
            value=_date_value(current, mode),
            min=min,
            max=max,
            mode=None if mode == "single" else mode,
            first_day=_first_day(first_day) or None,
            today=_today(today),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean, echo=on_change is not None)


class DatePicker(Node):
    """ISO date (`YYYY-MM-DD`): a field where `dd/mm/yyyy` is typed and a button that opens a `Calendar` in a popover.

    Accepts `mode="range"` (value `(start, end)`, typed as `dd/mm/yyyy - dd/mm/yyyy`) and `first_day`, like
    `Calendar` (`today` too). A date outside `min`/`max` is rejected, typed or not.
    """

    kind = "datepicker"

    def __init__(
        self,
        target: Any = "",
        *,
        min: str | None = None,
        max: str | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        placeholder: str | None = None,
        mode: str = "single",
        first_day: int | None = None,
        today: date | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        clean = _date_setup(mode, min, max)
        current, setter = bind(target, kind="DatePicker")
        super().__init__(
            value=_date_value(current, mode),
            min=min,
            max=max,
            mode=None if mode == "single" else mode,
            first_day=_first_day(first_day) or None,
            today=_today(today),
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            placeholder=placeholder,
            calendar_icon=icon_svg("calendar"),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean, echo=on_change is not None)


class ColorPicker(Node):
    """`#rrggbb` color in the native `<input type=color>` picker."""

    kind = "colorpicker"

    def __init__(
        self,
        target: Any = "#000000",
        *,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="ColorPicker")
        super().__init__(
            value=str(current or "#000000"),
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=_clean_color, echo=on_change is not None)


class InputOTP(Node):
    """Code of `length` digits; sends partial text on each edit and `complete` when fully filled."""

    kind = "otp"

    def __init__(
        self,
        target: Any = "",
        *,
        length: int = 6,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        on_change: Handler | None = None,
        on_complete: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if length < 1:
            raise ValueError("length must be positive")
        current, setter = bind(target, kind="InputOTP")
        super().__init__(
            value=str(current or ""),
            length=length,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        clean = _digits_cleaner(length)
        self.on("change", on_change or setter, value, clean=clean, echo=on_change is None)
        self.on("complete", on_complete, value, clean=clean)


class Rating(Node):
    """Stars from 0 to `max`. Sends the chosen number."""

    kind = "rating"

    def __init__(
        self,
        target: Any = 0,
        *,
        max: int = 5,
        label: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if max < 1:
            raise ValueError("max must be positive")
        current, setter = bind(target, kind="Rating")

        def clean(data: Any) -> Any:
            return _clean_rating(data, max)

        super().__init__(
            value=current if isinstance(current, int) and not isinstance(current, bool) else 0,
            max=max,
            label=label,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean, echo=True)
