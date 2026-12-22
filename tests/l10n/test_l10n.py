"""Locale, formatters and parser (stage a). Page twins: tests/native_l10n.py."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from ardor import (
    Locale,
    format_date,
    format_datetime,
    format_money,
    format_number,
    format_percent,
    format_time,
    parse_number,
)

EN, US, BR, DE, FR, ES = (Locale.of(t) for t in ("en", "en-US", "pt-BR", "de", "fr", "es"))
DAY = date(2026, 12, 21)


@pytest.mark.parametrize(
    ("value", "digits", "loc", "text"),
    [
        (0, None, EN, "0"),
        (0.0, None, EN, "0.00"),
        (-0.001, 2, EN, "0.00"),  # no "-0.00"
        (1234, None, EN, "1,234"),
        (1234.5, None, EN, "1,234.50"),
        (-1234.567, 2, BR, "-1.234,57"),
        (2.675, 2, EN, "2.68"),  # the shortest decimal form, half away from zero
        (-2.5, 0, EN, "-3"),
        (1234567890123, None, DE, "1.234.567.890.123"),
        (1234567.891, 2, FR, "1 234 567,89"),
        (12.5, (0, 4), EN, "12.5"),
        (12.0, (0, 4), EN, "12"),
        (12.0, (2, 4), EN, "12.00"),
        (Decimal("1000.005"), 2, EN, "1,000.01"),
    ],
)
def test_format_number(value, digits, loc, text):
    assert format_number(value, loc, digits=digits) == text


@pytest.mark.parametrize("bad", ["x", None, True, float("nan"), float("inf")])
def test_format_number_rejects_what_is_not_a_number(bad):
    with pytest.raises((TypeError, ValueError)):
        format_number(bad, EN)


@pytest.mark.parametrize(
    ("value", "loc", "currency", "text"),
    [
        (1234.5, EN, None, "$1,234.50"),
        (-1234.5, US, None, "-$1,234.50"),
        (0, US, None, "$0.00"),
        (1234.5, BR, None, "R$ 1.234,50"),
        (-0.004, BR, None, "R$ 0,00"),
        (1234.5, DE, None, "1.234,50 €"),
        (-1234.5, FR, None, "-1 234,50 €"),
        (1234.5, EN, "JPY", "¥1,235"),  # no decimals in JPY
        (1234.5, BR, "USD", "$ 1.234,50"),
        (5, EN, "XYZ", "XYZ5.00"),
    ],
)
def test_format_money(value, loc, currency, text):
    assert format_money(value, loc, currency=currency) == text


def test_format_percent_takes_percent_points():
    assert format_percent(12.5, EN) == "12.5%"
    assert format_percent(12.5, BR) == "12,5%"
    assert format_percent(12.5, DE) == "12,5 %"
    assert format_percent(7, EN, digits=0) == "7%"


@pytest.mark.parametrize(
    ("loc", "style", "text"),
    [
        (EN, "short", "21/12/2026"),
        (US, "short", "12/21/2026"),
        (DE, "short", "21.12.2026"),
        (replace(EN, date="iso"), "short", "2026-12-21"),
        (EN, "medium", "21 Dec 2026"),
        (EN, "long", "21 December 2026"),
        (EN, "full", "Monday 21 December 2026"),
        (US, "full", "Monday, December 21, 2026"),
        (US, "medium", "Dec 21, 2026"),
        (BR, "long", "21 de dezembro de 2026"),
        (BR, "month_year", "dezembro de 2026"),
        (ES, "full", "lunes, 21 de diciembre de 2026"),
        (DE, "long", "21. Dezember 2026"),
        (FR, "day_month", "21 déc."),
    ],
)
def test_format_date(loc, style, text):
    assert format_date(DAY, loc, style=style) == text


def test_unknown_date_style_raises():
    with pytest.raises(ValueError, match="unknown date style"):
        format_date(DAY, EN, style="tiny")


def test_time_follows_the_clock_of_the_locale():
    moment = datetime(2026, 12, 21, 15, 5, 9)
    assert format_time(moment, EN) == "15:05"
    assert format_time(moment, US) == "3:05 PM"
    assert format_time(moment, US, seconds=True) == "3:05:09 PM"
    assert format_time(datetime(2026, 1, 1, 0, 30), US) == "12:30 AM"
    assert format_datetime(moment, BR) == "21/12/2026 15:05"


def test_time_zone_moves_an_aware_datetime_and_keeps_dst():
    ny = replace(US, time_zone="America/New_York")
    before = datetime(2026, 3, 8, 6, 59, tzinfo=UTC)  # 1:59 EST, a minute before the clocks go forward
    after = datetime(2026, 3, 8, 7, 0, tzinfo=UTC)  # 3:00 EDT
    assert format_datetime(before, ny) == "03/08/2026 1:59 AM"
    assert format_datetime(after, ny) == "03/08/2026 3:00 AM"
    sp = replace(BR, time_zone="Asia/Tokyo")
    assert format_datetime(datetime(2026, 12, 21, 20, 0, tzinfo=UTC), sp) == "22/12/2026 05:00"
    assert format_datetime(datetime(2026, 12, 21, 20, 0), sp) == "21/12/2026 20:00"  # naive: as it comes


@pytest.mark.parametrize(
    ("make", "text"),
    [
        (lambda: Locale(currency="usd"), "currency"),
        (lambda: Locale(time_zone="Mars/Base"), "time zone"),
        (lambda: Locale(week_start=7), "week_start"),
        (lambda: Locale(date="ymd"), "date"),
        (lambda: Locale(language="EN"), "language"),
        (lambda: Locale.of("xx-YY"), "no preset"),
    ],
)
def test_locale_validation_names_the_problem(make, text):
    with pytest.raises(ValueError, match=text):
        make()


def test_presets_and_languages():
    assert Locale.of("pt_br") is Locale.of("pt-BR") is Locale.of("pt")
    assert Locale.of("en-US").week_start == 6
    assert Locale(language="it").names.months[0] == "January"  # no table: English names, pass the fields you need


@pytest.mark.parametrize("loc", [EN, US, BR, DE, FR, ES])
@pytest.mark.parametrize("value", [0, 7, -1234, 1234567, 1234.5, -0.25, 1e6 + 0.5])
def test_parse_number_round_trips_what_format_number_shows(loc, value):
    digits = (0, 4)
    assert parse_number(format_number(value, loc, digits=digits), loc) == pytest.approx(value)


def test_parse_number_reads_money_percent_and_rejects_noise():
    assert parse_number("R$ 1.234,50", BR) == 1234.5
    assert parse_number("$1,234.50", US) == 1234.5
    assert parse_number("12,5 %", DE) == 12.5
    assert parse_number("-3", EN) == -3
    assert isinstance(parse_number("3", EN), int)
    for bad in ("", "abc", "1.2.3,4,5x", "--1"):
        with pytest.raises(ValueError, match="not a number"):
            parse_number(bad, BR)
