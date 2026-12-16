# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib"]
# ///
"""Sensitivity graph: results/noise-A.png from results/A.csv.

Two panels (char noise, word noise); x = noise level 0-40%, y = score 0-1;
three lines: cosine_sim, levenshtein_sim, judge_score/5 (mean over texts).
Usage: uv run plot.py            (or: uv run plot.py --version B)
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent


def load(version: str):
    with open(ROOT / "results" / f"{version}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def series(rows, kind):
    """mean per level; level 0 comes from the 'none' condition."""
    acc = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["noise"] not in (kind, "none") or r["judge_score"] == "":
            continue
        lvl = float(r["level"])
        acc[lvl]["cosine_sim"].append(float(r["cosine_sim"]))
        acc[lvl]["levenshtein_sim"].append(float(r["levenshtein_sim"]))
        acc[lvl]["judge_score/5"].append(float(r["judge_score"]) / 5)
    levels = sorted(acc)
    return levels, {m: [sum(acc[l][m]) / len(acc[l][m]) for l in levels]
                    for m in ("cosine_sim", "levenshtein_sim", "judge_score/5")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="A")
    a = ap.parse_args()
    rows = load(a.version)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    style = {"cosine_sim": ("#2563eb", "o"), "levenshtein_sim": ("#9ca3af", "s"),
             "judge_score/5": ("#dc2626", "^")}
    for ax, kind, title in zip(axes, ("char", "word"), ("Character noise", "Word noise")):
        levels, vals = series(rows, kind)
        x = [l * 100 for l in levels]
        for m, ys in vals.items():
            color, marker = style[m]
            ax.plot(x, ys, marker=marker, color=color, linewidth=2, label=m)
        ax.set_title(title)
        ax.set_xlabel("noise level (%)")
        ax.set_xticks([0, 20, 40])
        ax.set_ylim(0, 1.05)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("score (0-1), mean over texts")
    axes[0].legend(loc="lower left")
    fig.suptitle(f"Translation loop EN>FR>HE>EN - quality vs noise (version {a.version}, seed 42)")
    fig.tight_layout()
    out = ROOT / "results" / f"noise-{a.version}.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out.relative_to(ROOT)}")
    for kind in ("char", "word"):
        levels, vals = series(rows, kind)
        print(kind, {m: [round(v, 2) for v in ys] for m, ys in vals.items()})


if __name__ == "__main__":
    main()
