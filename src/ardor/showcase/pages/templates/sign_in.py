"""The Sign in page: a centred card and a split screen."""

from __future__ import annotations

from ardor import Button, Card, Center, Checkbox, Column, Form, Heading, Icon, Input, Page, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import SignInState


def sign_in_form(a: SignInState):
    if a.user:
        yield Text(a.user)
        yield Button("Sign out", variant="outline", width="100%", height=11, on_click=SignInState.sign_out)
        return
    email = "Enter your email address" if a.tried and "@" not in a.email.value else None
    password = "Enter your password" if a.tried and not a.password.value else None
    with Form(on_submit=SignInState.sign_in, gap=4):
        yield Input(
            a.email, label="Email", type="email", placeholder="name@example.com", autocomplete="email", error=email,
            size="lg", key="email",
        )  # fmt: skip
        yield Input(
            a.password, label="Password", type="password", autocomplete="current-password", error=password, size="lg",
            key="password",
        )  # fmt: skip
        with Row(justify="between", align="center"):
            yield Checkbox(SignInState.remember, "Remember me")
            yield Button("Forgot password?", variant="link", height=11, pad=0, on_click=SignInState.reset_password)
        yield Button("Sign in", submit=True, width="100%", height=11)


def brand():
    with Row():
        yield Icon("sprout", size=20)
        yield Text("Fernhill Nursery", weight="semibold")


def centered(s):
    with (
        Page(pad=4, css={"background": "var(--muted)"}),
        Center(css={"min-height": "100%"}),
        Column(gap=6, align="center", max_width="24rem"),
    ):
        yield brand()
        with Card(title="Signed in" if s.access.user else "Sign in", width="100%"):
            yield sign_in_form(s.access)


def split(s):
    with Page(pad=0), Row(gap=0, wrap=True, align="stretch", css={"min-height": "100%"}):
        with Column(justify="between", gap=8, pad=8, css={"flex": "1 1 20rem", "background": "var(--muted)"}):
            yield brand()
            with Column(gap=2):
                yield Heading("Trade orders", level=2)
                yield Text("Order by Wednesday noon and collect on Friday from 7:00.", muted=True)
        with Center(pad=8, css={"flex": "1 1 20rem"}), Column(gap=6, max_width="22rem"):
            yield Heading("Signed in" if s.access.user else "Sign in", level=3)
            yield sign_in_form(s.access)


@docs("templates", "Sign in")
def sign_in_page(s):
    yield page(
        "Sign in",
        "The door of an app, in two arrangements over one form.",
        demo(
            centered,
            "Centered card",
            "Errors show under each field after the first try and leave as they are fixed.",
            height=38,
            phone=True,
            parts=(SignInState, sign_in_form, brand),
        ),
        demo(
            split,
            "With a brand panel",
            "Two columns that wrap: on a phone the panel sits above the form.",
            height=38,
            phone=True,
            parts=(SignInState, sign_in_form, brand),
        ),
        also=("Form", "Input", "Checkbox", "Button", "Card", "Center"),
    )
