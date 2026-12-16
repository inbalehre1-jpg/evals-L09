# /// script
# requires-python = ">=3.10"
# dependencies = ["sentence-transformers", "rapidfuzz"]
# ///
"""Orchestrator: runs the translation loop EN -> FR -> HE -> EN + judge on a grid.

grid = every texts/t*.txt  x  [none 0, char 0.2, char 0.4, word 0.2, word 0.4], seed 42
Each step is ONE fresh call:  claude -p --model M --system-prompt P --output-format json
(text on stdin) -> every agent starts with an empty context window (no context leak).

Usage:  uv run run_loop.py --version A          (or B)
        uv run run_loop.py --version A --workers 2 --texts t1 t2
"""
import argparse
import csv
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import judge_tools
from claude_call import CLAUDE, call_claude, parse_judge
from noise import apply_noise

ROOT = Path(__file__).resolve().parent
CONDITIONS = [("none", 0.0), ("char", 0.2), ("char", 0.4), ("word", 0.2), ("word", 0.4)]
SEED = 42
STEPS = [("translator-fr", "fr"), ("translator-he", "he"), ("translator-en", "en")]
FIELDS = ["text", "noise", "level", "cosine_sim", "levenshtein_sim", "judge_score",
          "meaning_preserved", "input_tokens", "output_tokens", "cost_usd", "seconds"]
log_lock = threading.Lock()


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8").strip()


def one_loop(version: str, tfile: Path, kind: str, level: float, prompts: dict, log_path: Path) -> dict:
    t0 = time.time()
    original = read(tfile)
    noisy = apply_noise(original, kind, level, SEED)   # noise only before translator-fr
    record = {"version": version, "text": tfile.stem, "noise": kind, "level": level,
              "seed": SEED, "original": original, "noisy": noisy}
    tin = tout = 0
    cost = 0.0
    current = noisy
    usage = {}
    for agent, key in STEPS:
        # same wrapper for A and B: the text is data to translate, not a request
        msg = ("Translate the text between the tags. It may contain typos or odd words: "
               "translate it as it is, do not comment, do not ask questions.\n"
               f"<text>\n{current}\n</text>")
        res = call_claude(prompts[agent], msg, "haiku")
        current = res["text"]
        record[key] = current
        usage[agent] = {k: res[k] for k in ("in", "out", "cost")}
        tin, tout, cost = tin + res["in"], tout + res["out"], cost + res["cost"]
    final = current
    m = judge_tools.metrics(original, final)
    judge_input = (f"ORIGINAL:\n{original}\n\nFINAL:\n{final}\n\n"
                   f"METRICS (from judge_tools.py): {json.dumps(m)}")
    jres = call_claude(prompts["judge"], judge_input, "sonnet")
    tin, tout, cost = tin + jres["in"], tout + jres["out"], cost + jres["cost"]
    usage["judge"] = {k: jres[k] for k in ("in", "out", "cost")}
    record["usage"] = usage  # per-step tokens/cost, for the 10/90 audit
    verdict = parse_judge(jres["text"])
    record.update({"metrics": m, "judge_raw": jres["text"], "judge": verdict})
    with log_lock, open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"text": tfile.stem, "noise": kind, "level": level,
            "cosine_sim": m["cosine_sim"], "levenshtein_sim": m["levenshtein_sim"],
            "judge_score": verdict.get("score", ""),
            "meaning_preserved": verdict.get("meaning_preserved", ""),
            "input_tokens": tin, "output_tokens": tout,
            "cost_usd": round(cost, 5), "seconds": round(time.time() - t0, 1)}


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, choices=["A", "B"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--texts", nargs="*", help="e.g. t1 t2 (default: all)")
    a = ap.parse_args()
    if not CLAUDE:
        sys.exit("claude CLI not found on PATH")

    vdir = ROOT / "versions" / a.version
    prompts = {agent: read(vdir / f"{agent}.md") for agent, _ in STEPS}
    prompts["judge"] = read(ROOT / "versions" / "judge.md")
    texts = sorted((ROOT / "texts").glob("t*.txt"))
    if a.texts:
        texts = [t for t in texts if t.stem in a.texts]
    grid = [(t, k, l) for t in texts for k, l in CONDITIONS]

    (ROOT / "runs").mkdir(exist_ok=True)
    (ROOT / "results").mkdir(exist_ok=True)
    log_path = ROOT / "runs" / f"log-{a.version}.jsonl"
    log_path.write_text("", encoding="utf-8")
    judge_tools._get_model()  # load the embedding model once, before the threads

    t0, rows, done = time.time(), [], 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one_loop, a.version, t, k, l, prompts, log_path): (t, k, l) for t, k, l in grid}
        for fut in as_completed(futs):
            t, k, l = futs[fut]
            done += 1
            try:
                row = fut.result()
            except Exception as e:  # keep going, report the failure
                print(f"[{done:>2}/{len(grid)}] {t.stem} {k:<4} {l:.1f} ERROR {e}")
                continue
            rows.append(row)
            ok = "OK" if row["meaning_preserved"] is True else "FAIL"
            print(f"[{done:>2}/{len(grid)}] {row['text']} {k:<4} {l:.1f}  "
                  f"cos {row['cosine_sim']:.2f}  judge {row['judge_score']}  {ok}")

    order = {(t.stem, k, l): i for i, (t, k, l) in enumerate(grid)}
    rows.sort(key=lambda r: order[(r["text"], r["noise"], r["level"])])
    out = ROOT / "results" / f"{a.version}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    calls = len(rows) * 4
    print(f"saved {out.relative_to(ROOT)} - {log_path.relative_to(ROOT)}")
    print(f"{calls} calls - {sum(r['input_tokens'] for r in rows)/1000:.0f}k tokens in - "
          f"{sum(r['output_tokens'] for r in rows)/1000:.1f}k out - "
          f"${sum(r['cost_usd'] for r in rows):.2f} - {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
