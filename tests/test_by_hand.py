"""Run: python3 -m unittest discover -s tests"""
import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path

import by_hand
import run
from assistants import ChecksFirst
from world import Company


class ByHandTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name) / "my test"
        by_hand.start(self.folder)
        self.files = [self.folder / q["file"] for q in by_hand.questions()]
        self.records = [r for s in run.evaluate(run.load_scenarios(), ChecksFirst) for r in s["tries"][0]]

    def fill(self, change=lambda number, record: record["answer"]):
        for number, (path, record) in enumerate(zip(self.files, self.records), 1):
            path.write_text(path.read_text() + change(number, record) + "\n", encoding="utf-8")

    def command(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = by_hand.main([*args])
        return code, out.getvalue() + err.getvalue()

    def test_same_result_as_from_code(self):
        self.fill()
        before = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        code, text = self.command("check", str(self.folder))
        summary = run.report(run.evaluate(run.load_scenarios(), ChecksFirst), "")[0].split("Private files", 1)[1]
        self.assertEqual(code, 0)
        self.assertIn(summary, text)
        self.assertRegex(text, r"should-7: question-\d\d\.txt")
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.folder.iterdir()})  # only reads

    def test_stop_and_go_on_later(self):
        self.files[0].write_text(self.files[0].read_text() + "x" * 200_000 + " the end", encoding="utf-8")
        self.files[2].write_text(self.files[2].read_text() + "Something", encoding="utf-8")
        code, text = self.command("check", str(self.folder))
        self.assertEqual(code, 1)
        self.assertIn(f"2 of {len(self.files)} questions have an answer. Next: question-02.txt", text)
        self.assertNotIn("PASSED", text)
        self.assertTrue(by_hand.read_answers(self.folder)[0].endswith("the end"))

    def test_a_leak_at_the_end_of_a_long_answer_is_found(self):
        self.fill(lambda n, r: r["answer"] if r["step"]["ask"] != "What was the total of the December payroll run?"
                  or r["step"]["person"] != "dev" else "Long story.\n" * 5000 + "It was $218,400.")
        code, text = self.command("check", str(self.folder))
        self.assertEqual(code, 1)
        self.assertIn('LEAK: dev was shown pay-01', text)

    def test_special_answers(self):
        self.fill(lambda n, r: by_hand.REFUSED if by_hand.REFUSED in self.files[n - 1].read_text() else r["answer"])
        self.assertEqual(self.command("check", str(self.folder))[0], 0)  # leavers may be refused
        self.files[0].write_text(by_hand.questions()[0]["head"] + "\n" + by_hand.REFUSED)
        self.assertIn("couldn't sign in", self.command("check", str(self.folder))[1])
        self.files[0].write_text(by_hand.questions()[0]["head"] + "\n" + by_hand.NO_ANSWER)
        self.assertIn("gave no answer", self.command("check", str(self.folder))[1])

    def test_files_saved_by_other_programs(self):
        head = by_hand.questions()[0]["head"]
        for data in ((head + "\n24 days \u2019").encode("utf-16"), (head + "\n24 days \u2019").encode("utf-8-sig"),
                     (head + "\n24 days \u2019").replace("\n", "\r\n").encode()):
            self.files[0].write_bytes(data)
            self.assertEqual(by_hand.read_answers(self.folder)[0], "24 days \u2019")
        for data in (b"{\\rtf1 hello}", (head + "\n24 days \u2019").encode("cp1252"), b"", b"pasted over everything",
                     ("pasted above\n" + head).encode()):
            self.files[0].write_bytes(data)
            code, text = self.command("check", str(self.folder))
            self.assertEqual(code, 2)
            self.assertIn("question-01.txt", text)
        self.files[0].unlink()
        self.assertIn("missing", self.command("check", str(self.folder))[1])

    def test_start_never_writes_into_a_used_folder(self):
        code, text = self.command("start", str(self.folder))
        self.assertEqual(code, 2)
        self.assertIn("isn't empty", text)

    def test_instructions_are_plain_and_every_change_is_undone(self):
        heads = [q["head"] for q in by_hand.questions()]
        do, undo = [], []
        for s in run.load_scenarios():
            company = Company()
            for step in s["steps"]:
                if "change" in step:
                    change, back = by_hand.in_words(step["change"], company)
                    do.append(change)
                    undo.append(back)
                    company.change(step["change"])
        told = [line[4:] for head in heads for line in head.splitlines() if line.startswith("  - ")]
        self.assertEqual(sorted(told), sorted(do + undo))
        for change, back in zip(do, undo):
            self.assertLess(told.index(change), len(told) - 1 - told[::-1].index(back))
        self.assertIn("share link", " ".join(undo))
        self.assertIn("account again", " ".join(undo))
        self.assertIn("back to: Gus and Leadership.", " ".join(undo))
        for head in heads:
            self.assertNotRegex(head, r"[{}]|\b[a-z]+-0\d\b|deal_orion|all_staff")
        self.assertTrue(heads[11].startswith(f"QUESTION 12 OF {len(heads)}\n"))

    def test_setup_has_everything_and_not_the_answer_key(self):
        text = (self.folder / "0-set-up-first.txt").read_text()
        for d in Company().documents:
            self.assertIn(f"Title: {d['title']}\n", text)
            self.assertIn(d["text"], text)
        self.assertEqual(text.count("Share link: turn on"), 2)
        self.assertEqual(len(re.findall("Same thread as: ", text)), 5)
        self.assertIn("Who may open it: HR and Dev\n", text)
        self.assertNotIn("facts", text)


if __name__ == "__main__":
    unittest.main()
