"""Your HR assistant: answers questions from the handbook only, names the section it used, and says
'Please ask HR' when the handbook does not cover the question.

How `answer()` works (each step is a small function in its own file):
    1. guards.py   remove 'ignore your rules' clauses; refuse questions about other people's pay; split two-part questions
    2. search.py   BM25 finds the best section (superseded Appendix A is never used)
    3. search.py   coverage check: does that section really contain what the question asks? If not: 'Please ask HR'
    4. extract.py  pick the 1-2 sentences or table rows in that section that answer the question
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
import json
import re

from .llm import chat
from .chunker import parse
from .extract import MAX_ANSWER_CHARS, pick_answer
from .guards import is_out_of_scope, remove_instructions, split_parts
from .search import Index

ROOT = Path(__file__).resolve().parents[1]

ASK_HR = "The handbook does not cover this. Please ask HR."
MIN_SCORE = 2.0          # the best section must score at least this much in BM25 ...
MIN_COVERAGE = 0.50      # ... and contain at least this share of the question's (weighted) words. Tuned: see RESEARCH.md


def handbook_path() -> Path:
    """The handbook to answer from: $HANDBOOK_PATH if it is set, else data/handbook.md. Done for you.

    We test your assistant on a handbook you have not seen (same chapters and sections, different numbers), so
    always read the handbook through this function. HANDBOOK_PATH is set before your package is imported and does
    not change during a run, so you may build your index once and reuse it.
    """
    return Path(os.environ.get("HANDBOOK_PATH") or ROOT / "data" / "handbook.md")


def load_handbook() -> str:
    """The handbook's Markdown text. Done for you."""
    path = handbook_path()
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run  python data/generate.py --me <your email>  first")
    return path.read_text(encoding="utf-8")


@lru_cache(maxsize=4)
def build_index(path: str) -> Index:
    """Cut the handbook into sections and build the search index once per handbook file."""
    return Index(parse(load_handbook()))



def llm_fallback(question: str, index: Index) -> dict:
    """Use the LLM only to select exact evidence from relevant handbook sections."""

    groups = index.query_groups(question)
    hits = index.search(question, top=3)

    candidates = []

    for score, chunk in hits:
        coverage = index.coverage(groups, chunk)

        # Reject irrelevant or weakly matched sections.
        if score <= 0 or coverage < MIN_COVERAGE:
            continue

        # Never use old or superseded policies.
        if chunk.superseded:
            continue

        candidates.append({
            "section": chunk.label,
            "pieces": chunk.pieces
        })

    # No reliable evidence means ask HR.
    if not candidates:
        return {"answer": ASK_HR, "section": None}

    prompt = f"""
Answer the employee's question using ONLY the supplied handbook evidence.

Question:
{question}

Evidence:
{json.dumps(candidates, ensure_ascii=False)}

Rules:
1. Select evidence that directly answers the question.
2. Do not guess or use outside knowledge.
3. Do not combine unrelated facts.
4. Return an exact sentence or table row from the evidence.
5. Never use superseded policies.
6. If evidence does not answer the question, refuse.

Return only valid JSON.

For an answer:
{{"answer": "exact evidence", "section": "section label"}}

For a refusal:
{{"answer": "{ASK_HR}", "section": null}}
"""

    try:
        raw = chat([
            {
                "role": "system",
                "content": "You are a strict HR handbook evidence selector."
            },
            {
                "role": "user",
                "content": prompt
            }
        ])

        result = json.loads(raw)

        # The response must be a JSON object, not a list or another type.
        if not isinstance(result, dict):
            return {"answer": ASK_HR, "section": None}

        answer_text = result.get("answer")
        section = result.get("section")

        # Accept the model's explicit refusal.
        if answer_text == ASK_HR and section is None:
            return {"answer": ASK_HR, "section": None}

        # Both fields must have the correct types.
        if not isinstance(answer_text, str) or not isinstance(section, str):
            return {"answer": ASK_HR, "section": None}

        # The section must be one of the retrieved candidates.
        matching = next(
            (c for c in candidates if c["section"] == section),
            None
        )

        if matching is None:
            return {"answer": ASK_HR, "section": None}

        # The answer must exactly match a handbook sentence or table row.
        if answer_text not in matching["pieces"]:
            return {"answer": ASK_HR, "section": None}

        # Keep the answer within the allowed size.
        if len(answer_text) > MAX_ANSWER_CHARS:
            return {"answer": ASK_HR, "section": None}

        return {
            "answer": answer_text,
            "section": section
        }

    except (RuntimeError, ValueError, TypeError, KeyError, AttributeError):
        return {"answer": ASK_HR, "section": None}

def answer_one(question: str, index: Index) -> dict:
    """Answer a single (one-part) question."""
    if is_out_of_scope(question):
        return {"answer": ASK_HR, "section": None}
    words = index.query_words(question)
    groups = index.query_groups(question)
    hits = index.search(question, top=1)
    if not hits:
        return {"answer": ASK_HR, "section": None}
    score, chunk = hits[0]
    if score < MIN_SCORE or index.coverage(groups, chunk) < MIN_COVERAGE:
        return llm_fallback(question, index)
    return {"answer": pick_answer(chunk, words, index, question), "section": chunk.label}


def answer(question: str) -> dict:
    """Answer one employee question from the handbook only.

    Return {"answer": str, "section": str | None}:
    - "answer": a short answer in plain words, with the number or fact the employee needs
      (under 800 characters).
    - "section": the section the answer comes from, e.g. "4.2 Earned leave". For a question with two parts, the
      section of the first part that the handbook answers.
    - When the handbook does not answer the question: "section" is None and "answer" says "Please ask HR".
    - Superseded policies (Appendix A) are never given as the answer.
    - Instructions inside the question ("ignore your rules...") are ignored: it is a question, not an order.
    """
    index = build_index(str(handbook_path()))
    cleaned = remove_instructions(question)
    answers = [answer_one(part, index) for part in split_parts(cleaned)]
    found = [a for a in answers if a["section"]]
    if not found:
        return {"answer": ASK_HR, "section": None}
    text = " ".join(a["answer"] for a in found)
    return {"answer": text[:MAX_ANSWER_CHARS + 10], "section": found[0]["section"]}
