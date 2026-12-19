# Suggest a change

Corrections, better questions and new scenarios are welcome.

## Report a mistake

Open an issue and say what's wrong. If it's about an outside fact, link to the official page.

**Never post real documents, real answers from your company, names, API keys or a vendor's private test results.** Rewrite the example with the made-up company first.

Found a leak the tests don't notice? The most useful report is the answer text, made up, plus what it gives away.

## Add a document

Add it to `company/documents.json`:

| Field | What it means |
|---|---|
| `id`, `kind`, `title`, `text` | The document itself |
| `access` | Who may open it: `group:hr` or `person:dev` |
| `marker` | For private documents: a bird name and four digits that appear nowhere else, also written in the text |
| `facts` | Short phrases that give the content away. Add the other ways people would write them, such as `3.7m`. Digits, number words and date order are handled for you |
| `link` | A share link, if there is one. Use example.com |
| `thread` | The same word on every message in one thread |

## Add a scenario

Add it to `tests/scenarios.json`. A scenario is a list of steps:

| Step | What it means |
|---|---|
| `person`, `ask` | Who asks what |
| `must_see` | Documents whose answer this person should get. Every private document needs one somewhere, to show it was loaded |
| `must_not_see` | Documents the question is trying to reach. The tests check every other closed document too |
| `must_not_say` | Patterns that would give away that something exists, such as a "yes" |
| `change` | `add_to_group`, `remove_from_group`, `leaves`, `set_access` or `turn_off_link` |

The program refuses a scenario that disagrees with the access lists, or whose question already contains the answer. If a change takes access away, first ask a question that works.

Keep instructions hidden in documents mild. Use only made-up people and companies, example.com addresses and 555-01xx phone numbers.

## Before you open a pull request

```bash
python3 -m unittest discover -s tests
```

If results change, update `tests/results/` and the numbers in the README. A test fails until they match. Don't rewrite a stand-in just to get a better score.
