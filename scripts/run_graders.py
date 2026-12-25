"""Mark the saved answers again with the published graders and compare with data/.

python scripts/run_graders.py        needs uv (https://docs.astral.sh/uv/) and internet access

Each tool is installed at a fixed version in its own temporary environment. Code from
simple-evals, OpenCompass and MedCalc-Bench is downloaded at a fixed commit and is not
copied into this repository. No model is called, so it costs nothing.
"""
from __future__ import annotations

import ast
import csv
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime
from decimal import Decimal as D
from pathlib import Path

DATA = Path(__file__).parents[1] / "data"
RAW = "https://raw.githubusercontent.com"
NUMGLOT = "numglot @ git+https://github.com/sam34makes/numglot@e1445a4923a84f11debbeec5b64c2d781ab6dac0"
FILES = {
    "simple_evals.py": f"{RAW}/openai/simple-evals/652c89d0ca9df547706735883097e9537d40dc47/mgsm_eval.py",
    "opencompass.py": f"{RAW}/open-compass/opencompass/88cc770/opencompass/datasets/gsm8k.py",
    "medcalc_run.py": f"{RAW}/ncbi-nlp/MedCalc-Bench/20b10f9d66a8c3b0356ae3138533f5ec91666b6a/evaluation/run.py",
    "medcalc_evaluate.py": f"{RAW}/ncbi-nlp/MedCalc-Bench/20b10f9d66a8c3b0356ae3138533f5ec91666b6a/evaluation/evaluate.py",
}
TOOLS = {
    "last-number": [],
    "numglot": [],
    "simple-evals": [],
    "opencompass": [],
    "math-verify": ["math-verify[antlr4_13_2]==0.9.0"],
    "inspect-match": ["inspect-ai==0.3.298"],
    "inspect-math": ["inspect-ai==0.3.298", "latex2sympy2-extended==1.11.0", "sympy==1.14.0"],
    "lm-eval-mgsm": ["lm-eval==0.4.13"],
    "lm-eval-gsm8k": ["lm-eval==0.4.13"],
    "lighteval": ["lighteval==0.13.0"],
    "helm": ["crfm-helm==0.5.16"],
}
# Runs inside each temporary environment.
WORKER = '''
import json, sys
from numglot.graders import TOOLS, quiet
tool = TOOLS[sys.argv[1]]
with quiet():
    grade = tool.load()
    for line in open(sys.argv[2], encoding="utf-8"):
        r = json.loads(line)
        try:
            ok = grade(r["text"], r["key"], r["lang"]) if tool.pass_locale else grade(r["text"], r["key"])
            error = ""
        except Exception as e:  # a crash is a result too
            ok, error = None, type(e).__name__
        print("@@" + json.dumps([r["row"], ok, error]))
'''


def functions(path: Path, *names: str) -> dict:
    """Load only the named functions, so that the rest of the file does not run."""
    space = dict(re=re, math=math, datetime=datetime)
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.FunctionDef) and node.name in names:
            node.decorator_list = []
            exec(compile(ast.Module([node], []), str(path), "exec"), space)
    return space


def final_answer(text: str) -> str:
    last = [line for line in text.strip().splitlines() if line.strip()][-1]
    return last.split(":", 1)[1].strip()


def medcalc(tmp: Path):
    """MedCalc-Bench reads JSON. Calculator 49 is one of its decimal items, with a 5% margin."""
    extract = functions(tmp / "medcalc_run.py", "extract_answer")["extract_answer"]
    correct = functions(tmp / "medcalc_evaluate.py", "check_correctness")["check_correctness"]

    def grade(text: str, key: str) -> bool:
        k = float(key)
        reply = json.dumps({"step_by_step_thinking": "x", "answer": final_answer(text)}, ensure_ascii=False)
        try:
            answer = extract(reply, 49)
            answer = answer[0] if isinstance(answer, tuple) else answer
            return bool(correct(answer, str(k), 49, str(k * 1.05), str(k * 0.95)))
        except Exception:  # its own runner counts a crash as incorrect
            return False

    return grade


def published() -> dict:
    out = {}
    for name in ("grader_results.csv", "shifted_key_results.csv"):
        with open(DATA / name, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                out[r["grader"], r["model"], r.get("case", "right"), r["question"], r["language"]] = r["accepted"] == "True"
    return out


def main() -> int:
    answers = [json.loads(x) for x in (DATA / "answers.jsonl").read_text("utf-8").splitlines()]
    rows = []
    for a in answers:
        key = D(a["key"])
        for case, k in (("right", key), ("answer_tenth", key * 10), ("answer_tenfold", key / 10)):
            where = (a["model"], case, a["id"][:3], a["lang"])
            rows.append(dict(row=len(rows), text=a["text"], key=format(k.normalize(), "f"), lang=a["lang"], where=where))
    expected, wrong = published(), 0
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        for name, url in FILES.items():
            urllib.request.urlretrieve(url, tmp / name)
        (tmp / "worker.py").write_text(WORKER, encoding="utf-8")
        (tmp / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        env = dict(os.environ, NUMGLOT_SIMPLE_EVALS_MGSM=str(tmp / "simple_evals.py"),
                   NUMGLOT_OPENCOMPASS_GSM8K=str(tmp / "opencompass.py"), PYTHONUTF8="1")
        results = {}
        for tool, packages in TOOLS.items():
            command = ["uv", "run", "--quiet", "--isolated", "--no-project", "--python", "3.12"]
            for package in (NUMGLOT, *packages):
                command += ["--with", package]
            done = subprocess.run([*command, "python", "worker.py", tool, "rows.jsonl"], cwd=tmp, env=env,
                                  capture_output=True, text=True, encoding="utf-8")
            results[tool] = [json.loads(x[2:]) for x in done.stdout.splitlines() if x.startswith("@@")]
            if len(results[tool]) != len(rows):
                print(f"{tool}: did not finish\n{done.stderr[-800:]}")
                wrong += 1
        grade = medcalc(tmp)
        results["medcalc-bench"] = [[r["row"], grade(r["text"], r["key"]), ""] for r in rows]
    for tool, marks in results.items():
        differs = [rows[i]["where"] for i, ok, _ in marks if bool(ok) != expected[(tool, *rows[i]["where"])]]
        wrong += len(differs)
        print(f"{tool:14} {len(marks)} marks, {len(differs)} differ from the published results", *differs[:3])
    print("Everything matches." if not wrong else "Some results differ.")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
