# Confusion matrices vs human labels

Positive = meaning kept. n = 10 human labels.

| judge | TP | FP | FN | TN | acc | prec | rec |
|---|---|---|---|---|---|---|---|
| judge agent | 2 | 0 | 1 | 7 | 0.90 | 1.00 | 0.67 |
| cosine >= 0.85 | 3 | 0 | 0 | 7 | 1.00 | 1.00 | 1.00 |

## Dangerous errors (FP of cosine)

- none in this sample

Agrees more with the humans (accuracy): **cosine >= 0.85**
