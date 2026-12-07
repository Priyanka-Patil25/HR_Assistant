"""Step 4: find the best section for a question, using BM25 (written by hand, no libraries).

BM25 in one paragraph: give every section a score for the question. For each word of the question that the section
contains, add points. A word earns MORE points when it is rare in the handbook ("allowance" is rarer than "leave") and
when it shows up more often in this section, but the gain flattens out, and long sections are slightly penalised.
The section with the most points is the best match.

Try it:  python -m assistant.search "how many casual leaves do I get"
"""
from __future__ import annotations

import math
import re
import sys
from collections import Counter

from .chunker import Chunk, parse

# Words that carry no meaning for a search. Be careful: do NOT put words here that can be the point of a question.
STOPWORDS = set("""a an the is are am was were be been do does did i my me we our you your it its of in on at to for from with
by and or what whats how many much can could should would will may get gets got there any about which who when where why
please tell take give held after must each every long often quota company handbook employee employees staff if this that than then also have has had""".split())

# Different words, same meaning: question word -> words the handbook uses.
SYNONYMS = {
    # work from home / leave / leaving
    "wfh": "work home", "remote": "work home", "remotely": "work home", "vacation": "leave",
    "resign": "notice", "resignation": "notice", "quit": "notice", "fired": "notice", "abroad": "outside india",
    # money
    "paid": "pay", "pay": "paid salary", "wage": "salary pay", "wages": "salary pay",
    "reimbursement": "paid claim", "reimburse": "paid claim", "reimbursed": "paid claim", "receive": "paid get",
    # things
    "mobile": "mobile phone", "cell": "mobile phone", "phone": "mobile phone", "computer": "laptop",
    "medical": "sick health", "ill": "sick", "illness": "sick", "insured": "insurance", "training": "learning",
    # family and life events
    "baby": "maternity paternity", "wedding": "marriage", "married": "marriage", "death": "bereavement",
    "died": "bereavement", "dies": "bereavement", "father": "parents parent", "mother": "parents parent",
    "dad": "parents parent", "mom": "parents parent", "husband": "spouse", "wife": "spouse",
    "son": "children child", "daughter": "children child", "kid": "child children", "kids": "children child",
    # other wording
    "forgot": "forget", "freelance": "freelancing",
    "unpaid": "without pay lwp",
    "lwp": "leave without pay unpaid", "freelancing": "freelance", "notice": "advance before",
    # internal job moves
    "transfer": "move role internal",
    "transferred": "move role internal",
    "eligibility": "eligible qualify",
    "eligible": "eligibility qualify",
    "apply": "application",
    "longest": "maximum max limit",
}

# Whole phrases rewritten before searching.
PHRASES = [
    (r"\b(pass(?:es|ed|ing)? away|passed on)\b", "dies"),
    # "What was the OLD policy?": drop 'old/previous...' so we find the CURRENT rule, never Appendix A
    (r"\b(old|previous|earlier|former|past)\b(?=[^.?]*\b(policy|policies|rule|rules|allowance|limit)\b)", " "),
    (r"\b(20[12]\d)\b(?=[^.?]*\b(policy|policies|rule|rules)\b)", " "),
]


def stem(word: str) -> str:
    """A tiny stemmer, so 'leaves', 'leave' and 'leaving' meet: policies -> policy, reviewed -> review, claiming -> claim."""
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("ing") and len(word) > 6:
        word = word[:-3]
    elif word.endswith("ed") and len(word) > 5:
        word = word[:-2]
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        word = word[:-1]
    if word.endswith("e") and len(word) > 4:                  # share / shared / sharing all become 'shar'
        word = word[:-1]
    return word


def tokens(text: str, drop_stopwords: bool = True) -> list[str]:
    """'How many Casual Leaves?' -> ['casual', 'leave']"""
    words = re.findall(r"[a-z0-9&]+", text.lower().replace("₹", " "))
    return [stem(w) for w in words if not (drop_stopwords and w in STOPWORDS)]


def read_abbreviations(chunks: list[Chunk]) -> dict[str, str]:
    """Appendix B lists 'CL: casual leave (4.1).' -> {'cl': 'casual leave'}. Read from the handbook, not typed in."""
    found = {}
    for chunk in chunks:
        if chunk.sid == "B.1":
            for line in chunk.pieces:
                m = re.match(r"(\S+): (.+?)(?: \(.*\))?\.?$", line)
                if m:
                    found[m.group(1).lower()] = m.group(2)
    return found


UNKNOWN_WORD_WEIGHT = 8.0    # how much a word counts that the handbook never uses (about as rare as a word can be)


class Index:
    """Searches a list of chunks with BM25. Build it once, use it for every question."""

    TITLE_WEIGHT = 3          # a word in the section TITLE counts 3 times: "Earned leave" says what 4.2 is about

    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self.abbreviations = read_abbreviations(chunks)
        self.docs = [Counter(tokens(c.text) + tokens(c.title) * self.TITLE_WEIGHT) for c in chunks]
        self.n = len(chunks)
        self.avg_len = sum(sum(d.values()) for d in self.docs) / self.n
        self.doc_freq = Counter(word for d in self.docs for word in d)      # in how many sections does each word appear?
        self.vocabulary = set(self.doc_freq)

    def idf(self, word: str) -> float:
        """How rare a word is: high for 'allowance', low for 'leave'."""
        df = self.doc_freq[word]
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def query_words(self, question: str) -> list[str]:
        """The question as a list of search words, with abbreviations and synonyms added."""
        for pattern, replacement in PHRASES:
            question = re.sub(pattern, replacement, question, flags=re.I)
        words: list[str] = []
        for raw in re.findall(r"[a-z0-9&]+", question.lower()):
            if raw in STOPWORDS:
                continue
            words.append(stem(raw))
            words += tokens(self.abbreviations.get(raw, "")) + tokens(SYNONYMS.get(raw, ""))
        return words

    def query_groups(self, question: str) -> list[list[str]]:
        """Like query_words, but each question word keeps its alternatives together: [['training', 'learning'], ['hour']].

        A group is covered when ANY of its words is in the section. Synonyms therefore never make a question harder to
        cover; they only give it more ways to match.
        """
        for pattern, replacement in PHRASES:
            question = re.sub(pattern, replacement, question, flags=re.I)
        groups: list[list[str]] = []
        for raw in re.findall(r"[a-z0-9&]+", question.lower()):
            if raw in STOPWORDS:
                continue
            groups.append(list(dict.fromkeys([stem(raw)] + tokens(self.abbreviations.get(raw, "")) + tokens(SYNONYMS.get(raw, "")))))
        return groups

    def score(self, words: list[str], i: int, k1: float = 1.5, b: float = 0.75) -> float:
        """BM25 score of section number i for the question words."""
        doc, length = self.docs[i], sum(self.docs[i].values())
        total = 0.0
        for w in set(words):
            tf = doc[w]
            if tf:
                total += self.idf(w) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / self.avg_len))
        return total

    def coverage(self, groups: list[list[str]], chunk: Chunk) -> float:
        """How much of the question does this section really contain? 1.0 = everything, 0.0 = nothing.

        Each question word (with its synonyms) is one group. Rare words weigh more (idf). A word that appears NOWHERE
        in the handbook ("sabbatical", "gym") weighs a lot and can never be matched, so a question about something
        the handbook never mentions gets a low number.
        """
        present = set(tokens(chunk.text + " " + chunk.title + " " + chunk.chapter))
        total = found = 0.0
        for group in groups:
            known = [w for w in group if w in self.vocabulary]
            weight = max((self.idf(w) for w in known), default=UNKNOWN_WORD_WEIGHT)
            total += weight
            if any(w in present for w in group):
                found += weight
        return found / total if total else 0.0

    def search(self, question: str, top: int = 3) -> list[tuple[float, Chunk]]:
        """The best sections for a question, best first, as (score, chunk). Superseded sections are never returned."""
        words = self.query_words(question)
        scored = [(self.score(words, i), c) for i, c in enumerate(self.chunks) if not c.superseded]
        scored.sort(key=lambda pair: -pair[0])
        return [(s, c) for s, c in scored[:top] if s > 0]


if __name__ == "__main__":                                  # python -m assistant.search "your question"
    from .qa import load_handbook

    sys.stdout.reconfigure(encoding="utf-8")
    index = Index(parse(load_handbook()))
    question = " ".join(sys.argv[1:]) or "How many casual leaves do I get in a year?"
    print(f"question: {question}\nsearch words: {index.query_words(question)}\n")
    for score, chunk in index.search(question):
        print(f"  {score:6.2f}  {chunk.label}")
