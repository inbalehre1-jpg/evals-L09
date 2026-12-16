# /// script
# requires-python = ">=3.10"
# ///
"""Writes evals.md (one-page report) from the result files.

Usage: uv run make_evals.py
Sections marked  >> YOUR INSIGHT  are for you to write in your own words.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
R = ROOT / "results"


def rows(v):
    p = R / f"{v}.csv"
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def usage(v):
    """Sum tokens/cost per role from runs/log-<V>.jsonl."""
    out = {"product": [0, 0, 0.0], "testing": [0, 0, 0.0]}
    p = ROOT / "runs" / f"log-{v}.jsonl"
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        for agent, u in json.loads(line).get("usage", {}).items():
            # version A translators = the product; the judge and the whole B rerun = testing
            role = "product" if (v == "A" and agent != "judge") else "testing"
            out[role][0] += u["in"]
            out[role][1] += u["out"]
            out[role][2] += u["cost"]
    return out


def mean(xs):
    xs = [float(x) for x in xs if x != ""]
    return sum(xs) / len(xs) if xs else float("nan")


def main() -> None:
    A, B = rows("A"), rows("B")
    L = ["# evals.md - translation loop EN > FR > HE > EN", "",
         "## 1. Setup",
         "- Agents: `translator-fr`, `translator-he`, `translator-en` (haiku, one fresh "
         "`claude -p` call each = own context window) + `judge` (sonnet, sees only ORIGINAL and FINAL).",
         "- Test set: 4 e-commerce texts (`texts/t1..t4`): abstract, news, idioms, facts "
         "(names, numbers, date, negation). Fictitious names only.",
         "- Noise grid: none, char 20/40%, word 20/40%, seed 42, injected only before translator-fr.",
         "- Metrics: Levenshtein similarity, cosine similarity "
         "(paraphrase-multilingual-MiniLM-L12-v2), LLM judge with rubric.", "",
         "## 2. Results", "",
         "| version | loops | mean cosine | mean Levenshtein | mean judge (1-5) | meaning kept |",
         "|---|---|---|---|---|---|"]
    for name, rs in (("A", A), ("B", B)):
        if rs:
            kept = sum(1 for r in rs if r["meaning_preserved"].lower() == "true")
            L.append(f"| {name} | {len(rs)} | {mean(r['cosine_sim'] for r in rs):.2f} | "
                     f"{mean(r['levenshtein_sim'] for r in rs):.2f} | "
                     f"{mean(r['judge_score'] for r in rs):.2f} | {kept}/{len(rs)} |")
    L += ["", "Files: [A.csv](results/A.csv) - [B.csv](results/B.csv) - "
          "[noise-A.png](results/noise-A.png) - [confusion.md](results/confusion.md) - "
          "[ab.md](results/ab.md) - [log-A.jsonl](runs/log-A.jsonl)", "",
          "![noise graph](results/noise-A.png)", ""]
    for f in ("confusion.md", "ab.md"):
        p = R / f
        if p.exists():
            body = p.read_text(encoding="utf-8").split("\n", 1)[1]
            L += [f"### {f}", body.strip(), ""]
    L += ["## 3. When does each metric lie?",
          "- **Levenshtein** lies when the wording changes but the meaning stays (synonyms, word order) "
          "and when one letter-level change flips the meaning (a lost `not`, Cohen > Kahn).",
          "- **Cosine** lies when a short word that flips the meaning disappears: "
          "`did not approve` and `approved` are close vectors, so a high cosine can hide a broken text.",
          "- **LLM judge** lies through its own biases (position, length, self-preference) "
          "and can be too strict on free paraphrase - that is why we check it against human labels.", ""]
    ua, ub = usage("A"), usage("B")
    prod = ua["product"]
    test = [ua["testing"][i] + ub["testing"][i] for i in range(3)]
    tot_tok = prod[0] + prod[1] + test[0] + test[1]
    if tot_tok:
        share = 100 * (prod[0] + prod[1]) / tot_tok
        L += ["## 4. 10/90 audit (from runs/log-*.jsonl)", "",
              "| part | tokens in | tokens out | cost $ |", "|---|---|---|---|",
              f"| product (translators, version A) | {prod[0]:,} | {prod[1]:,} | {prod[2]:.2f} |",
              f"| testing (judge + B rerun) | {test[0]:,} | {test[1]:,} | {test[2]:.2f} |", "",
              f"Product share of all tokens: **{share:.0f}%** "
              "(human labelling time and the scripts are not counted here).", ""]
    L += ["## 5. Limits",
          "- Only 4 texts, 1 repeat (seed 42) - margins of error are large (n = 20 loops, 19 pairs in the A/B: one judge reply in B was not valid JSON).",
          "- Only 10 human labels, from one person - weak evidence about the judge.",
          "- The loop measures the stability of the whole chain, not the quality of the French "
          "or the Hebrew in the middle.", "",
          "## 6. Insights and next steps",
          "- **Word noise hurts far more than character noise.** At 20% word noise the judge already "
          "drops to 0.2 (1/5); with character noise the decline is gradual - the model can guess a "
          "misspelled word, but a replaced word is simply gone.",
          "- **The metrics disagree.** At 20% character noise cosine stays high (~0.89) while the judge "
          "already says the meaning broke. Levenshtein is only ~0.8 even with no noise, because the loop "
          "rephrases - it punishes wording, not meaning.",
          "- **The first run had a hidden bug that only the Eval exposed:** translator-he received "
          "noisy text, decided it was English, and replied with a question instead of translating; "
          "translator-en then 'translated' the question. cosine ~0 revealed it. Fix: every call is a "
          "clean model call (no tools) and the text is wrapped as data. Tokens per call fell ~16x.",
          "- The safety filter blocked t3 + word noise in the first run (false positive, [bio]); "
          "after the fix it passed. Another failure mode you only find by testing.",
          "- **A/B:** version B (role/task/format + silent checklist) did not improve the judge score "
          "(p = 0.94). Noise destroys the facts before the translator sees them, so asking to "
          "preserve them cannot help. Not significant is not proof B is worse.",
          "- **Judging the judge:** on 10 blind labels cosine >= 0.85 agreed 10/10, the judge 9/10 "
          "(one false alarm, FN). No dangerous FP in this small sample - weak evidence. "
          "Note: the labels were made on the first version-A run (results/A-labelled.csv); "
          "A was re-run afterwards with the fixed code for a fair A/B.",
          "- **10/90:** the translators are a small part of the tokens; the judge (sonnet) and the "
          "B rerun are most of the cost - testing is most of the work.", "",
          "- Homework/bonus: 6+ texts (one Hebrew), noise 0-50%, seeds 42/43/44, "
          "threshold sweep for cosine, two human labellers + Cohen's kappa, a second A/B test.", ""]
    (ROOT / "evals.md").write_text("\n".join(L), encoding="utf-8")
    print("saved evals.md")


if __name__ == "__main__":
    main()
