"""The InputOTP page."""

from __future__ import annotations

from ardor import Badge, InputOTP, Text

from ...components import demo, page
from ...registry import docs
from .state import ChoiceState


def otp_basic(s):
    yield InputOTP(
        s.choice.otp,
        length=6,
        label="Verification code",
        description="Try 482913.",
        error="Wrong code." if s.choice.otp_state == "wrong" else None,
        on_change=ChoiceState.type_otp,
        on_complete=ChoiceState.check_code,
    )
    if s.choice.otp_state == "ok":
        yield Badge("Verified", tone="success", dot=True)


def otp_pin(s):
    yield InputOTP(ChoiceState.pin, length=4, label="4-digit PIN")
    yield Text(f"Typed: {len(s.choice.pin)} of 4", muted=True, size="sm")


def otp_disabled(s):
    yield InputOTP("123", length=6, label="Code sent", disabled=True)


@docs("choice", "InputOTP")
def input_otp(s):
    yield page(
        "InputOTP",
        "A code of `length` digits, one box per digit; accepts pasting the whole code.",
        demo(otp_basic, "Default", "`on_complete` runs when the last digit goes in.", width=22),
        demo(otp_pin, "Four digits", width=22),
        demo(otp_disabled, "Disabled", width=22),
        props={
            "target": "A text field with the digits.",
            "length": "How many digits.",
            "label": "Label above the boxes.",
            "description": "Hint below.",
            "error": "Error message.",
            "on_change": "Handler that receives the partial text on each edit.",
            "on_complete": "Handler called with the whole code.",
            "disabled": "Turns the field off.",
        },
    )
