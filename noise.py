# /// script
# requires-python = ">=3.10"
# ///
"""Controlled noise for the translation loop (standard library only).

char_noise: for a fraction `level` of the letters -> keyboard neighbour / delete / swap.
word_noise: replace a fraction `level` of the words with random unrelated words.
Same seed -> same output. Punctuation is kept.

CLI: uv run noise.py FILE --type char|word --level 0.2 --seed 42
"""
import argparse
import random
import re
import sys

KEYBOARD_ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
NEIGHBOURS = {}
for r, row in enumerate(KEYBOARD_ROWS):
    for c, ch in enumerate(row):
        near = []
        for dr in (-1, 0, 1):
            rr = r + dr
            if 0 <= rr < len(KEYBOARD_ROWS):
                for dc in (-1, 0, 1):
                    cc = c + dc
                    if (dr, dc) != (0, 0) and 0 <= cc < len(KEYBOARD_ROWS[rr]):
                        near.append(KEYBOARD_ROWS[rr][cc])
        NEIGHBOURS[ch] = near

RANDOM_WORDS = [
    "banana", "spaceship", "violin", "glacier", "pumpkin", "volcano", "umbrella",
    "dinosaur", "trumpet", "cactus", "submarine", "pillow", "lighthouse", "octopus",
    "marble", "tornado", "kettle", "zebra", "carpet", "meteor", "lantern", "walrus",
]


def _neighbour(ch: str, rng: random.Random) -> str:
    low = ch.lower()
    if low not in NEIGHBOURS:
        return ch
    new = rng.choice(NEIGHBOURS[low])
    return new.upper() if ch.isupper() else new


def char_noise(text: str, level: float, seed: int = 42) -> str:
    """Corrupt a fraction `level` of the letters (digits count as letters too)."""
    rng = random.Random(seed)
    chars = list(text)
    idx = [i for i, ch in enumerate(chars) if ch.isalnum()]
    k = round(len(idx) * level)
    targets = set(rng.sample(idx, k)) if k else set()
    out, i = [], 0
    while i < len(chars):
        ch = chars[i]
        if i in targets:
            op = rng.choice(["replace", "delete", "swap"])
            if op == "replace":
                out.append(_neighbour(ch, rng) if ch.isalpha() else str(rng.randint(0, 9)))
            elif op == "delete":
                pass
            else:  # swap with next char (if it is alphanumeric)
                if i + 1 < len(chars) and chars[i + 1].isalnum():
                    out.append(chars[i + 1])
                    out.append(ch)
                    i += 1
                else:
                    out.append(ch)
        else:
            out.append(ch)
        i += 1
    return "".join(out)


WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def word_noise(text: str, level: float, seed: int = 42) -> str:
    """Replace a fraction `level` of the words with random unrelated words."""
    rng = random.Random(seed)
    matches = list(WORD_RE.finditer(text))
    k = round(len(matches) * level)
    targets = set(rng.sample(range(len(matches)), k)) if k else set()
    out, last = [], 0
    for j, m in enumerate(matches):
        out.append(text[last:m.start()])
        word = m.group()
        if j in targets:
            new = rng.choice(RANDOM_WORDS)
            word = new.capitalize() if word[0].isupper() else new
        out.append(word)
        last = m.end()
    out.append(text[last:])
    return "".join(out)


def apply_noise(text: str, kind: str, level: float, seed: int = 42) -> str:
    if kind == "none" or level <= 0:
        return text
    if kind == "char":
        return char_noise(text, level, seed)
    if kind == "word":
        return word_noise(text, level, seed)
    raise ValueError(f"unknown noise type: {kind}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Add controlled noise to a text file")
    ap.add_argument("file")
    ap.add_argument("--type", choices=["char", "word"], default="char")
    ap.add_argument("--level", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--demo", action="store_true", help="print char/word at 20%% and 40%%")
    a = ap.parse_args()
    with open(a.file, encoding="utf-8") as f:
        text = f.read().strip()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    if a.demo:
        for kind in ("char", "word"):
            for lvl in (0.2, 0.4):
                print(f"{kind} {int(lvl*100)}%: {apply_noise(text, kind, lvl, a.seed)}\n")
        return
    print(apply_noise(text, a.type, a.level, a.seed))


if __name__ == "__main__":
    main()
