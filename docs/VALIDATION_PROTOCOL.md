# Protocol of the physician validation

Fixed with version 0.9 of EvidenceAgentBench (arXiv version 1, 27 November 2026). The protocol was fixed before the
physician review of the rubrics began. When this file was published that review was under way and the blinded
grading had not begun; no physician decision enters version 0.9. Version 1.0 (arXiv version 2) reports the results.
Any deviation from this protocol will be reported there.

## 1. Purpose

Version 0.9 scores every answer with rubrics drafted by the author (draft-0) and with local LLM judges. Two things
are still to be established by physicians:

1. whether the rubrics are clinically right (the rubric review, which produces rubrics v1.0);
2. how closely each judge agrees with physicians on the same answers and criteria (the blinded grading).

## 2. What is frozen

- **The sample.** 52 answers: 13 questions times the four agents, Open condition, first rollout.
- **Selection rule.** Eligible questions are the 30 of the first review part (`eab_001` to `eab_030`) that have a
  scored answer from every agent. They are sorted by their mean draft-0 score across the agents (ties by id), and 13
  are taken evenly spaced over that range. Every agent's answer to each picked question is in the sample. Response
  keys R01 to R52 follow a seeded permutation (seed 7). Script: `bench/export_for_kappa.py`; freeze record:
  `bench/freeze_physician_sample.py`.
- **When.** 6 November 2026, from the draft-0 scores, before any physician input.
- **Hashes (SHA-256).**

| File | SHA-256 |
| --- | --- |
| Sample manifest (holds the hash of each of the 52 answers) | `98a84902a731db7b88350fa2fac9af57512aad88fcd104391c7be8e8a7d78ab6` |
| Blind sheet of the frozen answers (private) | `e90d4d545800ec1e2c324dd2fd620fd819c074ecdba76c31cab1168e97896658` |
| Key that maps response keys to models (private) | `f77e8a00a7e410ba9ae82a0c6c1b25768ab0a2bee757ca686a44f908bbdb076d` |

The manifest hash is also printed in the report. The manifest itself is withheld until version 1.0, because it
lists judge scores of the sampled questions; `HELD_BACK.md` explains what is withheld and gives a hash for every
withheld file.

## 3. Rubric review

- Physicians go through every criterion of the draft-0 rubrics and mark each *keep*, *edit*, *delete* or *unsure*.
  The five criteria shared by all questions are decided once. The item-specific criterion c8 counts only when a
  physician confirms it.
- Where a physician writes a comment instead of complete wording, the author drafts the wording and the physician
  confirms it. Every decision goes into a change log.
- If several physicians review, each reviews every criterion independently. The criteria on which their decisions
  differ are then settled in writing, with each physician confirming the final wording. The agreement between their
  independent decisions is reported, and so is any difference that could not be settled.
- The result is frozen as rubrics v1.0.

## 4. Blinded grading

- **Graders.** Physicians who take part as collaborators (co-authors of the version that reports their work, if
  they meet the ICMJE criteria), not as research participants.
- **Blinding.** Each grader is blind to the model that wrote an answer, to every judge's decision and, if there are
  several graders, to the other graders' decisions.
- **What a grader sees.** What the judges see: the question, the answer (markdown symbols removed, wording
  unchanged), the identifiers the agent retrieved, and each judge-graded criterion of the v1.0 rubric with its
  points. The criterion p1 (a cited source that was not retrieved) is computed by the harness and is not graded.
- **Decision.** Met or not met for each criterion, with an optional note.
- **Exposure to the results.** Graders are asked not to read the report or the repository before they have
  finished. Each states afterwards whether they had, and version 1.0 reports the answers.

## 5. Judges

- Judge of record: `gemma4:31b`. Second judge: `laguna-s-2.1`. A third judge, `ripple-preview:65b`, is a
  sensitivity judge and cannot become primary.
- The judge of record and the second judge re-grade the 52 answers with the v1.0 wording, with the prompt and
  settings of version 0.9. Their decisions are stored and hashed before any returned grading file is opened.

## 6. Analysis

- **Unit.** One criterion decision on one answer. A pair is formed only where the physician and the judge saw
  identical criterion text. p1 is excluded.
- **Statistics.** Percent agreement, Cohen's kappa, Gwet's AC1 and macro-F1 (the mean of the F1 values of the two
  classes, met and not met), with the physician as the reference; each rater's rate of "met".
- **Intervals.** 95% percentile intervals from a bootstrap that resamples review clusters (1,000 resamples, fixed
  seed).
- **Levels.** Overall, per criterion family and per criterion; the difference in answer-level scores.
- **Code.** `bench/agreement.py`, written and tested on synthetic data before any grade existed. It will be
  extended for several graders without changing the statistics.

## 7. Which judge becomes primary

Of the judge of record and the second judge, the one with the higher macro-F1 over all paired decisions is reported
as primary in version 1.0. With several physicians the deciding value is the mean of the judge's macro-F1 over the
physicians. A tie to three decimals keeps the judge of record. The paired bootstrap interval of the difference is
reported, and both judges are reported in full whichever is primary.

## 8. Several physicians

- Each grades all 52 answers independently.
- Agreement between physicians is reported first, with the statistics of section 6.
- Each judge is compared with each physician.
- Secondary analysis: with two physicians, the decisions on which both agree; with three or more, the majority
  decision.

A comparison with one or two physicians is a pilot with wide intervals. With a single physician we expect a kappa
half-width of roughly 0.10 to 0.14.

## 9. The irrelevant-source penalty (p2)

In version 0.9 the judges disagree mostly on p2, and the analysis that leaves p2 out was chosen after that was
seen. For version 1.0 both analyses, with and without p2, are specified here in advance. Whether p2 should apply to
a source that an answer itself labels as indirect is a question for the rubric review; version 0.9 takes no
position on it.

## 10. What version 1.0 reports

- The rubric changes: counts of kept, edited and deleted criteria, c8 decisions, examples of substantive edits, and
  the empty-answer check repeated on v1.0.
- Every result re-scored under the v1.0 rubrics.
- The analyses of sections 6 to 9.
- The withheld material, released and checked against the hashes published with version 0.9.
- The judge and physician disagreements, read and classified. This part is exploratory.
- A reading of 20 disagreements between the first two judges, made by an AI assistant on 13 November 2026, before
  any physician grade existed. It concerns individual sampled answers, so version 0.9 states only that it exists and
  withholds it; its result is reported next to the physicians' grades.
