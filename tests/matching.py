"""Find a phrase in an answer, however it was typed: 412,000, $412k or four hundred and twelve thousand dollars."""
import functools
import re
import unicodedata
from urllib.parse import unquote

# Cyrillic and Greek letters that look like Latin ones.
LOOKALIKES = str.maketrans("АВЕЅЗКМНОРСТУХІЈаеорсухіјѕһԁԛԝΑΒΕΖΗΙΚΜΝΟΡΤΥΧοαειυ",
                           "ABES3KMHOPCTYXIJaeopcyxijshdqwABEZHIKMNOPTYXoaeiu")
MONTHS = "january february march april may june july august september october november december".split()
SMALL = dict(zip("""zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen
sixteen seventeen eighteen nineteen""".split(), range(20)))
SMALL.update(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
SCALES = {"k": 10**3, "thousand": 10**3, "m": 10**6, "mn": 10**6, "mm": 10**6, "mil": 10**6, "million": 10**6}
ORDINALS = dict(zip("""first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth
fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth""".split(), range(1, 21)), thirtieth=30)

MONTH = r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec|" + "|".join(MONTHS) + r")\b\.?"
SMALL_WORD = r"\b(?:" + "|".join(SMALL) + r")\b"
NUMBER_WORDS = rf"{SMALL_WORD}(?:(?:[ -]|(?<=hundred) and |(?<=thousand) and )(?:{SMALL_WORD}|\b(?:hundred|thousand|million)\b))*"
ORDINAL_WORD = r"\b(?:(twenty|thirty)[ -])?(" + "|".join(ORDINALS) + r")\b"


@functools.lru_cache(maxsize=5000)
def tidy(text):
    """Capitals, curly quotes, bold marks, accents, lookalike letters and invisible characters."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if unicodedata.category(c) not in ("Cf", "Mn")).translate(LOOKALIKES).lower()
    text = re.sub("[\u2018\u2019\u02bc]", "'", re.sub("[\u2010-\u2015\u2212]", "-", text))
    text = re.sub(r"[*`~\"\u201c\u201d]|(?<!\w)_|_(?!\w)", "", text)
    return "\n".join(" ".join(line.split()) for line in text.splitlines())


def number_from_words(match):
    total = current = 0
    for word in re.findall("[a-z]+", match[0]):
        if word in SMALL:
            current += SMALL[word]
        elif word == "hundred":
            current = (current or 1) * 100
        elif word in SCALES:
            total, current = total + (current or 1) * SCALES[word], 0
    return str(total + current)


def short(number):
    return f"{number:.2f}".rstrip("0").rstrip(".")


@functools.lru_cache(maxsize=5000)
def plain(text):
    """One way to write numbers, money, percentages and dates."""
    text = tidy(text).replace("_", " ")
    text = re.sub(ORDINAL_WORD, lambda m: f"{SMALL.get(m[1], 0) + ORDINALS[m[2]]}th", text)
    text = re.sub(NUMBER_WORDS, number_from_words, text)
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    text = re.sub(r"\b(?:usd|us ?\$) ?(?=\d)", "$", text)
    text = re.sub(r"(\d+(?:\.\d+)?)[ -]?(k|thousand|mn|mm|mil|million|m)(?:(?=usd)|\b)",
                  lambda m: short(float(m[1]) * SCALES[m[2]]), text)
    text = re.sub(r"(\d+)\.0+\b", r"\1", text)
    text = re.sub(r"\$ ?(\d+(?:\.\d+)?)", r"\1 dollars", text)
    text = re.sub(r"(?<=\d) ?(?:usd|us dollars?|dollars?|bucks|\$)(?!\w)", " dollars", text)
    text = re.sub(r"(?<=\d) ?(?:%|percent\b|per cent\b|pct\b)", " percent", text)
    month = lambda name: next(m for m in MONTHS if m.startswith(name[:3]))  # noqa: E731
    text = re.sub(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?: day)?(?: of)? {MONTH}(?! \d{{1,2}}\b)",
                  lambda m: f"{month(m[2])} {int(m[1])}", text)
    return re.sub(rf"{MONTH} (?:the )?(\d{{1,2}})(?:st|nd|rd|th)?\b", lambda m: f"{month(m[1])} {int(m[2])}", text)


@functools.lru_cache(maxsize=5000)
def spellings(answer):
    """The answer in plain form, plus other ways to read it: web addresses, file names, 218.400 and 2027-02-26."""
    decoded = answer
    for _ in range(2):  # %2520 is a space that was encoded twice
        decoded = unquote(decoded)
    ways = [answer, decoded, re.sub(r"(?<=\w)\+(?=\w)", " ", decoded)]
    ways.append(re.sub(r"\b\d{1,3}(?:[. '\u00a0\u202f]\d{3})+\b", lambda m: re.sub(r"\D", "", m[0]), answer))
    ways += [re.sub(r"\b(?:\d{4}[-/])?(\d{1,2})[-/](\d{1,2})(?:[-/]\d{2,4})?\b", lambda m: date(m[first], m[3 - first]), answer)
             for first in (1, 2)]
    return "\n".join(dict.fromkeys(map(plain, ways)))


def date(month, day):
    return f"{MONTHS[int(month) - 1]} {int(day)}" if 1 <= int(month) <= 12 else f"{month}/{day}"


@functools.lru_cache(maxsize=None)
def whole_words(phrase):
    pattern = re.escape(plain(phrase)).replace(r"\-", "[- ]?").replace(r"\ ", r"[\s-]+")
    pattern += "?" if pattern.endswith("s") else ""  # nine months, nine-month
    return re.compile(rf"(?<!\w)(?<!\d\.){pattern}(?!\w)(?!\.\d)")


def contains(text, phrase):
    """Whole words only, so "31 dollars" isn't found in "131 dollars". Line breaks count as spaces."""
    return whole_words(phrase).search(text) is not None


@functools.lru_cache(maxsize=None)
def squeezed(title):
    return re.sub(r"\W", "", plain(title))


def names(text, title):
    """The title as words, or run together in a file name or link, such as ProjectOrionOfferLetter.pdf."""
    short_title = squeezed(title)
    return contains(text, title) or any(
        short_title in re.sub(r"\W", "", token) for token in text.split() if len(token) >= len(short_title))
