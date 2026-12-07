"""Step 4b: compare ways to find the right section. These numbers go into RESEARCH.md.

    python tools/compare_retrieval.py --handbooks 30

It makes many different handbooks (one per fake email), builds questions from each one's own numbers (the list in
tools/make_questions.py), and counts how often each method puts the RIGHT section first ("top-1") or among the best 3.
Only questions the handbook answers are used here: saying "Please ask HR" is Step 5.
"""
from __future__ import annotations

import argparse, importlib.util, math, re, sys, tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from assistant.chunker import parse                    # noqa: E402
from assistant.search import Index, tokens             # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / ("data" if name == "generate" else "tools") / f"{name}.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


gen, mk = load("generate"), load("make_questions")


# --- method A: BM25 on whole sections (what assistant/search.py does) ---------------------------------------------
def method_bm25_sections(chunks):
    index = Index(chunks)
    return lambda q: [c.sid for _, c in index.search(q, top=3)]


# --- method B: TF-IDF + cosine similarity on whole sections (the classic simple alternative) ---------------------
def method_tfidf_sections(chunks):
    live = [c for c in chunks if not c.superseded]
    docs = [Counter(tokens(c.text + " " + c.title)) for c in live]
    df = Counter(w for d in docs for w in d)
    idf = lambda w: math.log((1 + len(docs)) / (1 + df[w])) + 1
    vec = lambda counts: {w: n * idf(w) for w, n in counts.items()}
    norm = lambda v: math.sqrt(sum(x * x for x in v.values())) or 1
    vectors = [(vec(d), norm(vec(d))) for d in docs]

    def search(q):
        qv = vec(Counter(tokens(q))); qn = norm(qv)
        sims = [(sum(x * v.get(w, 0) for w, x in qv.items()) / (qn * n), c.sid) for (v, n), c in zip(vectors, live)]
        return [sid for s, sid in sorted(sims, reverse=True)[:3] if s > 0]
    return search


# --- method C: BM25 on fixed-size windows of 80 words (overlap 20), ignoring headings ------------------------------
def method_bm25_fixed(chunks, size=80, step=60):
    words, owner = [], []
    for c in chunks:
        if c.superseded:
            continue
        w = (c.title + " " + c.text).split()
        words += w; owner += [c.sid] * len(w)
    windows = []
    for start in range(0, len(words), step):
        part = owner[start:start + size]
        windows.append(type("W", (), {"sid": Counter(part).most_common(1)[0][0], "title": "", "text": " ".join(words[start:start + size]),
                                      "superseded": False, "pieces": [], "label": ""})())
    index = Index(windows)

    def search(q):
        seen = []
        for _, w in index.search(q, top=10):
            if w.sid not in seen:
                seen.append(w.sid)
        return seen[:3]
    return search


METHODS = {"BM25 on whole sections (chosen)": method_bm25_sections,
           "TF-IDF + cosine on whole sections": method_tfidf_sections,
           "BM25 on fixed 80-word windows": method_bm25_fixed}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--handbooks", type=int, default=30); ap.add_argument("--show", type=int, default=8)
    n = ap.parse_args().handbooks
    top1, top3, total, misses = Counter(), Counter(), 0, {}
    for i in range(n):
        email = f"student{i}@example.com"
        with tempfile.TemporaryDirectory() as d:
            gen.make(email, Path(d))
            chunks = parse((Path(d) / "handbook.md").read_text(encoding="utf-8"))
            searchers = {name: make(chunks) for name, make in METHODS.items()}
            for kind, question, section, _ in mk.key(gen.values(email)):
                if section is None or kind == "trick":
                    continue
                total += 1
                for name, search in searchers.items():
                    got = search(question)
                    top1[name] += bool(got and got[0] == section); top3[name] += section in got
                    if name.startswith("BM25 on whole") and not (got and got[0] == section):
                        misses.setdefault(question, f"want {section}, got {got[:3]}")
    print(f"{n} handbooks, {total} answerable questions\n")
    print(f"{'method':38} {'top-1':>8} {'top-3':>8}")
    for name in METHODS:
        print(f"{name:38} {top1[name] / total:8.1%} {top3[name] / total:8.1%}")
    print("\nquestions the chosen method gets wrong at top-1:", len(misses) or "none")
    for q, why in list(misses.items())[:ap.parse_args().show]:
        print("  -", q, "->", why)


if __name__ == "__main__":
    main()
