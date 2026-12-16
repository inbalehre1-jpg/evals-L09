# evals.md - translation loop EN > FR > HE > EN

## 1. Setup
- Agents: `translator-fr`, `translator-he`, `translator-en` (haiku, one fresh `claude -p` call each = own context window) + `judge` (sonnet, sees only ORIGINAL and FINAL).
- Test set: 4 e-commerce texts (`texts/t1..t4`): abstract, news, idioms, facts (names, numbers, date, negation). Fictitious names only.
- Noise grid: none, char 20/40%, word 20/40%, seed 42, injected only before translator-fr.
- Metrics: Levenshtein similarity, cosine similarity (paraphrase-multilingual-MiniLM-L12-v2), LLM judge with rubric.

## 2. Results

| version | loops | mean cosine | mean Levenshtein | mean judge (1-5) | meaning kept |
|---|---|---|---|---|---|
| A | 20 | 0.64 | 0.63 | 1.85 | 4/20 |
| B | 20 | 0.66 | 0.62 | 1.74 | 4/20 |

Files: [A.csv](results/A.csv) - [B.csv](results/B.csv) - [noise-A.png](results/noise-A.png) - [confusion.md](results/confusion.md) - [ab.md](results/ab.md) - [log-A.jsonl](runs/log-A.jsonl)

![noise graph](results/noise-A.png)

### confusion.md
Positive = meaning kept. n = 10 human labels.

| judge | TP | FP | FN | TN | acc | prec | rec |
|---|---|---|---|---|---|---|---|
| judge agent | 2 | 0 | 1 | 7 | 0.90 | 1.00 | 0.67 |
| cosine >= 0.85 | 3 | 0 | 0 | 7 | 1.00 | 1.00 | 1.00 |

## Dangerous errors (FP of cosine)

- none in this sample

Agrees more with the humans (accuracy): **cosine >= 0.85**

### ab.md
H0: version B is not better than version A

pairs: 19 (4 texts x 4 noise conditions), paired permutation test, 10,000 sign flips, seed 0, one-sided

| metric | mean A | mean B | diff | p (one-sided) | effect size (diff/sd) |
|---|---|---|---|---|---|
| judge_score | 1.84 | 1.74 | -0.11 | 0.937 | -0.23 |
| cosine_sim | 0.64 | 0.65 | +0.01 | 0.378 | 0.08 |

**Conclusion:** On the judge score we cannot reject H0 (p = 0.937 >= 0.05): no improvement was shown - which is NOT proof that B is worse.

Caveats: only 20 pairs, one repeat (seed 42); the judge is an LLM; a single change (prompt) between A and B.

## 3. When does each metric lie?
- **Levenshtein** lies when the wording changes but the meaning stays (synonyms, word order) and when one letter-level change flips the meaning (a lost `not`, Cohen > Kahn).
- **Cosine** lies when a short word that flips the meaning disappears: `did not approve` and `approved` are close vectors, so a high cosine can hide a broken text.
- **LLM judge** lies through its own biases (position, length, self-preference) and can be too strict on free paraphrase - that is why we check it against human labels.

## 4. 10/90 audit (from runs/log-*.jsonl)

| part | tokens in | tokens out | cost $ |
|---|---|---|---|
| product (translators, version A) | 69,131 | 31,370 | 0.03 |
| testing (judge + B rerun) | 132,087 | 54,208 | 0.35 |

Product share of all tokens: **35%** (human labelling time and the scripts are not counted here).

## 5. Limits
- Only 4 texts, 1 repeat (seed 42) - margins of error are large (n = 20 loops, 19 pairs in the A/B: one judge reply in B was not valid JSON).
- Only 10 human labels, from one person - weak evidence about the judge.
- The loop measures the stability of the whole chain, not the quality of the French or the Hebrew in the middle.

## 6. Insights and next steps
- **Word noise hurts far more than character noise.** At 20% word noise the judge already drops to 0.2 (1/5); with character noise the decline is gradual - the model can guess a misspelled word, but a replaced word is simply gone.
- **The metrics disagree.** At 20% character noise cosine stays high (~0.89) while the judge already says the meaning broke. Levenshtein is only ~0.8 even with no noise, because the loop rephrases - it punishes wording, not meaning.
- **The first run had a hidden bug that only the Eval exposed:** translator-he received noisy text, decided it was English, and replied with a question instead of translating; translator-en then 'translated' the question. cosine ~0 revealed it. Fix: every call is a clean model call (no tools) and the text is wrapped as data. Tokens per call fell ~16x.
- The safety filter blocked t3 + word noise in the first run (false positive, [bio]); after the fix it passed. Another failure mode you only find by testing.
- **A/B:** version B (role/task/format + silent checklist) did not improve the judge score (p = 0.94). Noise destroys the facts before the translator sees them, so asking to preserve them cannot help. Not significant is not proof B is worse.
- **Judging the judge:** on 10 blind labels cosine >= 0.85 agreed 10/10, the judge 9/10 (one false alarm, FN). No dangerous FP in this small sample - weak evidence. Note: the labels were made on the first version-A run (results/A-labelled.csv); A was re-run afterwards with the fixed code for a fair A/B.
- **10/90:** the translators are a small part of the tokens; the judge (sonnet) and the B rerun are most of the cost - testing is most of the work.

- Homework/bonus: 6+ texts (one Hebrew), noise 0-50%, seeds 42/43/44, threshold sweep for cosine, two human labellers + Cohen's kappa, a second A/B test.
