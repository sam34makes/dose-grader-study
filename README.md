# When the grader misreads the dose

**Three AI models got every dose right. The software that marked them often said they were wrong.**

This is the data and code for a small pilot study.

📄 **[Read the paper (PDF)](paper/when-the-grader-misreads-the-dose.pdf)** · DOI [10.5281/zenodo.25617261](https://doi.org/10.5281/zenodo.25617261)

It is a preprint and has not been peer reviewed. The medicines and orders are invented, no patient
data were used, and nothing here is dosing advice.

## What I found

I wrote 20 dosing questions in English, Italian and Persian and gave them to three language models.
All 167 answers were correct. Then I marked them with nine published grader setups, the kind of code
that decides a model's score.

| Correct answers accepted | English | Italian: GPT | Italian: Gemini | Italian: Claude | Persian: GPT | Persian: Gemini |
| --- | --- | --- | --- | --- | --- | --- |
| MedCalc-Bench, HELM, lm-eval (GSM8K), simple-evals | 60/60 | **4/20** | **11/20** | **4/20** | 20/20 | **0/20** |
| OpenCompass (GSM8K) | 60/60 | **4/20** | **11/20** | **4/20** | 20/20 | **4/20** |
| Inspect (`match`) | 60/60 | **4/20** | **11/20** | **4/20** | 20/20 | 20/20 |
| math-verify, lm-eval (MGSM) | 60/60 | 20/20 | 20/20 | 20/20 | 20/20 | **0/20** |
| lighteval | 60/60 | 20/20 | 20/20 | 20/20 | error | error |

The reason is how numbers are written. An Italian writes `2,5 mg` and a Persian speaker may write
`۲٫۵`, but many graders expect `2.5`. The models looked different only because they wrote numbers
differently.

Some graders could also miss a real mistake. When I made the answer key ten times higher, three of
them still accepted 28 of 60 Italian answers, because they delete the comma and read `2,5` as 25.
These errors were simulated. No model made one.

## Check it yourself

This recomputes the numbers in both of the paper's tables from the saved results. It needs only Python 3.10 or newer:

```console
$ python scripts/check_numbers.py
```

This marks all the answers again with the original graders, at fixed versions. It needs
[uv](https://docs.astral.sh/uv/) and takes a few minutes. It calls no AI model, so it is free:

```console
$ python scripts/run_graders.py
```

## What is here

| File | What it holds |
| --- | --- |
| `data/questions.jsonl` | 60 questions: 20 problems in three languages, with the answer key |
| `data/answers.jsonl` | 167 full model answers, collected on 24 December 2026 |
| `data/grader_results.csv` | Each answer marked by each grader |
| `data/shifted_key_results.csv` | The same, with the key made ten times higher (`answer_tenth`) or lower (`answer_tenfold`) |
| `scripts/build_questions.py` | Builds the questions and computes the keys |
| `scripts/check_numbers.py` | Recomputes the paper's numbers |
| `scripts/run_graders.py` | Runs the graders again |

The result files also hold three graders that are not in the paper's tables: a simple last-number
rule, Inspect's `math` scorer, and [numglot](https://github.com/sam34makes/numglot), which I made
for this problem. The paper explains why.

## Limits

- Twenty easy questions, three small models and one run each. This cannot show how often it happens.
- One model's Persian run was incomplete: 7 of 20 answers.
- It does not show that any published score is wrong.
- A doctor or pharmacist has not checked the answer keys, and native speakers have not reviewed the
  translations. **If you can help with either, please open an issue.**

## Cite

> Hashemi, A. (2026). *When the Grader Misreads the Dose: Decimal Commas and Persian Digits Change
> Automatic Scores for Language Models on Dosing Questions*. Zenodo.
> https://doi.org/10.5281/zenodo.25617261

## About

By [Amir Hashemi](https://github.com/sam34makes), medical student at the University of Campania
"Luigi Vanvitelli" and former surgical technologist. Claude, an AI assistant from Anthropic, helped
to write the questions, run the tests, search the literature and draft the text and code. One of the
tested models is made by the same company.

The code is under the [MIT licence](LICENSE). The paper and data are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The graders belong to their authors and
are downloaded, not copied here.
