# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib"]
# ///
"""Judge the judges: confusion matrices vs the human label.

Joins results/human.csv with results/A.csv by id. Positive = meaning kept.
(1) judge meaning_preserved   (2) cosine_sim >= 0.85
Saves results/confusion.md + results/confusion.png
Usage: uv run confusion.py   [--threshold 0.85]
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent


def truthy(v: str) -> bool:
    return str(v).strip().lower() in ("yes", "y", "true", "1", "כן")


def counts(pairs):
    tp = sum(1 for h, p in pairs if h and p)
    fp = sum(1 for h, p in pairs if not h and p)
    fn = sum(1 for h, p in pairs if h and not p)
    tn = sum(1 for h, p in pairs if not h and not p)
    n = tp + fp + fn + tn
    acc = (tp + tn) / n if n else 0
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    return dict(TP=tp, FP=fp, FN=fn, TN=tn, acc=acc, prec=prec, rec=rec)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=float, default=0.85)
    a = ap.parse_args()
    with open(ROOT / "results" / "A.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    with open(ROOT / "results" / "human.csv", encoding="utf-8-sig") as f:
        human = [r for r in csv.DictReader(f) if r["human_kept"].strip()]
    if not human:
        raise SystemExit("human.csv has no labels yet - fill human_kept with yes/no")

    judge_pairs, cos_pairs, fp_notes = [], [], []
    for h in human:
        r = rows[int(h["id"])]
        hk = truthy(h["human_kept"])
        jk = truthy(r["meaning_preserved"])
        ck = float(r["cosine_sim"]) >= a.threshold
        judge_pairs.append((hk, jk))
        cos_pairs.append((hk, ck))
        if ck and not hk:
            fp_notes.append(f"id {h['id']} ({r['text']} {r['noise']} {r['level']}, "
                            f"cos {float(r['cosine_sim']):.2f}): cosine passed, human says broken")

    results = {"judge agent": counts(judge_pairs), f"cosine >= {a.threshold}": counts(cos_pairs)}
    lines = ["# Confusion matrices vs human labels", "",
             f"Positive = meaning kept. n = {len(human)} human labels.", "",
             "| judge | TP | FP | FN | TN | acc | prec | rec |",
             "|---|---|---|---|---|---|---|---|"]
    for name, c in results.items():
        lines.append(f"| {name} | {c['TP']} | {c['FP']} | {c['FN']} | {c['TN']} | "
                     f"{c['acc']:.2f} | {c['prec']:.2f} | {c['rec']:.2f} |")
    lines += ["", "## Dangerous errors (FP of cosine)", ""]
    lines += [f"- {n}" for n in fp_notes] or ["- none in this sample"]
    best = max(results, key=lambda k: results[k]["acc"])
    lines += ["", f"Agrees more with the humans (accuracy): **{best}**"]
    (ROOT / "results" / "confusion.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    for ax, (name, c) in zip(axes, results.items()):
        grid = [[c["TP"], c["FN"]], [c["FP"], c["TN"]]]
        ax.imshow([[1, 0], [0.6, 1]], cmap="RdYlGn", vmin=0, vmax=1, alpha=0.35)
        labels = [["TP", "FN"], ["FP", "TN"]]
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{labels[i][j]}\n{grid[i][j]}", ha="center", va="center", fontsize=14)
        ax.set_xticks([0, 1], ["judge: kept", "judge: broken"])
        ax.set_yticks([0, 1], ["human: kept", "human: broken"])
        ax.set_title(f"{name}\nacc {c['acc']:.2f}  prec {c['prec']:.2f}  rec {c['rec']:.2f}")
    fig.tight_layout()
    fig.savefig(ROOT / "results" / "confusion.png", dpi=150)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
