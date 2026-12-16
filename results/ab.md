# A/B test - version B vs version A

H0: version B is not better than version A

pairs: 19 (4 texts x 4 noise conditions), paired permutation test, 10,000 sign flips, seed 0, one-sided

| metric | mean A | mean B | diff | p (one-sided) | effect size (diff/sd) |
|---|---|---|---|---|---|
| judge_score | 1.84 | 1.74 | -0.11 | 0.937 | -0.23 |
| cosine_sim | 0.64 | 0.65 | +0.01 | 0.378 | 0.08 |

**Conclusion:** On the judge score we cannot reject H0 (p = 0.937 >= 0.05): no improvement was shown - which is NOT proof that B is worse.

Caveats: only 20 pairs, one repeat (seed 42); the judge is an LLM; a single change (prompt) between A and B.
