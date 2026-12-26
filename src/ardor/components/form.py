"""Input: buttons, text fields, numbers, checkboxes, sliders and form (choices are in pickers.py).

Controls with a value accept three forms (see `bind` in tree.py):
- a class field (`Slider(Dash.volume)`): reads and writes on its own;
- a state `Field` (`Input(s.name)`): found by identity, reads and writes on its own;
- a plain value + `on_change=` (`Switch(True, on_change=Dash.set_dark)`).
`on_change=` also works together with the automatic binding: then the handler does the writing. The data that arrives
from the JS is validated before being written to the state draft.

The control shows what the app holds: when the handler ends (an `async def` too) and the value is not the one that was
picked, the control goes back to it. A text or number field does so when the person leaves it, and an empty text in the
state does not erase what was typed.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Literal, get_args

from ..effects.effects import go
from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from ._validate import (
    _choice_cleaner,
    _clean_bool,
    _clean_choice,
    _clean_number,
    _clean_slider,
    _clean_text,
    _options,
    _values,
)
from .markdown import inline_html

type Handler = Callable[..., Any]
type ButtonVariant = Literal["default", "primary", "secondary", "outline", "ghost", "destructive", "link"]
type Size = Literal["sm", "md", "lg"]

# ---------------------------------------------------------------- buttons and simple fields


_MASKS = {
    "cpf": "000.000.000-00",
    "cnpj": "00.000.000/0000-00",
    "phone": ("(00) 0000-0000", "(00) 00000-0000"),
    "cpf_cnpj": ("000.000.000-00", "00.000.000/0000-00"),
    "cep": "00000-000",
    "date": "00/00/0000",
}
_MASK_TESTS: dict[str, Callable[[str], bool]] = {
    "0": lambda c: "0" <= c <= "9",
    "A": str.isalpha,
    "*": lambda c: True,
}


def unmask(text: str) -> str:
    """Strip the punctuation from the text of an `Input(mask=...)`: `"123.456.789-00"` becomes `"12345678900"`."""
    return "".join(c for c in text if c.isalnum())


def _mask_fits(text: str, mask: str) -> bool:
    """Whether the text (possibly incomplete) fits the mask, character by character."""
    return len(text) <= len(mask) and all(
        _MASK_TESTS[m](c) if m in _MASK_TESTS else c == m for c, m in zip(text, mask, strict=False)
    )


def _mask_cleaner(masks: tuple[str, ...]) -> Callable[[Any], str]:
    """Cleaner for the text of a masked field: the text must fit one of the alternatives."""

    def clean(data: Any) -> str:
        text = _clean_text(data)
        if not any(_mask_fits(text, m) for m in masks):
            raise ValueError(f"text outside the mask {masks[0] if len(masks) == 1 else masks!r}")
        return text

    return clean


def _mask_fit(text: str, masks: tuple[str, ...]) -> str:
    """Put in the mask a text stored without it (`"12345678900"` with the CPF one becomes `"123.456.789-00"`).
    With alternatives, the first with room for all the characters applies."""
    chars = [c for c in text if c.isalnum()]
    mask = next((m for m in masks if sum(t in _MASK_TESTS for t in m) >= len(chars)), masks[-1])
    it = iter(chars)
    out, end = [], 0
    for m in mask:
        if m not in _MASK_TESTS:
            out.append(m)
        elif (c := next((c for c in it if _MASK_TESTS[m](c)), None)) is None:
            break
        else:
            out.append(c)
            end = len(out)
    return "".join(out[:end])


def _debounce(ms: int) -> int | None:
    """Milliseconds to wait while typing; 0 (nothing to send to the JS) = on every key."""
    if ms < 0:
        raise ValueError(f"debounce must be >= 0 (milliseconds), got {ms}")
    return int(ms) or None


class Button(Node):
    """Button with the shadcn variants. `value=` is what the handler receives (per-item actions, no lambda).
    `to="orders"` navigates to an `App(pages=...)` page; `to=-1` goes back."""

    kind = "button"

    def __init__(
        self,
        text: str = "",
        *,
        on_click: Handler | None = None,
        value: Any = UNSET,
        variant: ButtonVariant = "default",
        size: Size = "md",
        icon: str | None = None,
        icon_right: str | None = None,
        disabled: bool | None = None,
        loading: bool | None = None,
        submit: bool | None = None,
        to: str | int | None = None,
        **props: Any,
    ) -> None:
        if to is not None:
            on_click, value = go, to
        super().__init__(
            text=text,
            variant=variant,
            size=size,
            icon=icon_svg(icon) if icon else None,
            icon_right=icon_svg(icon_right) if icon_right else None,
            disabled=disabled,
            loading=loading,
            submit=submit,
            **props,
        )
        self.on("click", on_click, value)


def _field_size(size: str) -> str | None:
    """`size` of a text field: the same heights as `Button` (`"md"` is the default and goes unsent)."""
    if size not in get_args(Size.__value__):
        raise ValueError(f"size must be one of {get_args(Size.__value__)}, got {size!r}")
    return None if size == "md" else size


class Input(Node):
    """Text field. `Input(s.name)` binds to the `Field`; `on_submit` runs on Enter.

    `debounce=300` waits 300 ms without typing before sending the text (Enter and losing focus send at once).
    `type="password"` gets an eye that shows/hides the text; `clearable=True` adds a × that clears the field
    (and sends empty); `icon_right=` is the icon on the right; `readonly=True` allows copying but not editing;
    `max_length=` limits the characters; `autocomplete=` is the browser hint (`"email"`, `"off"`...); `size` is
    `"sm"`, `"md"` or `"lg"`, with the heights of `Button`.

    `mask=` formats while typing: `0` is a digit, `A` a letter, `*` any character and the rest is literal
    (`mask="000.000.000-00"`); shortcuts `"cpf"`, `"cnpj"`, `"phone"` (landline or mobile), `"cpf_cnpj"`, `"cep"` and
    `"date"`. `mask` can also be a tuple of masks from smallest to largest
    (`("(00) 0000-0000", "(00) 00000-0000")`): the first the text fits applies and the field rearranges as
    you type. The state receives the already masked text (`unmask(text)` strips the punctuation); text stored without
    punctuation is put in the mask when shown."""

    kind = "input"

    def __init__(
        self,
        target: Any = "",
        *,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        type: Literal["text", "password", "email", "search", "url", "tel", "number"] = "text",
        on_change: Handler | None = None,
        on_submit: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        icon: str | None = None,
        icon_right: str | None = None,
        clearable: bool = False,
        readonly: bool = False,
        max_length: int | None = None,
        autocomplete: str | None = None,
        debounce: int = 0,
        mask: str | tuple[str, ...] | None = None,
        size: Size = "md",
        **props: Any,
    ) -> None:
        if max_length is not None and max_length < 1:
            raise ValueError(f"max_length must be >= 1, got {max_length}")
        masks = _MASKS.get(mask, mask) if isinstance(mask, str) else mask
        masks = (masks,) if isinstance(masks, str) else tuple(masks or ())
        current, setter = bind(target, kind="Input")
        clean = _mask_cleaner(masks) if masks else _clean_text
        shown = _mask_fit(str(current), masks) if masks else str(current)
        super().__init__(
            debounce=_debounce(debounce),
            value=shown,
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            type=type,
            disabled=disabled,
            icon=icon_svg(icon) if icon else None,
            icon_right=icon_svg(icon_right) if icon_right else None,
            clearable=True if clearable else None,
            readonly=True if readonly else None,
            max_length=max_length,
            autocomplete=autocomplete,
            mask=(masks[0] if len(masks) == 1 else list(masks)) if masks else None,
            size=_field_size(size),
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean, echo=on_change is None or "leave")
        self.on("submit", on_submit, value)


class TextArea(Node):
    """Several lines, like `Input` (also `debounce=`). `auto_grow=True` grows with the text.

    `TextArea(s.notes, rows=4)`."""

    kind = "textarea"

    def __init__(
        self,
        target: Any = "",
        *,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        rows: int = 3,
        auto_grow: bool = False,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        debounce: int = 0,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="TextArea")
        super().__init__(
            debounce=_debounce(debounce),
            value=str(current),
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            rows=max(1, int(rows)),
            auto_grow=auto_grow,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=_clean_text, echo=on_change is None or "leave")


class Number(Node):
    """Number with minimum, maximum and step. An integer `step` produces `int`; a fractional one produces `float`.
    `size` is `"sm"`, `"md"` or `"lg"`, like `Input`."""

    kind = "number"

    def __init__(
        self,
        target: Any = 0,
        *,
        min: float | None = None,
        max: float | None = None,
        step: int | float = 1,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        size: Size = "md",
        **props: Any,
    ) -> None:
        if step <= 0:
            raise ValueError("step must be positive")
        if min is not None and max is not None and min > max:
            raise ValueError("min must not be greater than max")
        integer = (
            isinstance(step, int) and (min is None or isinstance(min, int)) and (max is None or isinstance(max, int))
        )
        current, setter = bind(target, kind="Number")
        if current is None:
            current = min if min is not None else 0

        def clean(data: Any) -> Any:
            return _clean_number(data, minimum=min, maximum=max, integer=integer)

        super().__init__(
            value=current,
            min=min,
            max=max,
            step=step,
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            size=_field_size(size),
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean, echo=on_change is None or "leave")


class Switch(Node):
    """On/off. `Switch(Dash.dark, "Dark")` writes on its own; or value + `on_change(state, new)`.

    Without visible text (narrow lists): `Switch(Dash.dark, aria_label="Dark")` gives the name to the screen reader.
    """

    kind = "switch"
    held = "checked"

    def __init__(
        self,
        target: Any = False,
        label: str | None = None,
        *,
        on_change: Handler | None = None,
        value: Any = UNSET,
        description: str | None = None,
        disabled: bool | None = None,
        aria_label: str | None = None,
        **props: Any,
    ) -> None:
        if aria_label is not None and not (isinstance(aria_label, str) and aria_label.strip()):
            raise ValueError("Switch: aria_label is a non-empty text")
        current, setter = bind(target, kind="Switch")
        super().__init__(
            checked=bool(current),
            label=label,
            aria_label=aria_label,
            description=description,
            description_html=inline_html(description),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=_clean_bool, echo=on_change is not None)


class Checkbox(Node):
    """Native checkbox, with a label and mixed state (`indeterminate`).

    Without visible text (a row of a list): `Checkbox(Todo.done, aria_label="Done")` names it for the screen reader.
    """

    kind = "checkbox"
    held = "checked"

    def __init__(
        self,
        target: Any = False,
        label: str | None = None,
        *,
        indeterminate: bool = False,
        on_change: Handler | None = None,
        value: Any = UNSET,
        description: str | None = None,
        disabled: bool | None = None,
        aria_label: str | None = None,
        **props: Any,
    ) -> None:
        if aria_label is not None and not (isinstance(aria_label, str) and aria_label.strip()):
            raise ValueError("Checkbox: aria_label is a non-empty text")
        current, setter = bind(target, kind="Checkbox")
        indeterminate_prop = True if indeterminate else None
        super().__init__(
            checked=bool(current),
            label=label,
            indeterminate=indeterminate_prop,
            description=description,
            description_html=inline_html(description),
            disabled=disabled,
            aria_label=aria_label,
            **props,
        )
        self.on("change", on_change or setter, value, clean=_clean_bool, echo=on_change is not None)


# ---------------------------------------------------------------- choosing options


class RadioGroup(Node):
    """One option among a few, with keyboard arrows. `RadioGroup(Dash.size, options=[("s", "S"), ...])`.

    An option accepts a description as the third item: `("pro", "Pro", "For small teams")`.
    `orientation="horizontal"` puts the options side by side."""

    kind = "radiogroup"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        label: str | None = None,
        description: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        orientation: Literal["vertical", "horizontal"] = "vertical",
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if orientation not in ("vertical", "horizontal"):
            raise ValueError(f"RadioGroup: orientation must be 'vertical' or 'horizontal', got {orientation!r}")
        rows = [list(option) for option in options]
        opts = _options([row[:2] for row in rows])
        for opt, row in zip(opts, rows, strict=True):
            if len(row) > 2 and row[2]:
                opt["description"] = str(row[2])
        choices = _values(opts)
        current, setter = bind(target, kind="RadioGroup")
        clean = _choice_cleaner(choices)
        super().__init__(
            value=current,
            options=opts,
            label=label,
            description=description,
            description_html=inline_html(description),
            orientation=None if orientation == "vertical" else orientation,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean, echo=on_change is not None)


class Toggle(Node):
    """Button that stays pressed (`aria-pressed`). `Toggle(Dash.bold, icon="bold")`."""

    kind = "toggle"
    held = "pressed"

    def __init__(
        self,
        target: Any = False,
        label: str | None = None,
        *,
        icon: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="Toggle")
        super().__init__(
            pressed=bool(current),
            label=label,
            icon=icon_svg(icon) if icon else None,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=_clean_bool, echo=on_change is not None)


class ToggleGroup(Node):
    """Group of toggles (segmented control). `options=[(value, label[, icon])]`; `multi=True` → tuple.

    `required=True` (single choice): clicking the active option does not unselect it, like Radix `type="single"`.
    """

    kind = "togglegroup"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        multi: bool = False,
        required: bool = False,
        label: str | None = None,
        disabled: bool | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        opts = _options(options)
        choices = _values(opts)
        current, setter = bind(target, kind="ToggleGroup")
        if multi:
            clean_fn = _choice_cleaner(choices, multi=True)
            written: Any = list(current) if isinstance(current, (list, tuple)) else []
        else:

            def clean_fn(data: Any) -> Any:
                return None if data is None else _clean_choice(data, choices)

            written = current
        super().__init__(
            value=written,
            options=opts,
            multi=True if multi else None,
            required=True if required and not multi else None,
            label=label,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean_fn, echo=on_change is not None)


# ---------------------------------------------------------------- continuous value and structured text


class Slider(Node):
    """Native slider (`input` on every move). `(low, high)` becomes two thumbs; sends a sorted tuple.

    `show_value=True` shows the value in a bubble over the thumb while dragging or focused (in place of the number
    beside it). `orientation="vertical"` stands the track up, with the minimum at the bottom."""

    kind = "slider"

    def __init__(
        self,
        target: Any = 0,
        *,
        min: float = 0,
        max: float = 100,
        step: int | float = 1,
        label: str | None = None,
        description: str | None = None,
        show_value: bool = False,
        orientation: Literal["horizontal", "vertical"] = "horizontal",
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"Slider: orientation must be 'horizontal' or 'vertical', got {orientation!r}")
        if step <= 0:
            raise ValueError("step must be positive")
        if min > max:
            raise ValueError("min must not be greater than max")
        integer = isinstance(step, int) and isinstance(min, int) and isinstance(max, int)
        current, setter = bind(target, kind="Slider")
        shown: Any
        if isinstance(current, (tuple, list)):
            span = True
            if len(current) != 2:
                raise ValueError("range slider expects (low, high)")
            first: Any = current[0]
            second: Any = current[1]
            shown = [first, second] if first <= second else [second, first]
        else:
            span = False
            shown = min if current is None else current

        def clean(data: Any) -> Any:
            return _clean_slider(data, min, max, span=span, integer=integer)

        super().__init__(
            value=shown,
            min=min,
            max=max,
            step=step,
            label=label,
            description=description,
            description_html=inline_html(description),
            show_value=True if show_value else None,
            orientation=None if orientation == "horizontal" else orientation,
            disabled=disabled,
            **props,
        )
        self.on("input", on_change or setter, value, clean=clean, echo=True)


class Form(Node):
    """`<form>`: Enter in a field or `Button(submit=True)` emits `submit` without reloading the page."""

    kind = "form"

    def __init__(self, *children: Any, on_submit: Handler | None = None, **props: Any) -> None:
        super().__init__(*children, **props)
        self.on("submit", on_submit)
