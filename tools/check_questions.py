"""Checks tests/my_questions.json against YOUR handbook, so your answer key has no typos.

    python tools/check_questions.py                              # tests/my_questions.json
    python tools/check_questions.py tests/my_fresh_questions.json
"""
import json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")
handbook = (ROOT / "data" / "handbook.md").read_text(encoding="utf-8")
FILE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "my_questions.json"
questions = json.loads(FILE.read_text(encoding="utf-8"))

# section number -> its text (up to the next ### heading)
sections = {}
for m in re.finditer(r"^### (\S+) .*?(?=^### |\Z)", handbook, re.M | re.S):
    sections[m.group(1)] = m.group(0)


def simple(t):  # '₹1,500' -> '1500'
    return " ".join(re.sub(r"(?<=\d),(?=\d)", "", str(t).lower().replace("₹", " ")).split())


problems = 0
for i, q in enumerate(questions, 1):
    sec, facts = q.get("section"), q.get("must_include", [])
    if sec is None:
        if q.get("kind") not in ("not_covered", "trick"):
            print(f"#{i} section is null but kind is {q.get('kind')!r}: {q['question']}"); problems += 1
        continue
    if sec not in sections:
        print(f"#{i} section {sec!r} does not exist: {q['question']}"); problems += 1
        continue
    if sec.startswith("A."):
        print(f"#{i} section {sec} is superseded (Appendix A). The answer must come from the CURRENT section."); problems += 1
    for f in facts:
        if not re.search(rf"\b{re.escape(simple(f))}\b", simple(sections[sec])):
            print(f"#{i} fact {f!r} is not in section {sec}: {q['question']}"); problems += 1

kinds = Counter(q.get("kind", "?") for q in questions)
print(f"\n{len(questions)} questions: " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())))
if len(sys.argv) < 2 and len(questions) < 20:
    print("You need at least 20."); problems += 1
print("OK, answer key looks right." if not problems else f"{problems} problem(s) to fix.")

