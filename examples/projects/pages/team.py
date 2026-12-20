"""Team: pick who is on the project, add a person (masked phone and ID) and see the contacts."""

from __future__ import annotations

from ardor import Avatar, AvatarGroup, Button, Card, Column, Form, Grid, Input, Item, ItemGroup, Row, TransferList

from ..state import Projects


def team_page(s: Projects):
    members = [p for p in s.people if p.name in s.members]
    with Grid(cols=2, gap=4):
        with Card(title="On the project", description=f"{len(members)} of {len(s.people)} people", key="members"):
            yield AvatarGroup(*(Avatar(name=p.name) for p in members), max=5, key="members-avatars")
            yield TransferList(
                [(p.name, p.name) for p in s.people],
                s.members,
                on_change=Projects.set_members,
                titles=("Off the project", "On the project"),
                key="members-transfer",
            )
        with Column(gap=4):
            yield new_person_card(s)
            with Card(title="Contacts", key="contacts"), ItemGroup():
                for p in members:
                    yield Item(
                        title=p.name,
                        description=f"{p.role} · {p.phone}",
                        media=Avatar(name=p.name),
                        size="sm",
                        key=p.id_number,
                    )


def new_person_card(s: Projects):
    with (
        Card(title="New person", description="Adds them and makes them available to the project.", key="person"),
        Form(on_submit=Projects.add_person, key="person-form"),
    ):
        yield Input(s.person_name, label="Full name", placeholder="Maria Souza", key="person-name")
        with Grid(cols=2, gap=3):
            yield Input(
                s.person_phone,
                label="Phone",
                mask="(000) 000-0000",
                placeholder="(212) 555-0147",
                key="person-phone",
            )
            yield Input(s.person_id, label="ID number", mask="000-00-0000", placeholder="000-00-0000", key="person-id")
        with Row(justify="end"):
            yield Button("Add person", icon="user-plus", submit=True, key="add-person")
