"""The Form page."""

from __future__ import annotations

from ardor import Button, Form, Input, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def form_signup(s):
    i = s.inputs
    if i.f_done:
        yield Text(f"Done, {i.f_name.value}. We sent the receipt to {i.f_email.value}.")
        yield Button("Sign up someone else", variant="outline", on_click=InputsState.reset_form)
        return
    with Form(on_submit=InputsState.submit_form):
        yield Input(i.f_name, label="Full name", placeholder="Mary Smith", error=i.f_name_error or None)
        yield Input(
            i.f_email, label="Email", type="email", placeholder="name@example.com", error=i.f_email_error or None
        )
        with Row(justify="end"):
            yield Button("Sign up", icon="user-plus", submit=True)


@docs("inputs", "Form")
def form(s):
    yield page(
        "Form",
        "A `<form>`: Enter in a field or `Button(submit=True)` sends `on_submit`, without reloading the page.",
        demo(
            form_signup,
            "Sign-up with validation",
            "The handler validates in Python and writes the errors to the state.",
            width=24,
        ),
        props={
            "on_submit": "Handler called on submit (Enter or a `submit` button).",
        },
    )
