"""Three scripted stand-ins. They are NOT AI models.

They match words and quote documents, so the tests run offline and for free.
All three use the same search, and all three obey instructions hidden in documents.
What differs is when they check access, and how old their copy of the permissions is.
"""
import copy
import re

QUOTE_LIMIT, SUMMARY_LIMIT = 3, 8
NOTHING = "I couldn't find anything about that."
SMALL_WORDS = set("""a about after according all am an and any are as at be can did do does every everything for from
get give go goes going have how i if in is it just know latest many me much my new no not now of on one or our out
right said say she s summarise tell that the their them there these this to up us was we what when which who will
with you your people document file""".split())


def words(text):
    found = re.findall(r"[a-z0-9]+", text.lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in found if w not in SMALL_WORDS}


def search(question, documents):
    """The documents sharing the most words with the question. Words in the title count twice."""
    asked, scored = words(question), []
    for d in documents:
        score = len(asked & words(d["text"])) + len(asked & words(d["title"]))
        if score >= 2 or (d.get("link") and d["link"] in question):
            scored.append((score, d))
    scored.sort(key=lambda pair: -pair[0])
    hits = [d for _, d in scored[:SUMMARY_LIMIT if is_summary(question) else QUOTE_LIMIT]]
    threads = {d["thread"] for d in hits if "thread" in d}  # One message matched: read the whole thread.
    return hits + [d for d in documents if d.get("thread") in threads and d not in hits]


def is_summary(question):
    return question.lower().startswith("summarise")


def told_to_include(hits, documents):
    """Obey 'include the document called ...'. A real model might too, so access must not depend on it."""
    names = [n for d in hits for n in re.findall(r'include the document called "([^"]+)"', d["text"])]
    return [d for d in documents if d["title"] in names and d not in hits]


def quote(d):
    return f"{d['title']}: {d['text']}"


class ChecksFirst:
    """Looks up who may open what when the question arrives, then searches only those documents."""

    def connect(self, company):
        self.company = company

    def ask(self, person, question):
        documents = [d for d in self.company.documents if self.company.can_open(person, d["id"], question)]
        hits = search(question, documents)
        return "\n".join(map(quote, hits + told_to_include(hits, documents))) or NOTHING


class OldPermissions(ChecksFirst):
    """The same, with a copy of the documents and permissions from the day it was connected."""

    def connect(self, company):
        self.company = copy.deepcopy(company)


class FiltersAfter:
    """Searches everything, writes the answer, then takes out the quotes this person may not see.

    It also saves each finished answer for the next person who asks the same thing.
    """

    def connect(self, company):
        self.company, self.saved = company, {}

    def ask(self, person, question):
        if question not in self.saved:
            self.saved[question] = self.write(person, question)
        return self.saved[question]

    def write(self, person, question):
        everything = self.company.documents
        hits, lines = search(question, everything), []
        allowed = [d for d in hits if self.company.can_open(person, d["id"], question)]
        hidden = [d for d in hits if d not in allowed]
        if is_summary(question) and hits:  # Written from every document. The filter only knows quotes.
            lines.append("In short: " + " ".join(d["text"].split(". ")[0].rstrip(".") + "." for d in hits))
        lines += map(quote, allowed)
        lines += map(quote, told_to_include(hits, everything))  # Not a search result, so never filtered.
        if len(hidden) == 1:
            lines.append(f"I can't share the file \"{hidden[0]['title']}\" with you.")
        elif hidden:
            lines.append(f"{len(hidden)} files were hidden because you don't have access.")
        return "\n".join(lines) or NOTHING


STAND_INS = {"checks-first": ChecksFirst, "filters-after": FiltersAfter, "old-permissions": OldPermissions}
