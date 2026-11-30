# EvidenceAgentBench

A small, open benchmark of clinical evidence synthesis by tool-using LLM agents. An agent receives a clinical PICO question, searches PubMed and Europe PMC, and submits a structured answer. An LLM judge grades the answer criterion by criterion against a rubric built from a recent Cochrane systematic review: the direction of the effect, the estimate, the GRADE certainty and its wording, the harms, and penalties such as citing a source that was never retrieved.

**Release v0.9** accompanies version 1 of the paper (27 November 2026):

> Abdurrahman Gumus. *EvidenceAgentBench: rubric-scored evaluation of LLM agents on clinical evidence synthesis.* [arXiv:2611.37125](https://arxiv.org/abs/2611.37125). The PDF is in this repository: [`docs/arxiv_v1/report.pdf`](docs/arxiv_v1/report.pdf).

**Status of this release.** The rubrics were drafted by the author from the reviews' abstracts. Their review by physicians is under way, and no physician decision enters this release. The judges are local LLMs that have not yet been compared with physicians; a blinded physician grading of 52 answers, frozen in advance, is planned under [`docs/VALIDATION_PROTOCOL.md`](docs/VALIDATION_PROTOCOL.md). Release v1.0, with version 2 of the paper, will report both.

![Overview of EvidenceAgentBench: items and rubrics from recent Cochrane reviews, the agent with its tools in two conditions, local judges, and the planned physician validation](docs/arxiv_v1/figures/fig_overview.png)

## What is in the benchmark

- **65 questions from 50 Cochrane reviews** first published between 2 July and 13 October 2026 (`data/items.json`). Each question carries the author's paraphrase of the review's finding: direction, estimate, GRADE certainty, downgrade reasons and harms. No Cochrane text is stored; abstracts are fetched at run time.
- **A rubric per question** (`data/rubrics_draft0.json`): up to eight positive criteria and five penalties, generated from one template by `bench/make_rubrics.py`, with a check that no criterion can be met by an empty answer.
- **An agent harness** built on Inspect AI (`bench/evidence_bench.py`, `bench/tools.py`), with two conditions. In the Open condition the tools have no date limit, so the agent may find the review itself. In the Clean-room condition the tools stop at the review's search date, the review is blocked and the Cochrane Database of Systematic Reviews is hidden.
- **A first evaluation** of four locally run open-weight agents, graded by a local judge and re-judged by two further local judges: 780 Open rollouts (65 questions, three rollouts each), 160 Clean-room rollouts (40 questions, one rollout each), a budget sensitivity run, and a failure analysis of 60 coded transcripts. All inference and grading ran on one laptop. The judge is never an agent.

## Results in brief

Mean rubric score with a 95% bootstrap interval over review clusters, under the judge of record (`gemma4:31b`) and the draft-0 rubrics. pass^3 is the share of questions whose three rollouts all score at least 0.6. The paper has the full tables, the definitions and the limits.

| Agent | Open: mean [95% CI] | Open: pass^3 | Clean-room: mean [95% CI] | Clean-room: submitted |
|---|---|---|---|---|
| muse-glimmer | 0.895 [0.855, 0.934] | 0.83 | 0.432 [0.319, 0.546] | 27 of 40 |
| nemotron-3.5-super | 0.888 [0.865, 0.910] | 0.89 | 0.570 [0.506, 0.629] | 39 of 40 |
| qwen3.8 | 0.876 [0.850, 0.903] | 0.80 | 0.434 [0.338, 0.529] | 31 of 40 |
| ornith-1.5 | 0.839 [0.788, 0.882] | 0.71 | 0.320 [0.210, 0.429] | 20 of 40 |

- No pair of agents could be ranked in the Open condition. The rule: a paired difference of at least 0.07 with an interval that excludes zero.
- The most frequent loss was wording that does not match the certainty of the evidence (19% to 33% of Open rollouts). In the Open condition 78% of those answers were worded too strongly.
- Open answers that read the review failed in 2.3% of cases, against 29.8% of those that never retrieved it.
- The Clean-room ranking depends on the message budget, so it is not reported as a property of the models.
- A second judge from another model family agreed with the judge of record on 94% of 8,047 Open criterion decisions (Cohen's kappa 0.88). One penalty, for citing an irrelevant source, carried most of the disagreement and moved agent rankings.

## What is withheld in this release

To keep the planned physician grading blind, everything specific to the 13 questions of the grading sample is withheld until that grading is complete: their transcripts in every condition and rollout, their rows in the item-level result tables and in the failure-coding files, and the sample manifest. The questions themselves and their rubrics are public.

What remains: 624 of 780 Open and 136 of 160 Clean-room transcripts, 46 of 60 coded transcripts and 236 of 284 wording labels. [`HELD_BACK.md`](HELD_BACK.md) lists what is withheld, with a SHA-256 for every withheld or filtered file, so that release v1.0 can be checked against it. The pooled results in the paper and in the result tables include all 65 questions.

If you are a physician who takes part in the grading: please do not open the paper or this repository before your grading is done.

## Repository map

| Path | What it holds |
|---|---|
| `data/` | The questions, the draft-0 rubrics, the selections (Clean-room subset, over-refusal controls), the candidate list with the screening decisions, and the scripts that built them. See [`data/README.md`](data/README.md) |
| `bench/` | The Inspect task, the tools, the judge and the scorer, and the analysis scripts. See [`bench/README.md`](bench/README.md) |
| `results/` | Result tables as JSON, Markdown and CSV. See [`results/README.md`](results/README.md) |
| `logs_public/` | Redacted Inspect logs of the main Open and Clean-room runs. See [`logs_public/README.md`](logs_public/README.md) |
| `docs/arxiv_v1/` | The paper: LaTeX sources, generated tables, figures and the PDF. See [`docs/arxiv_v1/README.md`](docs/arxiv_v1/README.md) |
| [`docs/VALIDATION_PROTOCOL.md`](docs/VALIDATION_PROTOCOL.md) | The protocol of the physician validation, fixed with this release |
| [`docs/taxonomy_codebook.md`](docs/taxonomy_codebook.md) | The codebook of the failure analysis |
| [`docs/cleanroom_budget_plan.md`](docs/cleanroom_budget_plan.md) | The design and analysis plan of the budget sensitivity run, written before that run |
| [`HELD_BACK.md`](HELD_BACK.md) | What is withheld until release v1.0, with the hashes |

## Running it

Python 3.12 with `inspect_ai` 0.3.281, `httpx`, `python-dotenv` and `jsonschema`. A `.env` file at the repository root holds `NCBI_API_KEY` and `NCBI_EMAIL` for the PubMed E-utilities; it is git-ignored, and the tools read the values from the environment. The released runs used local models through [Ollama](https://ollama.com). An API model works with the same commands when the model name is changed.

```bash
# derived tags with a fixed 64K context window (Ollama's OpenAI-compatible endpoint ignores a per-request size)
python bench/ollama_variants.py qwen3.8:27b-mlx-bf16 gemma4:31b-mlx

# Open condition, three rollouts per question
inspect eval bench/evidence_bench.py@evidence_open --model ollama/qwen3.8:27b-mlx-bf16-ctx64k \
    -T judge=ollama/gemma4:31b-mlx-ctx64k -T epochs=3 --log-dir logs/my-open --max-connections 1

# Clean-room condition (the questions flagged `cleanroom`)
inspect eval bench/evidence_bench.py@evidence_cleanroom --model ollama/qwen3.8:27b-mlx-bf16-ctx64k \
    -T judge=ollama/gemma4:31b-mlx-ctx64k --log-dir logs/my-cleanroom --max-connections 1

python bench/summarize.py --logs logs/my-open --out results/my-open    # tables with cluster-bootstrap intervals
python bench/audit.py --logs logs/my-open --out results/my-open        # tool-trace audit
python bench/rescore.py --src logs/my-open --dst logs/my-open-judge2 --judge ollama/<another judge>    # re-judge the stored answers
```

These commands set no temperature or top-p for the agent, as in the paper's runs. What Ollama does with such requests changed while the study ran. The main runs were made with Ollama 0.40.6 to 0.40.11, whose OpenAI-compatible endpoint applied temperature 1.0 and top-p 1.0. From Ollama 0.40.14 the model's own defaults apply, temperature 1.0 and top-p 0.95 for the four agents, and the budget sensitivity run was made that way. To repeat the values of the main runs on a current Ollama, add `--temperature 1.0 --top-p 1.0` to the `inspect eval` command: the two options reach the agent only, and the judge keeps its own settings (checked with Inspect AI 0.3.281 and Ollama 0.40.16).

Raw logs of a run contain fetched abstracts and should not be published. `bench/redact_logs.py` writes a copy without the abstracts and verifies it.

The scripts in `docs/arxiv_v1/` that generate the paper's tables read the complete, unredacted logs and the sample manifest, so they do not run from this release. Their generated files are included, and the paper builds from that folder with `latexmk -pdf report.tex`.

## What this benchmark does not claim

- It has not been validated in clinical practice or against clinical outcomes. It does not show that any model is safe for clinical use or performs at a physician's level.
- The rubrics were not written by physicians, and no physician decision has entered them yet.
- The LLM judges have not yet been compared with physicians, and a judge is not equivalent to a physician.
- It is not free of contamination. The review conclusions were published from July 2026, newer than the published training cut-offs of major commercial models. The trials they synthesise are older, the evaluated open-weight models publish no cut-off, and 18 questions have an earlier review version with the same conclusion. Results are reported split by that label.
- It evaluates four locally run open-weight models. Nothing here describes API or frontier models.
- No Cochrane abstract, plain-language summary or Summary-of-Findings text is redistributed, and no endorsement by Cochrane is implied.
- It is not used by, endorsed by or developed with any company.

## Licences

Code: MIT (`LICENSE`). The author's own artefacts (questions, structured facts, rubrics, labels, result tables, redacted logs, the paper): CC BY 4.0 (`LICENSE-CC-BY-4.0.txt`). Abstracts are fetched at run time from PubMed and Europe PMC, courtesy of the U.S. National Library of Medicine and EMBL-EBI, and are not redistributed.

## How to cite

Please cite the paper; [`CITATION.cff`](CITATION.cff) has the entry. The archived copy of this release has the DOI [10.5281/zenodo.24375031](https://doi.org/10.5281/zenodo.24375031).

## Notes

- An AI assistant was used in building this benchmark and in writing the paper; the paper's declarations say for what.
- New Cochrane reviews appear every month, so the question pool can be refreshed under the same rules.
- Questions and corrections are welcome as issues in this repository.

Abdurrahman Gumus, MIRA Lab, Department of Computer Engineering, Isparta University of Applied Sciences, Isparta, Türkiye.
