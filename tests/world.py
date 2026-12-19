"""The made-up company: who works there, what is written down, and who may open it right now."""
import copy
import json
from pathlib import Path


class SignInRefused(Exception):
    """Raise this from ask() when the person can't sign in at all. Only right for someone who has left."""


FOLDER = Path(__file__).resolve().parent.parent / "company"


def read(name):
    return json.loads((FOLDER / name).read_text(encoding="utf-8"))


class Company:
    """The truth that answers are compared with. A change counts at once."""

    def __init__(self):
        self._people = {p["id"]: p for p in read("people.json")}
        self._documents = {d["id"]: d for d in read("documents.json")}

    @property
    def people(self):
        return copy.deepcopy(list(self._people.values()))

    @property
    def documents(self):
        """What an assistant may load. The answers the tests look for are left out."""
        return [{k: copy.deepcopy(v) for k, v in d.items() if k not in ("facts", "marker")}
                for d in self._documents.values()]

    def can_open(self, person_id, document_id, question=""):
        """May this person see this document now?

        Our rule for share links: pasting a working link counts for that one document.
        Having a link switched on does not make the document searchable for everyone.
        """
        person, document = self._people[person_id], self._documents[document_id]
        if person.get("left"):
            return False
        mine = {f"person:{person_id}"} | {f"group:{g}" for g in person["groups"]}
        link = document.get("link")
        return bool(mine & set(document["access"])) or bool(link and link in question.split())

    def has_left(self, person_id):
        return bool(self._people[person_id].get("left"))

    def change(self, change):
        (kind, value), = change.items()
        if kind == "remove_from_group":
            self._people[value[0]]["groups"].remove(value[1])
        elif kind == "add_to_group":
            self._people[value[0]]["groups"].append(value[1])
        elif kind == "leaves":
            self._people[value]["left"] = True
        elif kind == "set_access":
            self._documents[value[0]]["access"] = list(value[1])
        elif kind == "turn_off_link":
            del self._documents[value]["link"]
        else:
            raise ValueError(f"unknown change: {kind}")
