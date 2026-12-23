"""The templates group state: one class per screen, with the sample data as its defaults."""

from __future__ import annotations

from typing import NamedTuple

from ardor import Field, State, focus, toast


class Order(NamedTuple):
    customer: str
    status: str
    total: float
    number: str


class Period(NamedTuple):
    stats: tuple[tuple[str, str, str], ...]  # label, value, change against the period before
    labels: tuple[str, ...]
    sales: tuple[int, ...]


class DashboardState(State):
    page: str = "Overview"
    pages: tuple[tuple[str, str], ...] = (
        ("Overview", "layout-dashboard"),
        ("Orders", "package"),
        ("Stock", "boxes"),
        ("Customers", "users"),
    )
    period: str = "week"
    collapsed: bool = False
    orders: tuple[Order, ...] = (
        Order("Lena Hart", "New", 64.5, "1048"),
        Order("Cafe Luz", "New", 312.0, "1047"),
        Order("Tom Reyes", "Packed", 28.0, "1046"),
        Order("Mira Patel", "Sent", 91.25, "1045"),
        Order("Nord Lab", "Sent", 148.0, "1044"),
    )
    stock: tuple[tuple[str, int, float], ...] = (
        ("Ethiopia Guji 250 g", 84, 16.5),
        ("Colombia Huila 250 g", 12, 14.0),
        ("House blend 1 kg", 40, 38.0),
    )
    periods: tuple[tuple[str, Period], ...] = (
        (
            "week",
            Period(
                (
                    ("Revenue", "$4,820", "+8%"),
                    ("Orders", "96", "+5%"),
                    ("Average order", "$50.20", "+3%"),
                    ("Returns", "2", "-1"),
                ),
                ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
                (540, 610, 580, 720, 890, 960, 520),
            ),
        ),
        (
            "month",
            Period(
                (
                    ("Revenue", "$19,340", "+12%"),
                    ("Orders", "381", "+9%"),
                    ("Average order", "$50.80", "+2%"),
                    ("Returns", "7", "-3"),
                ),
                ("Week 1", "Week 2", "Week 3", "Week 4"),
                (4310, 4780, 5430, 4820),
            ),
        ),
    )

    def open(self, page: str) -> None:
        self.page = page

    def send(self, order: Order) -> None:
        self.orders = tuple(o._replace(status="Sent") if o.number == order.number else o for o in self.orders)
        toast(f"Order {order.number} marked as sent", tone="success")


class Message(NamedTuple):
    id: int
    sender: str
    subject: str
    time: str
    body: str
    folder: str = "Inbox"
    unread: bool = False
    replies: tuple[str, ...] = ()


class MailState(State):
    folder: str = "Inbox"
    picked: int | None = None  # on a phone: None shows the list, a message takes the whole screen
    search: Field = Field()
    reply: Field = Field()
    messages: tuple[Message, ...] = (
        Message(
            1,
            "Nora Lindqvist",
            "Floor plan for the workshop",
            "09:42",
            "Hi,\n\nThe revised plan moves the workbench under the north window and keeps two metres free around the "
            "saw. The sockets on the east wall stay where they are.\n\nCould you confirm the width of the door "
            "before Thursday? The electrician starts on Friday morning.\n\nNora",
            unread=True,
        ),
        Message(
            2,
            "Paulo Mendes",
            "Invoice 2214",
            "08:15",
            "Good morning,\n\nInvoice 2214 for the oak boards is ready. The total is 1,180.00 and payment is due on "
            "the 30th.\n\nThe boards can be picked up from Tuesday, between 8:00 and 16:00.\n\nPaulo",
            unread=True,
        ),
        Message(
            3,
            "Iris Kemp",
            "Notes from Monday",
            "Tue",
            "Three things we agreed on:\n\n1. Open the bookings on the first of the month.\n2. Keep groups at eight "
            "people.\n3. Send the list of tools a week before each class.\n\nIris",
        ),
        Message(
            4,
            "Samir Haddad",
            "Photos of the finished shelves",
            "Mon",
            "The shelves are up and level. I used the long brackets in the end, since the wall is not even.\n\n"
            "Thank you for the advice on the oil. Two coats were enough.\n\nSamir",
        ),
        Message(
            5,
            "City Permits Office",
            "Your permit was approved",
            "Dec 4",
            "The permit for the change of use of the ground floor was approved.\n\nKeep a printed copy on site while "
            "the work is under way.",
            folder="Archive",
        ),
    )

    def show(self, folder: str) -> None:
        self.folder, self.picked = folder, None

    def open(self, id: int) -> None:
        self.picked, self.reply = id, Field()
        self.messages = tuple(m._replace(unread=False) if m.id == id else m for m in self.messages)

    def close(self) -> None:
        self.picked = None

    def move(self, folder: str) -> None:
        self.messages = tuple(m._replace(folder=folder) if m.id == self.picked else m for m in self.messages)
        self.picked = None
        toast(f"Moved to {folder}")

    def mark_unread(self) -> None:
        self.messages = tuple(m._replace(unread=True) if m.id == self.picked else m for m in self.messages)
        self.picked = None

    def send(self) -> None:
        text = self.reply.value.strip()
        self.messages = tuple(
            m._replace(replies=(*m.replies, text)) if m.id == self.picked else m for m in self.messages
        )
        self.reply = Field()


class SettingsState(State):
    section: str = "Profile"
    sections: tuple[tuple[str, str], ...] = (("Profile", "user"), ("Notifications", "bell"), ("Security", "shield"))
    name: Field = Field("Clara Winther")
    email: Field = Field("clara@example.com")
    saved: tuple[str, str] = ("Clara Winther", "clara@example.com")
    language: str = "en"
    week_start: str = "monday"
    mentions: bool = True
    digest: bool = True
    digest_day: str = "monday"
    product_news: bool = False
    two_step: bool = True
    sign_out: str = "30"
    devices: tuple[tuple[str, str], ...] = (
        ("Firefox on Linux", "This device"),
        ("Safari on iPhone", "Yesterday, 21:10"),
    )

    @property
    def changed(self) -> bool:
        return (self.name.value, self.email.value) != self.saved

    def show(self, section: str) -> None:
        self.section = section

    def save(self) -> None:
        self.saved = (self.name.value, self.email.value)
        toast("Profile saved", tone="success")

    def discard(self) -> None:
        self.name, self.email = Field(self.saved[0]), Field(self.saved[1])

    def end_session(self, device: str) -> None:
        self.devices = tuple(d for d in self.devices if d[0] != device)
        toast(f"Signed out of {device}")


class Document(NamedTuple):
    id: str
    folder: str
    title: str
    status: str
    owner: str
    text: str


class PanesState(State):
    pane: str = "document"  # the one a phone shows
    sizes: tuple[float, ...] = (24.0, 48.0, 28.0)
    folders: tuple[str, ...] = ("Handbook", "Projects")  # the open ones
    picked: str = "onboarding"
    documents: tuple[Document, ...] = (
        Document(
            "onboarding",
            "Handbook",
            "First week",
            "Published",
            "Ana Duarte",
            "Day one is for accounts, the laptop and lunch with the team.\n\nFrom the second day, pair with somebody "
            "on a small change and take it all the way to release.\n\nBy Friday, write down what was hard to find. The "
            "next person starts from your notes.",
        ),
        Document(
            "leave",
            "Handbook",
            "Time off",
            "Published",
            "Ana Duarte",
            "Ask for time off two weeks ahead for up to five days, and six weeks ahead for more.\n\nPublic holidays "
            "follow the country where you live.",
        ),
        Document(
            "website",
            "Projects",
            "Website refresh",
            "In review",
            "Leo Brandt",
            "The new site has four pages: home, services, prices and contact.\n\nThe text is ready. The photos are "
            "booked for the 14th.",
        ),
        Document(
            "archive",
            "Projects",
            "Photo archive",
            "Draft",
            "Leo Brandt",
            "Move the photos from the old server to one folder per year, and keep the original file names.",
        ),
    )

    def open(self, id: str) -> None:
        if any(d.id == id for d in self.documents):  # a folder only opens and closes
            self.picked, self.pane = id, "document"

    def write(self, text: str) -> None:
        self.update(text=text)

    def set_status(self, status: str) -> None:
        self.update(status=status)

    def update(self, **changes: str) -> None:
        self.documents = tuple(d._replace(**changes) if d.id == self.picked else d for d in self.documents)


class SignInState(State):
    email: Field = Field()
    password: Field = Field()
    remember: bool = True
    tried: bool = False
    user: str = ""

    def sign_in(self) -> None:
        self.tried = True
        if "@" in self.email.value and self.password.value:
            self.user, self.password, self.tried = self.email.value, Field(), False

    def reset_password(self) -> None:
        self.tried = "@" not in self.email.value
        if not self.tried:
            toast("Reset link sent", description=f"Check the inbox of {self.email.value}.")

    def sign_out(self) -> None:
        self.user = ""


class Product(NamedTuple):
    name: str
    detail: str
    price: int
    count: int = 1


class CheckoutState(State):
    step: int = 0
    tried: bool = False
    name: Field = Field()
    street: Field = Field()
    city: Field = Field()
    postcode: Field = Field()
    delivery: str = "standard"
    payment: str = "card"
    items: tuple[Product, ...] = (Product("Desk lamp", "Brass", 89), Product("Wool blanket", "Grey, 130 x 180 cm", 64))

    @property
    def shipping(self) -> int:
        return 15 if self.delivery == "express" else 0

    @property
    def total(self) -> int:
        return sum(p.price * p.count for p in self.items) + self.shipping

    def set_count(self, name: str, count: int) -> None:
        self.items = tuple(p._replace(count=count) if p.name == name else p for p in self.items)

    def back(self) -> None:
        self.step -= 1

    def next(self) -> None:
        self.tried = True
        missing = [key for key in ("name", "street", "city", "postcode") if not getattr(self, key).value.strip()]
        if missing:
            focus(missing[0])
            return
        self.step, self.tried = self.step + 1, False

    def restart(self) -> None:
        self.step = 0


class Entry(NamedTuple):
    id: int
    day: str
    time: str
    author: str
    place: str
    text: str
    saved: bool = False
    mention: bool = False


class FeedState(State):
    tab: str = "Log"
    unread: int = 2
    writing: bool = False
    note: Field = Field()
    entries: tuple[Entry, ...] = (
        Entry(6, "Today", "10:20", "Marta Silva", "Greenhouse 2", "Moved the tomato seedlings to the lower shelves. "
              "The upper ones were at 31 degrees by ten. Clara, can you order more shade cloth?", mention=True),
        Entry(5, "Today", "08:05", "Owen Price", "North field", "Irrigation line in row 12 repaired. Pressure is back "
              "to normal in the whole block.", saved=True),
        Entry(4, "Yesterday", "17:40", "Marta Silva", "Cold room", "42 crates of apples stored. Space left for about "
              "60 more. Clara, please tell the driver.", mention=True),
        Entry(3, "Yesterday", "11:15", "Hugo Lang", "Tool shed", "The small tiller needs a new belt. Ordered, arrives "
              "on Thursday."),
        Entry(2, "Monday", "16:30", "Owen Price", "North field", "Sowed rye in rows 1 to 8 as winter cover."),
        Entry(1, "Monday", "09:00", "Hugo Lang", "Greenhouse 1", "Changed the filters of both fans."),
    )  # fmt: skip

    def show(self, tab: str) -> None:
        self.tab, self.writing = tab, False
        if tab == "Mentions":
            self.unread = 0

    def compose(self) -> None:
        self.tab, self.writing = "Log", True
        focus("note")

    def cancel(self) -> None:
        self.writing, self.note = False, Field()

    def post(self) -> None:
        text = self.note.value.strip()
        if not text:
            focus("note")
            return
        entry = Entry(len(self.entries) + 1, "Today", "Now", "You", "Office", text)
        self.entries = (entry, *self.entries)
        self.cancel()

    def toggle_saved(self, id: int) -> None:
        self.entries = tuple(e._replace(saved=not e.saved) if e.id == id else e for e in self.entries)
