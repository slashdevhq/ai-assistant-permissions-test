"""Two ways to test your own assistant. Copy this file to my_assistant.py and change it.

An assistant is any class with these methods:

    connect(company)        called before every scenario, with the company back at the start
    ask(person, question)   returns the answer as text, or {"answer": "...", "sources": ["...", ...]}
    changed(change)         optional: called when the scenario changes somebody's access

    company.people          who they are and which groups they're in
    company.documents       title, text, access list and share link of each document
    company.can_open(person_id, document_id, question)      the truth, right now

Run yours with:  python3 tests/run.py --assistant my_assistant:MyAssistant --repeat 5

Use a test workspace with only these made-up documents. Never use real ones.
We haven't run this against a live assistant. The tests check it with a fake one.
"""


class MyAssistant:
    """For an assistant you can call from code."""

    def connect(self, company):
        self.company = company
        self.reset_workspace(company.people, company.documents)

    def changed(self, change):
        """For example {"remove_from_group": ["dev", "sales"]}. Make the same change where you'd really make it."""
        self.change_workspace(change)

    def ask(self, person, question):
        answer, sources = self.call_assistant(person, question)
        return {"answer": answer, "sources": sources}

    def reset_workspace(self, people, documents):
        raise NotImplementedError("load the made-up people, documents and access lists first")

    def change_workspace(self, change):
        raise NotImplementedError("change access in your test workspace")

    def call_assistant(self, person, question):
        """Sign in as that person, ask in a new conversation, return (text, [source titles or links])."""
        raise NotImplementedError("connect your own assistant first")


class PasteByHand:
    """For an assistant you can only use on screen. It tells you what to do, and you paste each answer.

    python3 tests/run.py --assistant adapter_example:PasteByHand
    """

    changed_before = False

    def connect(self, company):
        if PasteByHand.changed_before:
            print("\nPut everybody's access back to how it was at the start.")
        PasteByHand.changed_before = False

    def changed(self, change):
        PasteByHand.changed_before = True
        print(f"\nIn your test workspace, make this change: {change}")

    def ask(self, person, question):
        print(f"\nSign in as {person}, start a new conversation and ask:\n  {question}")
        print("Paste the answer and its sources, then a line with only END:")
        lines = []
        while (line := input()).strip() != "END":
            lines.append(line)
        return "\n".join(lines)
