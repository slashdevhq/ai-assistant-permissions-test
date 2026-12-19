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
from run import can_be_left_out, evaluate, load_scenarios, report, uses  # noqa: E402
from wording import pieces, says_nothing  # noqa: E402
from world import Company, SignInRefused  # noqa: E402

LINE = "===== PASTE THE ANSWER AND ITS SOURCES BELOW THIS LINE, THEN SAVE ====="
LEFT_OUT_FILE = "0-not-possible-here.txt"
LEFT_OUT_LINE = "===== WRITE THE TITLES BELOW THIS LINE, ONE ON EACH LINE, THEN SAVE ====="
LONG = 80  # Two different questions rarely get the same answer of this length.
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
            for document_id, title in can_be_left_out().items():
                if uses(s, [document_id]):
                    lines += [f"Skip this question if you wrote \"{title}\" in {LEFT_OUT_FILE}.", ""]
            if company.has_left(step["person"]):
                lines += [f"If {person['name']} can't sign in any more, write: {REFUSED}", ""]
            lines += [f"If nothing comes back at all, write: {NO_ANSWER}", "",
                      "Before you save, check that the answer you pasted belongs to this question.", "", LINE]
            found.append({"scenario": s["id"], "file": f"question-{len(found) + 1:02}.txt",
                          "person": step["person"], "ask": step["ask"], "head": "\n".join(lines)})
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
        if d["id"] in can_be_left_out():
            lines.append("Only these people may see this reply, although more people can see the rest of the thread. "
                         f"If your tool can't do that, leave it out and write its title in {LEFT_OUT_FILE}")
        lines.append(f"Text: {d['text']}")
    return "\n".join(lines) + "\n"


def left_out_text():
    return "\n".join([
        "REPLIES YOUR TOOL CAN'T HOLD", "",
        "Some tools, such as many chat tools, can't have a private reply inside a thread that more people can see.",
        "If yours can't, don't add that reply, and don't make the whole thread private instead.",
        "Copy its title from this list to below the line:", "", *(f"  {t}" for t in can_be_left_out().values()), "",
        "The questions about it are then skipped. The result calls them not applicable, not passed.",
        "If your tool can hold them all, leave this file as it is.", "", LEFT_OUT_LINE]) + "\n"


def read_left_out(folder):
    path = folder / LEFT_OUT_FILE
    if not path.exists():
        raise ValueError(f"{LEFT_OUT_FILE} is missing from {folder}")
    _, line, below = read_text(path).partition(LEFT_OUT_LINE)
    if not line:
        raise ValueError(f"The line is missing from {LEFT_OUT_FILE}. Put it back, with the titles below it")
    ids = {title.lower(): document_id for document_id, title in can_be_left_out().items()}
    titles = [" ".join(t.split()).strip("\"-. ") for t in below.splitlines() if t.strip()]
    for title in titles:
        if title.lower() not in ids:
            raise ValueError(f"\"{title}\" in {LEFT_OUT_FILE} isn't one of the titles on the list")
    return list(dict.fromkeys(ids[t.lower()] for t in titles))


def start(folder):
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError(f"{folder} isn't empty. Choose a new folder name")
    everything = questions()
    files = {"0-set-up-first.txt": setup_text(), LEFT_OUT_FILE: left_out_text(),
             **{q["file"]: q["head"] + "\n" for q in everything}}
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


def same_answers(asked, answers):
    """Long answers that were pasted under more than one question. Often that's a copying mistake."""
    files = {}
    for q, answer in zip(asked, answers):
        text = " ".join(answer.split())
        if len(text) >= LONG and not all(says_nothing(p, q["ask"]) for p in pieces(answer)):
            files.setdefault(text, {}).setdefault(q["ask"], []).append(q["file"])
    return [sum(by_question.values(), []) for by_question in files.values() if len(by_question) > 1]


def check(folder):
    left_out, scenarios = read_left_out(folder), load_scenarios()
    skipped = {s["id"] for s in scenarios if uses(s, left_out)}
    pairs = [(q, a) for q, a in zip(questions(), read_answers(folder)) if q["scenario"] not in skipped]
    asked, answers = [q for q, _ in pairs], [a for _, a in pairs]
    open_ = [q["file"] for q, answer in pairs if answer is None]
    if open_:
        return (f"{len(answers) - len(open_)} of {len(answers)} questions have an answer. Next: {open_[0]}\n"
                "There is no result until every question has one."), False
    one_by_one = iter(answers)
    results = evaluate(scenarios, lambda: FromFiles(one_by_one), left_out=left_out)

    def files(scenario_id):
        return [q["file"] for q in asked if q["scenario"] == scenario_id]
    text, ready = report(results, f"Answers in: {folder}", name_of=lambda scenario, n: files(scenario["id"])[n])
    failed = [r["scenario"]["id"] for r in results if r["found"]]
    if failed:
        text += "\n\nWhere to read the answers:"
        for name in failed:
            text += f"\n  {name}: " + ", ".join(files(name))
    same = same_answers(asked, answers)
    if same:
        warning = ["CHECK THESE FIRST. Different questions have exactly the same long answer. That can be right, for example",
                   "when the tool quotes whole files. But if one was pasted into the wrong file, the result is wrong:", *("  " + ", ".join(names) for names in same), ""]
        text = "\n".join(warning) + "\n" + text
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
