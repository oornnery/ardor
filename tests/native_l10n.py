"""Native scenario for localisation: `UI.fmt` gives the same text as Python's formatters, in every preset and zone."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from typing import Any

from ardor import (
    App,
    Locale,
    State,
    Text,
    format_date,
    format_datetime,
    format_money,
    format_number,
    format_percent,
    format_time,
    parse_number,
)
from ardor.l10n.locale import PRESETS

NUMBERS = [0, 1, -1, 7, 999, 1000, -1234, 1234567, 1234567890123, 0.5, -0.001, 12.5, 1234.5, -1234.567, 2.675, 1.005,
           999999.995, 0.1 + 0.2, 1e15 + 0.5, 123456.789e3]  # fmt: skip
DIGITS = [0, 1, 2, (0, 4), (2, 3)]
MONEY = [0, 5, -5.5, 1234.5, -1234.567, 999999.995, 0.004, 1e9]
CURRENCIES = [None, "JPY", "EUR", "BRL"]
DAYS = ["2026-12-21", "2026-01-05", "2024-02-29", "2026-07-04"]
STYLES = ["short", "medium", "long", "month_year", "day_month", "full"]
# instants around the clocks changing in New York, Sao Paulo (no DST since 2019) and Sydney
INSTANTS = ["2026-03-08T06:59:00Z", "2026-03-08T07:00:00Z", "2026-11-01T05:30:00Z", "2026-11-01T06:30:00Z",
            "2026-12-21T23:59:59Z", "2026-04-04T15:45:10+00:00"]  # fmt: skip
CHUNK = 400  # cases per round trip to the page
ZONES = [None, "America/New_York", "America/Sao_Paulo", "Australia/Sydney", "Asia/Kolkata"]


class Idle(State):
    pass


def l10n_app() -> App[Any]:
    return App(Idle(), lambda s: Text("l10n"))


Case = tuple[str, Locale, list[Any], str]  # (UI.fmt function, locale, its arguments, Python's text)


def _cases() -> list[Case]:
    """Every preset in every zone: the same inputs through the Python formatters."""
    out: list[Case] = []
    for base in PRESETS.values():
        for zone in ZONES:
            loc = replace(base, time_zone=zone)
            for n in NUMBERS:
                for d in DIGITS:
                    out.append(("number", loc, [n, d], format_number(n, loc, digits=d)))
                    pd = d if isinstance(d, int) else 1
                    out.append(("percent", loc, [n, pd], format_percent(n, loc, digits=pd)))
            for m in MONEY:
                out += [("money", loc, [m, c], format_money(m, loc, currency=c)) for c in CURRENCIES]
            for day in DAYS:
                at = datetime.fromisoformat(day)
                out += [("date", loc, [day, st], format_date(at, loc, style=st)) for st in STYLES]
            for iso in INSTANTS:
                at = datetime.fromisoformat(iso)
                out += [("time", loc, [iso, sec], format_time(at, loc, seconds=sec)) for sec in (False, True)]
                out.append(("datetime", loc, [iso, "long", True], format_datetime(at, loc, style="long", seconds=True)))
            for n in (0, 7, -1234, 1234567, 1234.5, -0.25):
                text = format_number(n, loc, digits=(0, 4))
                out.append(("parse", loc, [text], str(parse_number(text, loc))))
    return out


def l10n(page: Any) -> dict[str, Any]:
    """The same inputs through `UI.fmt` and through Python: the strings must be equal, one by one."""
    cases = _cases()
    mismatches: list[str] = []
    for start in range(0, len(cases), CHUNK):
        chunk = cases[start : start + CHUNK]
        calls = json.dumps([[name, loc.to_json(), args] for name, loc, args, _ in chunk])
        got = page.js(
            f"(() => {{ const out = []; for (const [fn, loc, args] of {calls}) {{ UI.locale = loc;"
            " const v = UI.fmt[fn](...args); out.push(fn === 'parse' ? String(v) : v); } return out; })()"
        )
        for (name, loc, args, want), have in zip(chunk, got, strict=True):
            if have != want:
                mismatches.append(f"{name}{args} {loc.tag}/{loc.time_zone}: page {have!r} python {want!r}")
    assert not mismatches, f"{len(mismatches)} of {len(cases)} differ:\n" + "\n".join(mismatches[:20])
    return {"cases": len(cases)}
