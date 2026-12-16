# /// script
# requires-python = ">=3.10"
# ///
"""Blind labelling sheet: results/human.csv (10 rows of A.csv, NO scores).

Picks rows with seed 1, at least 4 from 40% noise, a mix of the other levels.
Columns: id, original, final, human_kept (empty - YOU fill yes/no).
Usage: uv run label_sheet.py
"""
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    with open(ROOT / "results" / "A.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    texts = {}
    with open(ROOT / "runs" / "log-A.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            texts[(r["text"], r["noise"], float(r["level"]))] = (r["original"], r["en"])

    rng = random.Random(1)
    ids = list(range(len(rows)))
    high = [i for i in ids if float(rows[i]["level"]) >= 0.4]
    low = [i for i in ids if i not in high]
    pick = rng.sample(high, min(4, len(high)))
    pick += rng.sample(low, min(10 - len(pick), len(low)))
    rng.shuffle(pick)  # so the order does not reveal the noise level

    out = ROOT / "results" / "human.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:  # -sig: opens well in Excel
        w = csv.writer(f)
        w.writerow(["id", "original", "final", "human_kept"])
        for i in pick:
            r = rows[i]
            orig, final = texts[(r["text"], r["noise"], float(r["level"]))]
            w.writerow([i, orig, final, ""])
    print(f"saved {out.relative_to(ROOT)} with {len(pick)} rows - fill human_kept with yes/no")


if __name__ == "__main__":
    main()
