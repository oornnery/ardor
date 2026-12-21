"""Sample data of the note pages: properties, search documents and tags."""

from __future__ import annotations

from datetime import date

from ardor import Block, DataField, Property

PEOPLE = ("Ana Souza", "Bruno Lima", "Carla Reis")
FIELDS = (
    Property("summary", "Summary", "text"),
    DataField("status", "Status", "select", ("Idea", "Draft", "Done")),
    Property("owner", "Owner", "person", PEOPLE),
    Property("due", "Due date", "date"),
    Property("budget", "Budget", "number"),
    Property("labels", "Labels", "multiselect", ("travel", "work", "family", "health")),
    Property("pinned", "Pinned", "checkbox"),
    Property("link", "Link", "url"),
)
VALUES = (
    ("summary", "A week by the sea."),
    ("status", "Draft"),
    ("owner", "Ana Souza"),
    ("due", date(2026, 7, 14)),
    ("budget", 1800),
    ("labels", ("travel", "family")),
    ("pinned", False),
    ("link", "https://example.com/trip"),
)
NOTE_FIELDS = FIELDS[1:4]
NOTE_VALUES = tuple(v for v in VALUES if v[0] in ("status", "owner", "due"))
NOTE_BLOCKS = (
    Block("a", "paragraph", "Flights are booked. Next: the hotel and a **rental car** for the coast road."),
    Block("b", "h2", "To do"),
    Block("c", "todo", "Book the hotel", checked=True),
    Block("d", "todo", "Pack light: one bag each"),
)
TAGGED = (
    ("python", "ui", "notes"),
    ("python", "tests"),
    ("python", "notes"),
    ("ui", "design"),
    ("design",),
    ("python", "ui"),
    ("travel", "notes"),
)
DOCS = {
    "trip": (
        Block("t1", "h1", "Trip plan"),
        Block(
            "t2", "paragraph", "Flights are booked for July. The hotel is near the sea, so pack light and bring a hat."
        ),
        Block("t3", "paragraph", "Rental car: the coast road is long, and the car matters more than the hotel."),
    ),
    "reading": (
        Block("r1", "h1", "Reading list"),
        Block("r2", "paragraph", "A book about the sea, one about cities, and a long novel for the flight."),
    ),
    "garden": (
        Block("g1", "h1", "Garden notes"),
        Block("g2", "paragraph", "The tomatoes want sun and the herbs want shade. Water at night, not at noon."),
        Block("g3", "paragraph", "Buy a hat for the summer. A hat helps more than a new hose."),
    ),
    "budget": (
        Block("b1", "h1", "Budget"),
        Block("b2", "bullet", "Hotel: the biggest line, check the price again in June."),
        Block("b3", "bullet", "Rental car and fuel."),
    ),
}
