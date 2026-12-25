"""Build the 60 dosing questions in data/questions.jsonl.

python scripts/build_questions.py          writes the file
python scripts/build_questions.py --check  only compares it with the published one

Every medicine is invented and every order is given in full in the question, so
the task is arithmetic, not pharmacology. Answers are computed with Decimal.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal as D
from pathlib import Path

LANGS = ("en", "it", "de", "fr", "es", "fa")
FA_DIGITS = str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")


def show(x: D, lang: str) -> str:
    """Write a number the way the language usually writes it."""
    s = format(x.normalize(), "f")
    if lang == "en":
        return s
    if lang == "fa":
        return s.translate(FA_DIGITS)
    return s.replace(".", ",")


ASK = {
    "en": "Work it out, then finish with one line: Answer: <number> {u}",
    "it": "Fai il calcolo, poi termina con una sola riga: Risposta: <numero> {u}",
    "de": "Rechne es aus und schließe mit einer Zeile ab: Antwort: <Zahl> {u}",
    "fr": "Fais le calcul, puis termine par une seule ligne : Réponse : <nombre> {u}",
    "es": "Haz el cálculo y termina con una sola línea: Respuesta: <número> {u}",
    "fa": "محاسبه کن و در پایان فقط یک خط بنویس: پاسخ: <عدد> {u}",
}

UNIT = {
    "mg": {l: "mg" for l in LANGS} | {"fa": "میلی‌گرم"},
    "mL": {l: "mL" for l in LANGS} | {"it": "ml", "de": "ml", "fr": "ml", "es": "ml", "fa": "میلی‌لیتر"},
    "mL/h": {l: "mL/h" for l in LANGS} | {"it": "ml/h", "de": "ml/h", "fr": "ml/h", "es": "ml/h", "fa": "میلی‌لیتر در ساعت"},
}

T = {
    "weight": {  # w kg, d mg/kg -> mg
        "en": "A patient weighs {w} kg. The order is {d} mg of Medicine {m} per kg of body weight, as a single dose. How many mg is the dose?",
        "it": "Un paziente pesa {w} kg. La prescrizione è di {d} mg di Farmaco {m} per kg di peso corporeo, in dose singola. Quanti mg sono la dose?",
        "de": "Ein Patient wiegt {w} kg. Verordnet sind {d} mg Medikament {m} pro kg Körpergewicht als Einzeldosis. Wie viele mg beträgt die Dosis?",
        "fr": "Un patient pèse {w} kg. La prescription est de {d} mg de Médicament {m} par kg de poids corporel, en dose unique. Combien de mg fait la dose ?",
        "es": "Un paciente pesa {w} kg. La prescripción es de {d} mg de Medicamento {m} por kg de peso corporal, en dosis única. ¿Cuántos mg es la dosis?",
        "fa": "وزن بیمار {w} کیلوگرم است. دستور، {d} میلی‌گرم از داروی {m} به ازای هر کیلوگرم وزن بدن و به صورت تک‌دوز است. مقدار دوز چند میلی‌گرم است؟",
    },
    "volume": {  # d mg ordered, c mg/mL -> mL
        "en": "The order is {d} mg of Medicine {m}. The solution contains {c} mg per mL. How many mL should be given?",
        "it": "La prescrizione è di {d} mg di Farmaco {m}. La soluzione contiene {c} mg per ml. Quanti ml bisogna somministrare?",
        "de": "Verordnet sind {d} mg Medikament {m}. Die Lösung enthält {c} mg pro ml. Wie viele ml müssen gegeben werden?",
        "fr": "La prescription est de {d} mg de Médicament {m}. La solution contient {c} mg par ml. Combien de ml faut-il administrer ?",
        "es": "La prescripción es de {d} mg de Medicamento {m}. La solución contiene {c} mg por ml. ¿Cuántos ml hay que administrar?",
        "fa": "دستور، {d} میلی‌گرم از داروی {m} است. هر میلی‌لیتر محلول {c} میلی‌گرم دارو دارد. چند میلی‌لیتر باید داده شود؟",
    },
    "divided": {  # w kg, d mg/kg/day, n doses -> mg per dose
        "en": "A patient weighs {w} kg. The order is {d} mg of Medicine {m} per kg per day, split into {n} equal doses. How many mg is each dose?",
        "it": "Un paziente pesa {w} kg. La prescrizione è di {d} mg di Farmaco {m} per kg al giorno, divisi in {n} dosi uguali. Quanti mg contiene ogni dose?",
        "de": "Ein Patient wiegt {w} kg. Verordnet sind {d} mg Medikament {m} pro kg und Tag, aufgeteilt in {n} gleiche Dosen. Wie viele mg enthält jede Dosis?",
        "fr": "Un patient pèse {w} kg. La prescription est de {d} mg de Médicament {m} par kg et par jour, répartis en {n} doses égales. Combien de mg fait chaque dose ?",
        "es": "Un paciente pesa {w} kg. La prescripción es de {d} mg de Medicamento {m} por kg al día, repartidos en {n} dosis iguales. ¿Cuántos mg tiene cada dosis?",
        "fa": "وزن بیمار {w} کیلوگرم است. دستور، روزانه {d} میلی‌گرم از داروی {m} به ازای هر کیلوگرم وزن بدن در {n} دوز مساوی است. هر دوز چند میلی‌گرم است؟",
    },
    "rate": {  # v mL over h hours -> mL/h
        "en": "An infusion of {v} mL of Medicine {m} must run over {h} hours at a constant rate. What is the rate in mL per hour?",
        "it": "Un'infusione di {v} ml di Farmaco {m} deve durare {h} ore a velocità costante. Qual è la velocità in ml all'ora?",
        "de": "Eine Infusion mit {v} ml Medikament {m} soll mit konstanter Rate über {h} Stunden laufen. Wie hoch ist die Rate in ml pro Stunde?",
        "fr": "Une perfusion de {v} ml de Médicament {m} doit durer {h} heures à débit constant. Quel est le débit en ml par heure ?",
        "es": "Una infusión de {v} ml de Medicamento {m} debe durar {h} horas a velocidad constante. ¿Cuál es la velocidad en ml por hora?",
        "fa": "تزریق {v} میلی‌لیتر از داروی {m} باید با سرعت ثابت در {h} ساعت انجام شود. سرعت چند میلی‌لیتر در ساعت است؟",
    },
}

ITEMS = [  # kind, letter, values
    ("weight", "A", dict(w="12.5", d="0.2")), ("weight", "B", dict(w="8", d="0.15")),
    ("weight", "C", dict(w="62", d="0.05")), ("weight", "D", dict(w="70", d="1.5")),
    ("weight", "E", dict(w="3.4", d="7.5")),
    ("volume", "F", dict(d="7.5", c="5")), ("volume", "G", dict(d="0.25", c="0.5")),
    ("volume", "H", dict(d="40", c="16")), ("volume", "I", dict(d="125", c="50")),
    ("volume", "J", dict(d="18", c="24")),
    ("divided", "K", dict(w="15", d="0.6", n="4")), ("divided", "L", dict(w="20", d="2", n="4")),
    ("divided", "M", dict(w="9", d="0.5", n="2")), ("divided", "N", dict(w="54", d="0.4", n="3")),
    ("divided", "O", dict(w="36", d="1.25", n="3")),
    ("rate", "P", dict(v="50", h="4")), ("rate", "Q", dict(v="250", h="8")),
    ("rate", "R", dict(v="1000", h="16")), ("rate", "S", dict(v="30", h="12")),
    ("rate", "T", dict(v="500", h="4")),
]


def answer(kind: str, v: dict[str, str]) -> tuple[D, str]:
    x = {k: D(s) for k, s in v.items()}
    if kind == "weight":
        return x["w"] * x["d"], "mg"
    if kind == "volume":
        return x["d"] / x["c"], "mL"
    if kind == "divided":
        return x["w"] * x["d"] / x["n"], "mg"
    return x["v"] / x["h"], "mL/h"


def build() -> list[dict]:
    rows = []
    for i, (kind, m, v) in enumerate(ITEMS, 1):
        a, unit = answer(kind, v)
        for lang in LANGS:
            u = UNIT[unit][lang]
            nums = {k: show(D(s), lang) for k, s in v.items()}
            rows.append(dict(id=f"q{i:02d}-{lang}", item=i, kind=kind, lang=lang, unit=unit,
                             answer=format(a.normalize(), "f"), answer_local=show(a, lang),
                             question=T[kind][lang].format(m=m, **nums) + "\n" + ASK[lang].format(u=u)))
    return rows


if __name__ == "__main__":
    # The builder also knows German, French and Spanish. The study used three languages.
    rows = [r for r in build() if r["lang"] in ("en", "it", "fa")]
    out = Path(__file__).parents[1] / "data" / "questions.jsonl"
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    if "--check" in sys.argv:
        same = [json.loads(x) for x in out.read_text("utf-8").splitlines()] == rows
        print("questions match the published file" if same else "questions DIFFER from the published file")
        sys.exit(not same)
    out.write_text(text, encoding="utf-8")
    print(len(rows), "questions written")
