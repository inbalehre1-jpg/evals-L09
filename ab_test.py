# /// script
# requires-python = ">=3.10"
# ///
"""A/B test: version B vs version A, paired permutation test (sign flips).

Pairs A.csv and B.csv by (text, noise, level).  H0: B is not better than A.
10,000 random sign flips, seed 0, one-sided p.  Writes results/ab.md
Usage: uv run ab_test.py
"""
import csv
import random
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N_PERM = 10_000


def load(v):
    with open(ROOT / "results" / f"{v}.csv", encoding="utf-8") as f:
        return {(r["text"], r["noise"], r["level"]): r for r in csv.DictReader(f)}


def perm_test(diffs, n_perm=N_PERM, seed=0):
    """One-sided paired permutation test: P(mean of sign-flipped diffs >= observed)."""
    rng = random.Random(seed)
    obs = statistics.mean(diffs)
    hits = 0
    for _ in range(n_perm):
        m = sum(d if rng.random() < 0.5 else -d for d in diffs) / len(diffs)
        if m >= obs - 1e-12:
            hits += 1
    return (hits + 1) / (n_perm + 1)


def analyse(pairs, col):
    a = [float(x[col]) for x, _ in pairs]
    b = [float(y[col]) for _, y in pairs]
    d = [bi - ai for ai, bi in zip(a, b)]
    sd = statistics.stdev(d) if len(d) > 1 else 0.0
    return dict(mean_a=statistics.mean(a), mean_b=statistics.mean(b), diff=statistics.mean(d),
                p=perm_test(d), effect=(statistics.mean(d) / sd) if sd else float("nan"))


def main() -> None:
    A, B = load("A"), load("B")
    keys = [k for k in A if k in B and A[k]["judge_score"] != "" and B[k]["judge_score"] != ""]
    pairs = [(A[k], B[k]) for k in keys]
    n_texts = len({k[0] for k in keys})
    res = {c: analyse(pairs, c) for c in ("judge_score", "cosine_sim")}
    j = res["judge_score"]
    if j["p"] < 0.05:
        concl = (f"On the judge score we reject H0 (p = {j['p']:.3f} < 0.05): "
                 "version B is better than A on these texts.")
    else:
        concl = (f"On the judge score we cannot reject H0 (p = {j['p']:.3f} >= 0.05): "
                 "no improvement was shown - which is NOT proof that B is worse.")
    lines = ["# A/B test - version B vs version A", "",
             "H0: version B is not better than version A", "",
             f"pairs: {len(pairs)} ({n_texts} texts x {len(pairs)//max(n_texts,1)} noise conditions), "
             f"paired permutation test, {N_PERM:,} sign flips, seed 0, one-sided", "",
             "| metric | mean A | mean B | diff | p (one-sided) | effect size (diff/sd) |",
             "|---|---|---|---|---|---|"]
    for c, r in res.items():
        lines.append(f"| {c} | {r['mean_a']:.2f} | {r['mean_b']:.2f} | {r['diff']:+.2f} | "
                     f"{r['p']:.3f} | {r['effect']:.2f} |")
    lines += ["", f"**Conclusion:** {concl}", "",
              "Caveats: only 20 pairs, one repeat (seed 42); the judge is an LLM; "
              "a single change (prompt) between A and B."]
    (ROOT / "results" / "ab.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
