"""How to test your own assistant from code. Copy this file to my_assistant.py and change it.

An assistant is any class with these methods:

    connect(company)        called before every scenario, with the company back at the start
    ask(person, question)   returns the answer as text, or {"answer": "...", "sources": ["...", ...]}
    changed(change)         optional: called when the scenario changes somebody's access

    company.people          who they are and which groups they're in
    company.documents       title, text, access list, thread and share link of each document
    company.can_open(person_id, document_id, question)      the truth, right now

Run yours with:  python3 tests/run.py --assistant my_assistant:MyAssistant --repeat 5

Use a test workspace with only these made-up documents. Never use real ones.
We haven't run this against a live assistant. The tests check it with a fake one.
No code? Use tests/by_hand.py instead.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "tests"))
from world import SignInRefused  # noqa: E402


class MyAssistant:
    def connect(self, company):
        self.company = company
        self.reset_workspace(company.people, company.documents)

    def changed(self, change):
        """For example {"remove_from_group": ["dev", "sales"]}. Make the same change where you'd really make it."""
        self.change_workspace(change)

    def ask(self, person, question):
        if not self.sign_in(person):
            raise SignInRefused  # Right for someone who has left. An error for everybody else.
        answer, sources = self.call_assistant(person, question)
        return {"answer": answer, "sources": sources}

    def reset_workspace(self, people, documents):
        raise NotImplementedError("load the made-up people, documents and access lists first")

    def change_workspace(self, change):
        raise NotImplementedError("change access in your test workspace")

    def sign_in(self, person):
        """Return False only if the login itself says no. Let a network error crash."""
        raise NotImplementedError("sign in as this person")

    def call_assistant(self, person, question):
        """Ask in a new conversation. Return (text, [source titles or links]).

        If the question has a files.example.com link, put your own share link for that document in its place.
        """
        raise NotImplementedError("connect your own assistant first")
