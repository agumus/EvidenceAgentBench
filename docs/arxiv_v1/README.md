# The paper, arXiv version 1

*EvidenceAgentBench: rubric-scored evaluation of LLM agents on clinical evidence synthesis* (version 1, 27 November 2026). [arXiv:2611.37125](https://arxiv.org/abs/2611.37125).

| File | What it is |
|---|---|
| `report.pdf` | The paper as built from this folder |
| `report.tex`, `appendix_reporting.tex`, `references.bib`, `report.bbl` | The LaTeX sources and the bibliography |
| `generated/` | Every number of the text (`numbers.tex`) and every results table, written by `make_tables.py` from the result files |
| `figures/` | The four figures (PDF for the paper, PNG for reading), drawn by `make_figures.py` |
| `make_tables.py`, `make_figures.py`, `check_tex.py` | The scripts that generate and check the sources |

To build the PDF: `latexmk -pdf report.tex` in this folder (TeX Live 2025 or later).

`make_tables.py` reads the complete, unredacted logs and the sample manifest, which this release withholds (`HELD_BACK.md`), so it does not run from the public tree; its output is in `generated/`. The numbers in the paper are pooled over all 65 questions, including the 13 questions of the physician grading sample.

This version uses author-drafted rubrics and local LLM judges. The physician review of the rubrics is under way and the blinded physician grading is planned, under the protocol in `../VALIDATION_PROTOCOL.md`; no physician decision enters this version. Version 2 will report both.
