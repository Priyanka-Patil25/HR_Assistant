"""Builds two extra question files from YOUR handbook's numbers. Questions are new wordings, not the Step 2 ones.

    python tools/make_fresh_questions.py --me your.email@example.com

  tests/my_fresh_questions.json    10 answerable + 3 not covered.  USE THESE TO IMPROVE the assistant (add synonyms etc.)
  tests/my_holdout_questions.json  10 answerable + 4 not covered.  NEVER tune on these. Run them rarely, to see your honest score.

Check them:   python tools/check_questions.py tests/my_fresh_questions.json
Measure them: python tools/evaluate.py --file tests/my_fresh_questions.json
"""
from __future__ import annotations

import argparse, importlib.util, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("generate", ROOT / "data" / "generate.py")
gen = importlib.util.module_from_spec(spec); spec.loader.exec_module(gen)


def fresh(v):
    return [
        ("direct", "Until what time do the core hours run?", "2.1", [v["core_end"]]),
        ("paraphrase", "From what amount do I need to attach a receipt?", "7.2", [v["receipt_min"]]),
        ("paraphrase", "What is the budget per person for a team outing?", "7.6", [v["team_event"]]),
        ("paraphrase", "What share of the repair cost do I pay if my laptop is damaged through carelessness?", "9.3", [v["damage_pct"]]),
        ("paraphrase", "What is the longest unpaid leave I can take?", "4.8", [v["lwp"]]),
        ("paraphrase", "How many days of earned leave do I earn each month?", "4.2", [v["accrual"]]),
        ("paraphrase", "What portion of my CTC is basic salary?", "17.2", [v["basic_pct"]]),
        ("direct", "How many fire drills are conducted in a year?", "14.1", [v["fire_drills"]]),
        ("paraphrase", "My life cover is how many times my annual salary?", "11.3", [v["life_multiple"]]),
        ("paraphrase", "How many months of service before I can apply for an internal transfer?", "18.3", [v["ijp_months"]]),
        ("not_covered", "Is there a policy on tattoos or piercings?", None, []),
        ("not_covered", "Do I get a paid day off for volunteering?", None, []),
        ("not_covered", "Can the company help with relocation costs when I move to another country?", None, []),
    ]


def holdout(v):
    return [
        ("paraphrase", "How many minutes late can I arrive without getting a late mark?", "2.3", [v["late_grace"]]),
        ("paraphrase", "In how many working days does HR reply to my queries?", "1.4", [v["hr_sla"]]),
        ("paraphrase", "How old must my laptop be before I can buy it from the company?", "9.5", [v["buyback_years"]]),
        ("paraphrase", "How much do I get per km if I ride my own motorbike?", "6.5", [v["bike_rate"]]),
        ("paraphrase", "What percentage of my basic salary goes to provident fund?", "17.3", [v["pf_pct"]]),
        ("paraphrase", "If the company pays for my course, how long must I stay afterwards?", "7.5", [v["learning_bond"]]),
        ("paraphrase", "By how many months can my probation be extended?", "13.1", [v["prob_ext"]]),
        ("paraphrase", "How long must my referred friend stay before I receive the referral bonus?", "13.3", [v["referral_months"]]),
        ("paraphrase", "Up to what amount can I claim without a receipt?", "7.2", [v["no_receipt_cap"]]),
        ("paraphrase", "How many weeks can I work fully from home in one stretch?", "5.2", [v["remote_weeks"]]),
        ("not_covered", "Is cryptocurrency allowed for salary payment?", None, []),
        ("not_covered", "Can I get my electricity bill reimbursed?", None, []),
        ("not_covered", "Do I get a gift or a day off on my birthday?", None, []),
        ("not_covered", "Are there vegan options in the pantry?", None, []),
    ]


def write(name, rows):
    out = [{"question": q, "section": s, "must_include": [str(f) for f in facts], "kind": kind} for kind, q, s, facts in rows]
    path = ROOT / "tests" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(out)} questions to tests/{name}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(); ap.add_argument("--me", required=True)
    values = gen.values(ap.parse_args().me)
    write("my_fresh_questions.json", fresh(values))
    write("my_holdout_questions.json", holdout(values))
