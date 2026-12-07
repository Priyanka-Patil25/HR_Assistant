"""Step 5c: measure the whole assistant. These numbers go into RESEARCH.md, table 4.

    python tools/evaluate.py                       # your tests/my_questions.json on YOUR handbook
    python tools/evaluate.py --handbooks 30        # the questions of tools/make_questions.py on 30 different handbooks
    python tools/evaluate.py --file tests/my_fresh_questions.json   # any questions file, on YOUR handbook
    python tools/evaluate.py --grid                # try other MIN_SCORE / MIN_COVERAGE values (how I tuned them)
"""
from __future__ import annotations

import argparse, importlib.util, json, os, re, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")


def load(folder, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def simple(text):                                   # '₹1,500' -> '1500'
    return " ".join(re.sub(r"(?<=\d),(?=\d)", "", str(text).lower().replace("₹", " ")).split())


def grade(qa, item):
    """-> (right section?, right fact?, said ask HR?). `item` has question, section, must_include."""
    got = qa.answer(item["question"])
    asked_hr = got["section"] is None and "ask hr" in simple(got["answer"])
    number = re.search(r"\b([A-Z]\.\d+|\d+\.\d+)\b", str(got["section"] or ""))
    right_section = bool(number and number.group(1) == item["section"])
    right_fact = right_section and all(re.search(rf"\b{re.escape(simple(f))}\b", simple(got["answer"])) for f in item["must_include"])
    return right_section, right_fact, asked_hr, got


def run(items_per_handbook, show):
    import assistant.qa as qa
    t = dict(n=0, covered=0, sec=0, fact=0, unc=0, refused=0, wrong_hr=0)
    wrong = {}
    for handbook_path, items in items_per_handbook:
        os.environ["HANDBOOK_PATH"] = str(handbook_path); qa.build_index.cache_clear()
        for item in items:
            sec_ok, fact_ok, asked_hr, got = grade(qa, item); t["n"] += 1
            if item["section"] is None:
                t["unc"] += 1; t["refused"] += asked_hr
                if not asked_hr: wrong.setdefault(item["question"], f"made up an answer from {got['section']}: {got['answer'][:70]}")
            else:
                t["covered"] += 1; t["sec"] += sec_ok; t["fact"] += fact_ok; t["wrong_hr"] += asked_hr
                if not (sec_ok and fact_ok):
                    wrong.setdefault(item["question"], f"want {item['section']}, got {got['section']}: {got['answer'][:70]}")
    c, u = max(t["covered"], 1), max(t["unc"], 1)
    print(f"questions: {t['n']}   (answerable {t['covered']}, not covered {t['unc']})\n")
    print("| Measure | Result |\n| --- | --- |")
    print(f"| Right fact | {t['fact']} / {t['covered']} ({t['fact'] / c:.1%}) |")
    print(f"| Right section | {t['sec']} / {t['covered']} ({t['sec'] / c:.1%}) |")
    print(f"| Not covered: said \"ask HR\" | {t['refused']} / {t['unc']} ({t['refused'] / u:.1%}) |")
    print(f"| Covered, but said \"ask HR\" by mistake | {t['wrong_hr']} / {t['covered']} |")
    for q, why in list(wrong.items())[:show]:
        print("  WRONG:", q, "->", why)
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--handbooks", type=int, default=0); ap.add_argument("--grid", action="store_true"); ap.add_argument("--file", default="tests/my_questions.json"); ap.add_argument("--show", type=int, default=12)
    args = ap.parse_args()
    if not args.handbooks and not args.grid:
        items = json.loads((ROOT / args.file).read_text(encoding="utf-8"))
        import assistant.qa as qa
        return run([(qa.handbook_path(), items)], args.show)
    gen, mk = load("data", "generate"), load("tools", "make_questions")
    tmp = tempfile.TemporaryDirectory(); batches = []
    for i in range(args.handbooks or 20):
        email = f"student{i}@example.com"; gen.make(email, Path(tmp.name) / str(i))
        key = [dict(question=q, section=s, must_include=[str(f) for f in facts]) for _, q, s, facts in mk.key(gen.values(email))]
        batches.append((Path(tmp.name) / str(i) / "handbook.md", key))
    if not args.grid:
        return run(batches, args.show)
    import assistant.qa as qa
    print("MIN_SCORE  MIN_COVERAGE  right-fact  said-ask-HR-when-not-covered  ask-HR-by-mistake")
    for ms in (1.0, 2.0, 3.0):
        for mc in (0.35, 0.45, 0.55, 0.65, 0.75):
            qa.MIN_SCORE, qa.MIN_COVERAGE = ms, mc
            import io, contextlib
            with contextlib.redirect_stdout(io.StringIO()):
                t = run(batches, 0)
            print(f"{ms:9} {mc:13} {t['fact'] / t['covered']:11.1%} {t['refused'] / t['unc']:29.1%} {t['wrong_hr']:19}")


if __name__ == "__main__":
    main()
