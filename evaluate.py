"""Score Kasauti against the labelled claim sets (for the deck and report).

Usage:
  python evaluate.py                 # both sets, AI + rules if GEMINI_API_KEY or ANTHROPIC_API_KEY is set
  python evaluate.py --rules-only    # rule engine alone
Writes results/<set>_<mode>.csv
"""
import argparse
import csv
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

try:
    from kasauti.ai_engine import ai_available, provider
    from kasauti.engine import run_check
except ModuleNotFoundError:  # files uploaded flat
    from ai_engine import ai_available, provider
    from engine import run_check

LABELS = ["Pass", "Review", "Block"]


def evaluate(path, use_ai):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))

    def one(r):
        return run_check(r["claim"], r["channel"], r["category"], r["evidence_supplied"], r["visual_note"],
                         r["is_food"] == "yes", use_ai=use_ai)

    with ThreadPoolExecutor(max_workers=(2 if provider() == "gemini" else 6) if use_ai else 1) as ex:
        res = list(ex.map(one, rows))
    cm = Counter((r["expected_verdict"], x.verdict) for r, x in zip(rows, res))
    acc = sum(cm[(l, l)] for l in LABELS)
    n = len(rows)
    mode = "ai" if use_ai else "rules"
    print(f"\n{os.path.basename(path)} [{res[0].mode if res else mode}]  accuracy {acc}/{n} = {acc / n:.0%}")
    print("rows = expected, cols = Kasauti:", LABELS)
    for a in LABELS:
        print(f"  {a:7}", [cm[(a, b)] for b in LABELS])
    blk = sum(cm[("Block", b)] for b in LABELS)
    print(f"  Risky caught: {cm[('Block', 'Block')]}/{blk}; risky passed as Verified: {cm[('Block', 'Pass')]}")
    os.makedirs("results", exist_ok=True)
    out = f"results/{os.path.splitext(os.path.basename(path))[0]}_{mode}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "claim", "expected", "kasauti", "match", "score", "rules", "summary", "rewrite", "engine"])
        for r, x in zip(rows, res):
            w.writerow([r["id"], r["claim"], r["expected_verdict"], x.verdict, x.verdict == r["expected_verdict"], x.score,
                        "+".join(sorted({f["rule"] for f in x.findings})), x.summary, x.rewrite, x.mode])
    print("  saved", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules-only", action="store_true")
    a = ap.parse_args()
    use_ai = (not a.rules_only) and ai_available()
    if not a.rules_only and not use_ai:
        print("No GEMINI_API_KEY or ANTHROPIC_API_KEY set: running rules only.")
    for p in ("claims_test_set.csv", "claims_holdout_set.csv"):
        evaluate(os.path.join("data", p) if os.path.exists(os.path.join("data", p)) else p, use_ai)
