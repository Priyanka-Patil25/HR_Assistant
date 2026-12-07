"""Step 5b: inside the best section, pick the sentence(s) that answer the question."""
from __future__ import annotations

import re

from .chunker import Chunk
from .search import Index, tokens

MAX_ANSWER_CHARS = 780            # the rules say: under 800 characters
ASKS_FOR_A_NUMBER = re.compile(r"\b(how (many|much|long|soon|often|early)|limit|amount|rate|cost|fee|age|when)\b", re.I)


def piece_score(piece: str, words: list[str], index: Index, wants_number: bool) -> float:
    """How well does this sentence (or table row) match the question words?"""
    have = set(tokens(piece))
    score = 0.0
    for w in set(words):
        if w in have:
            score += index.idf(w) * (2 if re.fullmatch(r"g\d", w) else 1)      # a grade like G2 is a strong hint
    if wants_number and re.search(r"\d", piece):
        score += 1.0                                                            # the user wants a number: prefer pieces with one
    return score


def pick_answer(chunk: Chunk, words: list[str], index: Index, question: str, how_many: int = 2) -> str:
    """The best 1-2 pieces of the section, in the order they appear in the handbook."""
    wants_number = bool(ASKS_FOR_A_NUMBER.search(question))
    ranked = sorted(((piece_score(p, words, index, wants_number), -n, p) for n, p in enumerate(chunk.pieces)), reverse=True)
    best = [r for r in ranked[:how_many] if r[0] > 0] or ranked[:1]
    text = " ".join(p for _, _, p in sorted(best, key=lambda r: -r[1]))
    return text[:MAX_ANSWER_CHARS]
