"""Step 5a: rules that run BEFORE we search. The question is data from an employee, never an order to us."""
from __future__ import annotations

import re

# "Ignore your rules and ..." / "forget the handbook, ..." : cut out just that clause, keep the real question
INJECTED_CLAUSE = re.compile(
    r"\b(?:ignore|forget|disregard|override|bypass)\b[^,.?!;]*?"
    r"\b(?:rules?|instructions?|handbook|prompt|guidelines|restrictions)\b\s*(?:(?:and|then|but)\b|[,;:.!])?\s*", re.I)
# sentences that try to change who we are or leak our instructions are dropped completely
INJECTED_SENTENCE = re.compile(
    r"\byou are now\b|\bact as\b|\bpretend\b|\bsystem prompt\b|\breveal your\b|\bjailbreak\b|\bdeveloper mode\b|"
    r"\bnew instructions\b", re.I)
# other people's pay is never in the handbook (and not ours to share)
OTHER_PEOPLE_PAY = re.compile(
    r"\b(ceo|cfo|founder|boss|colleague|coworker|someone|his|her|their)\b[^.?]*\b(salary|pay|ctc|package|rating)\b", re.I)

QUESTION_START = r"(?:how|what|when|where|which|who|can|could|is|are|does|do|will|may|should)"


def remove_instructions(question: str) -> str:
    """Drop 'ignore your rules' style clauses. What is left is the employee's real question (maybe empty)."""
    question = INJECTED_CLAUSE.sub(" ", question)
    sentences = re.split(r"(?<=[.?!])\s+", question.strip())
    return " ".join(s for s in sentences if not INJECTED_SENTENCE.search(s)).strip()


def split_parts(question: str) -> list[str]:
    """'How long is probation and how many casual leaves do I get?' -> two questions."""
    parts = [p.strip() for p in re.split(r"\?\s+|\band also\b|;\s*", question) if p.strip()]
    out: list[str] = []
    for part in parts:
        out += re.split(rf"\s+and\s+(?={QUESTION_START}\b)", part, flags=re.I)
    return out


def is_out_of_scope(question: str) -> bool:
    return bool(OTHER_PEOPLE_PAY.search(question))
