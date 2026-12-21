"""Names and separators of the built-in languages.

Python has no CLDR and the page must show the same text as Python, so the names live in this one table and the page
gets them with the locale (`Locale.to_json`). Languages not listed here use the English names; build the locale you
need by passing the fields to `Locale(...)`.
"""

from __future__ import annotations

from typing import NamedTuple

NBSP = " "
NNBSP = " "
_STYLE_KEYS = ("medium", "long", "month_year", "day_month", "full")


class Lang(NamedTuple):
    months: tuple[str, ...]
    months_short: tuple[str, ...]
    weekdays: tuple[str, ...]  # Monday first, like `date.weekday()`
    weekdays_short: tuple[str, ...]
    decimal: str
    group: str
    money_after: bool  # `1.234,50 €` instead of `R$ 1.234,50`
    money_gap: str  # between the symbol and the number
    percent_gap: str
    zero_is_one: bool  # the plural `one` also covers 0 (Portuguese, French)
    styles: dict[str, str]


def _words(text: str) -> tuple[str, ...]:
    return tuple(text.split())


def _styles(*patterns: str) -> dict[str, str]:
    return dict(zip(_STYLE_KEYS, patterns, strict=True))


_EN_MONTHS = _words("January February March April May June July August September October November December")
_EN_DAYS = _words("Monday Tuesday Wednesday Thursday Friday Saturday Sunday")

EN = Lang(
    _EN_MONTHS,
    tuple(m[:3] for m in _EN_MONTHS),
    _EN_DAYS,
    tuple(d[:3] for d in _EN_DAYS),
    ".",
    ",",
    False,
    "",
    "",
    False,
    _styles("{d} {mmm} {yyyy}", "{d} {mmmm} {yyyy}", "{mmmm} {yyyy}", "{d} {mmm}", "{wwd} {d} {mmmm} {yyyy}"),
)
# English with the month first (`en-US`): the `date="mdy"` order picks these patterns
EN_MDY_STYLES = _styles(
    "{mmm} {d}, {yyyy}", "{mmmm} {d}, {yyyy}", "{mmmm} {yyyy}", "{mmm} {d}", "{wwd}, {mmmm} {d}, {yyyy}"
)

PT = Lang(
    _words("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro"),
    _words("jan fev mar abr mai jun jul ago set out nov dez"),
    _words("segunda-feira terça-feira quarta-feira quinta-feira sexta-feira sábado domingo"),
    _words("seg ter qua qui sex sáb dom"),
    ",",
    ".",
    False,
    NBSP,
    "",
    True,
    _styles(
        "{d} de {mmm} de {yyyy}",
        "{d} de {mmmm} de {yyyy}",
        "{mmmm} de {yyyy}",
        "{d} de {mmm}",
        "{wwd}, {d} de {mmmm} de {yyyy}",
    ),
)
ES = Lang(
    _words("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"),
    _words("ene feb mar abr may jun jul ago sep oct nov dic"),
    _words("lunes martes miércoles jueves viernes sábado domingo"),
    _words("lun mar mié jue vie sáb dom"),
    ",",
    ".",
    True,
    NBSP,
    NBSP,
    False,
    PT.styles | {"month_year": "{mmmm} de {yyyy}"},
)
DE = Lang(
    _words("Januar Februar März April Mai Juni Juli August September Oktober November Dezember"),
    _words("Jan Feb Mär Apr Mai Jun Jul Aug Sep Okt Nov Dez"),
    _words("Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag"),
    _words("Mo Di Mi Do Fr Sa So"),
    ",",
    ".",
    True,
    NBSP,
    NBSP,
    False,
    _styles("{d}. {mmm} {yyyy}", "{d}. {mmmm} {yyyy}", "{mmmm} {yyyy}", "{d}. {mmm}", "{wwd}, {d}. {mmmm} {yyyy}"),
)
FR = Lang(
    _words("janvier février mars avril mai juin juillet août septembre octobre novembre décembre"),
    _words("janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc."),
    _words("lundi mardi mercredi jeudi vendredi samedi dimanche"),
    _words("lun. mar. mer. jeu. ven. sam. dim."),
    ",",
    NNBSP,
    True,
    NBSP,
    NNBSP,
    True,
    _styles("{d} {mmm} {yyyy}", "{d} {mmmm} {yyyy}", "{mmmm} {yyyy}", "{d} {mmm}", "{wwd} {d} {mmmm} {yyyy}"),
)
LANGS: dict[str, Lang] = {"en": EN, "pt": PT, "es": ES, "de": DE, "fr": FR}

# 24 h and 12 h clock patterns (`{ap}` is AM/PM)
CLOCK_24 = "{HH}:{mi}"
CLOCK_12 = "{h}:{mi} {ap}"
CLOCK_24_S = "{HH}:{mi}:{ss}"
CLOCK_12_S = "{h}:{mi}:{ss} {ap}"
SYMBOLS = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "BRL": "R$",
    "JPY": "¥",
    "CNY": "CN¥",
    "INR": "₹",
    "CAD": "CA$",
    "AUD": "A$",
    "MXN": "MX$",
    "KRW": "₩",
}
ZERO_DECIMALS = frozenset({"JPY", "KRW", "CLP", "VND", "ISK", "PYG", "UGX", "XAF", "XOF", "XPF"})
