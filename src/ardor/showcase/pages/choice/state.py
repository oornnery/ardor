"""The choice group state: what its demos change."""

from __future__ import annotations

from datetime import time

from ardor import State, toast

OTP_CODE = "482913"


class ChoiceState(State):
    framework: str | None = "fastapi"
    stack: tuple[str, ...] = ("python", "sql")
    topics: tuple[str, ...] = ("python",)
    lang: str | None = None
    searching: bool = False
    more_langs: bool = False
    status: str | None = "review"
    tags: tuple[str, ...] = ("python", "ui")
    recipients: tuple[str, ...] = ()
    day: str = "2026-12-22"
    window_day: str = "2026-12-15"
    deadline: str = ""
    trip: str = "2027-01-10"
    holiday: tuple[str, str] = ("2026-12-21", "2026-12-26")
    stay: tuple[str, str] = ("", "")
    monday_day: str = "2026-12-22"
    color: str = "#6366f1"
    brand: str = "#22c55e"
    chosen: tuple[str, ...] = ("ann", "cara")
    plans: tuple[str, ...] = ("pro",)
    otp: str = ""
    otp_state: str = "idle"
    pin: str = ""
    stars: int = 3
    nps: int = 8
    codecs: tuple[str, ...] = ("opus", "pcmu")

    def toggle_searching(self) -> None:
        self.searching = not self.searching

    def toggle_langs(self) -> None:
        self.more_langs = not self.more_langs
        if not self.more_langs and self.lang == "ruby":
            self.lang = None

    def check_code(self, code: str) -> None:
        ok = code == OTP_CODE
        self.otp_state = "ok" if ok else "wrong"
        toast("Code confirmed" if ok else "Wrong code", tone="success" if ok else "destructive")

    def clear_code(self) -> None:
        self.otp, self.otp_state = "", "idle"

    def type_otp(self, code: str) -> None:
        self.otp = code
        if self.otp_state != "idle":
            self.otp_state = "idle"

    def pick_swatch(self, color: str) -> None:
        self.brand = color

    def set_plans(self, plans: tuple[str, ...]) -> None:
        self.plans = plans


class TimeState(State):
    start: time | None = time(9, 30)
    meeting: time | None = None
    alarm: time | None = time(18, 45)
    stopwatch: time | None = time(0, 1, 30)
    shift: time | None = None
    clearable: time | None = time(12, 0)
