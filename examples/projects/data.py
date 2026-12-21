"""Sample people, tasks and code for the Pillar project manager: no UI, no state."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time

from ardor.components.content import Tone

TODAY = date(2026, 12, 20)
ALL = "all"
LANES = (("todo", "To do"), ("doing", "In progress"), ("review", "In review"), ("done", "Done"))
TAGS: dict[str, Tone] = {"Bug": "destructive", "Improvement": "default", "Docs": "secondary", "Infra": "warning"}
MAX_FILE = 5 * 2**20


@dataclass(frozen=True, slots=True)
class Person:
    name: str
    role: str
    phone: str
    id_number: str


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    title: str
    assignee: str
    due: date
    at: time
    tag: str
    column: str = "todo"


PEOPLE = (
    Person("Marina Costa", "Product manager", "(212) 555-0101", "123-45-6789"),
    Person("Rafael Nogueira", "Back-end engineer", "(212) 555-0102", "234-56-7890"),
    Person("Juliana Pires", "Designer", "(212) 555-0103", "345-67-8901"),
    Person("Thiago Moreira", "Front-end engineer", "(212) 555-0104", "456-78-9012"),
    Person("Beatriz Lima", "QA", "(212) 555-0105", "567-89-0123"),
    Person("Lucas Ferreira", "DevOps", "(212) 555-0106", "678-90-1234"),
)
TASKS = (
    Task("t1", "Fix shipping cost for rural zip codes", "Rafael Nogueira", date(2026, 12, 22), time(10), "Bug", "todo"),
    Task("t2", "Document the orders API", "Beatriz Lima", date(2026, 12, 28), time(15), "Docs", "todo"),
    Task("t3", "New checkout flow", "Juliana Pires", date(2026, 12, 23), time(9, 30), "Improvement", "doing"),
    Task("t4", "Search screen with filters", "Thiago Moreira", date(2026, 12, 26), time(14), "Improvement", "doing"),
    Task("t5", "Move the database to the new region", "Lucas Ferreira", date(2026, 12, 30), time(8), "Infra", "review"),
    Task("t6", "Review the app copy", "Marina Costa", date(2026, 12, 18), time(17), "Docs", "done"),
)
BEFORE = """def shipping(zip_code: str, weight: float) -> float:
    base = 12.0
    if zip_code.startswith("0"):
        base += 4.5
    return base + weight * 1.8
"""
AFTER = '''def shipping(zip_code: str, weight: float, rural: bool = False) -> float:
    """Shipping cost in dollars; rural zip codes pay the extended delivery fee."""
    base = 12.0
    if zip_code.startswith("0"):
        base += 4.5
    if rural:
        base += 9.9
    return round(base + weight * 1.8, 2)
'''
