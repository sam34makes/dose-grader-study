"""Recompute the article's main numbers from the files in data/. Needs only Python 3.10+.

python scripts/check_numbers.py      exits with 1 if a number differs from the article
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from decimal import Decimal as D
from math import comb, sqrt
from pathlib import Path

DATA = Path(__file__).parents[1] / "data"
TO_ENGLISH = str.maketrans("۰۱۲۳۴۵۶۷۸۹٫", "0123456789.")
GPT, GEMINI, CLAUDE = "gpt-5.4-mini", "gemini-2.5-flash-lite", "claude-haiku-4-5"
COLUMNS = (("en", None), ("it", GPT), ("it", GEMINI), ("it", CLAUDE), ("fa", GPT), ("fa", GEMINI))

# Table 1: correct answers accepted. lighteval raised an error on every Persian answer.
ACCEPTED = {
    "medcalc-bench": (60, 4, 11, 4, 20, 0),
    "helm": (60, 4, 11, 4, 20, 0),
    "lm-eval-gsm8k": (60, 4, 11, 4, 20, 0),
    "simple-evals": (60, 4, 11, 4, 20, 0),
    "opencompass": (60, 4, 11, 4, 20, 4),
    "inspect-match": (60, 4, 11, 4, 20, 20),
    "math-verify": (60, 20, 20, 20, 20, 0),
    "lm-eval-mgsm": (60, 20, 20, 20, 20, 0),
    "lighteval": (60, 20, 20, 20, 0, 0),
}
# Table 2: tenfold errors accepted (English too low, too high, Italian too low, too high).
TENFOLD = {
    "inspect-match": (0, 0, 31, 0),
    "helm": (0, 0, 28, 0),
    "lm-eval-gsm8k": (0, 0, 28, 0),
    "simple-evals": (0, 0, 28, 0),
    "lm-eval-mgsm": (42, 21, 42, 21),
    "medcalc-bench": (0, 0, 3, 0),
    "opencompass": (0, 0, 3, 0),
    "math-verify": (0, 0, 0, 0),
    "lighteval": (0, 0, 0, 0),
}


def table(name: str) -> list[dict]:
    with open(DATA / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def number(text: str) -> D:
    """The number a person reads in a final answer such as '2,5 mg' or '۲٫۵ میلی‌گرم'."""
    plain = text.translate(TO_ENGLISH).replace(",", ".")
    return D(re.match(r"\s*(\d+(?:\.\d+)?)", plain).group(1))


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[int, int]:
    p, d = k / n, 1 + z * z / n
    mid, half = p + z * z / (2 * n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(100 * (mid - half) / d), round(100 * (mid + half) / d)


def mcnemar(b: int, c: int) -> float:
    n = b + c
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2**n) if n else 1.0


failed = 0


def check(what: str, got, expected) -> None:
    global failed
    failed += got != expected
    print(f"{'ok  ' if got == expected else 'DIFF'} {what}: {got}" + ("" if got == expected else f", article says {expected}"))


answers = [json.loads(x) for x in (DATA / "answers.jsonl").read_text("utf-8").splitlines()]
marks = table("grader_results.csv")
shifted = table("shifted_key_results.csv")
final = {(r["model"], r["question"], r["language"]): (r["final_answer"], r["key"]) for r in marks}

check("answers", (len(answers), len(final)), (167, 167))
check("answers equal to the key", sum(number(a) == D(k) for a, k in final.values()), 167)

decimals = [a for (_, _, lang), (a, k) in final.items() if lang == "it" and "." in k]
check("Italian answers with a decimal comma", (sum("," in a for a in decimals), len(decimals)), (41, 48))
check("  95% interval", wilson(41, 48), (73, 93))

print("\nTable 1, correct answers accepted")
hits = Counter()
for r in marks:
    if r["accepted"] == "True":
        hits[r["grader"], r["language"], r["model"]] += 1
        hits[r["grader"], r["language"], None] += 1
for grader, expected in ACCEPTED.items():
    check(grader, tuple(hits[grader, lang, model] for lang, model in COLUMNS), expected)
check("lighteval errors in Persian", sum(r["grader"] == "lighteval" and bool(r["error"]) for r in marks), 47)
check("Italian answers accepted by six graders", {hits[g, "it", None] for g in list(ACCEPTED)[:6]}, {19})
check("  95% interval", wilson(19, 60), (21, 44))
rejected = [r for r in marks if r["grader"] == "helm" and r["language"] == "it" and r["accepted"] != "True"]
check("  rejected answers with a comma", (sum("," in r["final_answer"] for r in rejected), len(rejected)), (41, 41))
ok = {(r["model"], r["question"]) for r in marks if r["grader"] == "helm" and r["language"] == "it" and r["accepted"] == "True"}
questions = [f"q{i:02d}" for i in range(1, 21)]
b = sum((GEMINI, q) in ok and (GPT, q) not in ok for q in questions)
c = sum((GPT, q) in ok and (GEMINI, q) not in ok for q in questions)
check("  Gemini against GPT, exact p", round(mcnemar(b, c), 3), 0.016)

print("\nTable 2, tenfold errors accepted")
passed = Counter((r["grader"], r["language"], r["case"]) for r in shifted if r["accepted"] == "True")
for grader, expected in TENFOLD.items():
    cases = [(lang, case) for lang in ("en", "it") for case in ("answer_tenth", "answer_tenfold")]
    check(grader, tuple(passed[(grader, *x)] for x in cases), expected)

print("\nAll numbers match the article." if not failed else f"\n{failed} numbers differ from the article.")
sys.exit(bool(failed))
