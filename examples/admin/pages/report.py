"""Report: a Markdown summary (with a Mermaid diagram) next to the same numbers as JSON."""

from __future__ import annotations

from ardor import Card, Code, Grid, Markdown

from ..data import CATEGORIES, metrics, money, paid, percent, share, window
from ..state import Admin

FLOW = """
```mermaid
graph LR
  A[Pending] --> B[Paid]
  A --> C[Cancelled]
  B --> D[Refunded]
  B --> C
```
"""
REPORT = """## December report

Revenue in the last 30 days was **{revenue}**, from {count} orders. The average order was {ticket}.

- {card} of revenue came from cards
- {cancelled} orders were cancelled
- the best-selling category was **{best}**

### Life of an order

Every order starts as Pending and only counts as revenue once it is Paid.
{flow}"""


def report_text(s: Admin) -> str:
    rows = window(s.orders, 30)
    done = paid(rows)
    revenue = sum(o.total for o in done)
    card = sum(o.total for o in done if o.method == "Card")
    best = max(share(tuple(done), "category", CATEGORIES), key=lambda pair: pair[1])[0]
    return REPORT.format(
        revenue=money(revenue),
        count=len(rows),
        ticket=money(revenue / max(1, len(done))),
        card=percent(100 * card / max(1, revenue), False),
        cancelled=sum(o.status == "Cancelled" for o in rows),
        best=best,
        flow=FLOW,
    )


def report_page(s: Admin):
    with Grid(cols="3fr 2fr", gap=4):
        with Card(key="report"):
            yield Markdown(report_text(s))
        with Card(title="Summary as JSON", description="The same as the report, for another tool to read.", key="data"):
            now = metrics(s.orders)
            body = ",\n".join(f'  "{label.lower()}": "{value}"' for label, value, *_ in now)
            yield Code("{\n" + body + "\n}", lang="json")
