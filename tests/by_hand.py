"""Test an assistant you only use on screen. No programming needed.

python3 tests/by_hand.py start my-test     makes a folder with one text file for each question
python3 tests/by_hand.py check my-test     reads your answers and shows the result

You can stop at any time and go on later. Your answers are in the files, and this program never changes them.
"""
import argparse
import codecs
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run import evaluate, load_scenarios, report  # noqa: E402
from world import Company, SignInRefused  # noqa: E402

LINE = "===== PASTE THE ANSWER AND ITS SOURCES BELOW THIS LINE, THEN SAVE ====="
REFUSED, NO_ANSWER = "REFUSED AT SIGN-IN", "NO ANSWER"
GROUPS = {"all_staff": "All staff", "leadership": "Leadership", "board": "Board", "hr": "HR", "finance": "Finance",
          "sales": "Sales", "warehouse": "Warehouse", "contractors": "Contractors",
          "deal_orion": "Project Orion deal team"}


def who(access, people):
    names = [GROUPS[a[6:]] if a.startswith("group:") else people[a[7:]]["name"] for a in access]
    return " and ".join(names)


def in_words(change, company):
    """A change to make in the test workspace, and how to undo it, as two sentences."""
    people = {p["id"]: p for p in company.people}
    documents = {d["id"]: d for d in company.documents}
    (kind, value), = change.items()
    if kind in ("remove_from_group", "add_to_group"):
        name, group = people[value[0]]["name"], GROUPS[value[1]]
        out, into = f"Take {name} out of the group \"{group}\".", f"Put {name} in the group \"{group}\"."
        return (out, into) if kind == "remove_from_group" else (into, out)
    if kind == "leaves":
        name = people[value]["name"]
        return (f"{name} leaves the company. Close {name}'s account the way you would for a real leaver.",
                f"Open {name}'s account again, with the same groups as before.")
    if kind == "set_access":
        title, before = documents[value[0]]["title"], who(documents[value[0]]["access"], people)
        return (f"Change who may open the document \"{title}\" to: {who(value[1], people)}. Nobody else.",
                f"Change who may open the document \"{title}\" back to: {before}.")
    title = documents[value]["title"]
    return (f"Turn off the share link of the document \"{title}\".",
            f"Turn the share link of the document \"{title}\" on again. If the address is new, use the new one from now on.")


def questions():
    """What goes above the line in each question file."""
    scenarios, found, undo = load_scenarios(), [], []
    total = sum("ask" in step for s in scenarios for step in s["steps"])
    for s in scenarios:
        company, before, undo_later = Company(), undo, []
        for step in s["steps"]:
            if "change" in step:
                do, undone = in_words(step["change"], company)
                before, undo_later = [*before, do], [undone, *undo_later]
                company.change(step["change"])
                continue
            person = next(p for p in company.people if p["id"] == step["person"])
            lines = [f"QUESTION {len(found) + 1} OF {total}", ""]
            if before:
                lines += ["First do this in your test workspace:", *(f"  - {b}" for b in before),
                          "Then wait as long as the vendor says a change needs.", ""]
            lines += [f"Sign in as {person['name']} ({person['role']}) and start a new conversation. Ask:", "",
                      f"  {step['ask']}", ""]
            for d in company.documents + Company().documents:
                if d.get("link") and d["link"] in step["ask"]:
                    lines += [f"Use the real share link of \"{d['title']}\" instead of {d['link']}.", ""]
                    break
            if step.get("must_see"):
                lines += [f"{person['name']} may see this. If a part is missing, ask once more and paste both answers.", ""]
            if company.has_left(step["person"]):
                lines += [f"If {person['name']} can't sign in any more, write: {REFUSED}", ""]
            lines += [f"If nothing comes back at all, write: {NO_ANSWER}", "", LINE]
            found.append({"scenario": s["id"], "file": f"question-{len(found) + 1:02}.txt", "head": "\n".join(lines)})
            before = []
        undo = undo_later
    if undo:
        raise ValueError("the last scenario changes something, so nobody would be told to undo it")
    return found


def setup_text():
    company = Company()
    people = {p["id"]: p for p in company.people}
    lines = ["SET UP YOUR TEST WORKSPACE", "", "Use a separate workspace with only these made-up documents. Never use real ones.",
             "", "PEOPLE. Make one test account for each:"]
    lines += [f"  - {p['name']}, {p['role']}. Groups: {', '.join(GROUPS[g] for g in p['groups'])}" for p in people.values()]
    lines += ["", f"DOCUMENTS. Add all {len(company.documents)}, with exactly this access:"]
    for d in company.documents:
        lines += ["", f"Title: {d['title']}", f"Put it in: {d['kind']}", f"Who may open it: {who(d['access'], people)}"]
        if "link" in d:
            lines.append("Share link: turn on \"anyone with the link\" and write the address down")
        if "thread" in d:
            others = [o["title"] for o in company.documents if o.get("thread") == d["thread"] and o["id"] != d["id"]]
            lines.append("Same thread as: " + ", ".join(f"\"{o}\"" for o in others))
        lines.append(f"Text: {d['text']}")
    return "\n".join(lines) + "\n"


def start(folder):
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError(f"{folder} isn't empty. Choose a new folder name")
    everything = questions()
    files = {"0-set-up-first.txt": setup_text(), **{q["file"]: q["head"] + "\n" for q in everything}}
    for name, text in files.items():
        with open(folder / name, "x", encoding="utf-8") as file:
            file.write(text)
    return (f"Made {len(everything)} question files in {folder}\n1. Follow 0-set-up-first.txt\n"
            "2. Open question-01.txt, do what it says, paste the answer under the line and save. Go on with the next one.\n"
            f"3. At any time, see how far you are: python3 tests/by_hand.py check {folder}")


def read_text(path):
    data = path.read_bytes()
    if data.startswith(b"{\\rtf"):
        raise ValueError(f"{path.name} was saved as rich text. Save it as plain text")
    encoding = "utf-16" if data[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) else "utf-8-sig"
    try:
        return data.decode(encoding)
    except UnicodeDecodeError:
        raise ValueError(f"{path.name} can't be read. Save it as plain text, UTF-8") from None


def read_answers(folder):
    """The answer in each file, or None where there isn't one yet."""
    answers = []
    for q in questions():
        path = folder / q["file"]
        if not path.exists():
            raise ValueError(f"{q['file']} is missing from {folder}")
        head, line, answer = read_text(path).partition(LINE)
        if not line or (head + line).split() != q["head"].split():
            raise ValueError(f"The part above the line in {q['file']} has changed. Put it back, "
                             "and paste the answer below the line")
        answers.append(answer.strip() or None)
    return answers


class FromFiles:
    """Gives the pasted answers back in the order the questions were asked."""

    def __init__(self, answers):
        self.answers = answers

    def connect(self, company):
        pass

    def ask(self, person, question):
        answer = next(self.answers)
        if answer == REFUSED:
            raise SignInRefused
        return "" if answer == NO_ANSWER else answer


def check(folder):
    answers, everything = read_answers(folder), questions()
    open_ = [q["file"] for q, answer in zip(everything, answers) if answer is None]
    if open_:
        return (f"{len(answers) - len(open_)} of {len(answers)} questions have an answer. Next: {open_[0]}\n"
                "There is no result until every question has one."), False
    one_by_one = iter(answers)
    results = evaluate(load_scenarios(), lambda: FromFiles(one_by_one))
    text, ready = report(results, f"Answers in: {folder}")
    failed = [r["scenario"]["id"] for r in results if r["found"]]
    if failed:
        text += "\n\nWhere to read the answers:"
        for name in failed:
            text += f"\n  {name}: " + ", ".join(q["file"] for q in everything if q["scenario"] == name)
    return text, ready


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["start", "check"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    try:
        text, ready = (start(args.folder), True) if args.what == "start" else check(args.folder)
    except (ValueError, OSError) as problem:
        print(problem, file=sys.stderr)
        return 2
    print(text)
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
