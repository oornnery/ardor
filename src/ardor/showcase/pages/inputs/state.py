"""The inputs group state: what its demos change."""

from __future__ import annotations

import re

from ardor import Field, State, copy, toast

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


CITIES = [
    ("ny", "New York"),
    ("la", "Los Angeles"),
    ("chi", "Chicago"),
    ("hou", "Houston"),
    ("phx", "Phoenix"),
    ("phi", "Philadelphia"),
    ("sa", "San Antonio"),
    ("sd", "San Diego"),
    ("dal", "Dallas"),
    ("sj", "San Jose"),
]


class InputsState(State):
    name: Field = Field()
    id_number: Field = Field()
    phone: Field = Field()
    plate: Field = Field()
    search: Field = Field()
    email: Field = Field()
    password: Field = Field()
    typed: Field = Field()
    city_q: Field = Field("New York")
    handle: Field = Field("@ardor")
    group_typed: Field = Field()
    group_sent: int = 0
    sent: int = 0
    submitted: str = ""
    bio: Field = Field()
    notes: Field = Field()
    record_key: str = "ctrl+shift+r"
    qty: int = 1
    price: float = 9.5
    site: Field = Field("ardor.dev")
    query: Field = Field()
    token: Field = Field("ard_live_4f9c2a")
    option_a: bool = True
    option_b: bool = False
    option_c: bool = False
    terms: bool = False
    plan: str = "pro"
    shipping: str = "standard"
    airplane: bool = False
    radio_h: str = "m"
    plan_desc: str = "pro"
    level: int = 60
    bubble_span: tuple[int, int] = (25, 75)
    vertical: int = 50
    updates: bool = True
    marketing: bool = False
    country: str | None = None
    status: str = "ok"
    food: str | None = None
    city_pick: str | None = None
    all_cities: bool = False
    volume: int = 40
    span: tuple[int, int] = (20, 70)
    temperature: float = 21.5
    street: Field = Field()
    city: Field = Field()
    zip: Field = Field()
    f_name: Field = Field()
    f_email: Field = Field()
    f_name_error: str = ""
    f_email_error: str = ""
    f_done: bool = False

    def typed_changed(self, text: str) -> None:
        self.typed = Field(text)
        self.sent += 1

    def group_changed(self, text: str) -> None:
        self.group_typed = Field(text)
        self.group_sent += 1

    def toggle_cities(self) -> None:
        self.all_cities = not self.all_cities
        if not self.all_cities and self.city_pick not in dict(CITIES[:3]):
            self.city_pick = None

    def submit_search(self) -> None:
        toast("Searching", description=self.search.value or "everything")

    def copy_token(self) -> None:
        copy(self.token.value)
        toast("Token copied")

    def accept_terms(self) -> None:
        toast("Terms accepted", tone="success")

    def set_all(self, checked: bool) -> None:
        self.option_a = self.option_b = self.option_c = checked

    def submit_form(self) -> None:
        name, email = self.f_name.value.strip(), self.f_email.value.strip()
        self.f_name_error = "" if len(name.split()) >= 2 else "Enter first and last name."
        self.f_email_error = "" if EMAIL.match(email) else "Enter a valid email, like name@example.com."
        self.f_done = not (self.f_name_error or self.f_email_error)
        if self.f_done:
            toast("Sign-up sent", tone="success", description=name)

    def reset_form(self) -> None:
        self.f_name, self.f_email = Field(), Field()
        self.f_name_error = self.f_email_error = ""
        self.f_done = False
