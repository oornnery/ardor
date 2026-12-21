"""Date formatting shared by the Calendar and DatePicker pages."""

from __future__ import annotations

from datetime import date


def dmy(iso: str) -> str:
    """`2026-12-22` → `22/12/2026`."""
    return date.fromisoformat(iso).strftime("%d/%m/%Y") if iso else "none"
