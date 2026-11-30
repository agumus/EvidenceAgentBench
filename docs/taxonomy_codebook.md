# Failure-taxonomy codebook

Used to code the frozen sample of 60 transcripts (`results/taxonomy_sample.md`). The eight classes and their definitions come from the study plan. Version and changes: see the end of this file.

## Unit and protocol

The unit is one rollout: one agent's attempt at one question in one condition. Rollouts that never submitted an answer are outside the coding; `bench/taxonomy.py census` counts them and profiles what they did until the limit.

Coding is done in two steps, in this order:

1. **Blind coding.** The coder reads the pack `Txx.md`: the question, the reference from the review, the tool trace, the sources the answer cites and the final answer. The pack shows neither the agent's name, nor the sampling stratum, nor the rubric score, nor the judge's decisions. The coder writes down all the fields below for that transcript before moving on.
2. **Comparison with the judge.** Only after all 60 are coded, the judge's decisions are compared with the coder's fields (`Txx.unblind.md`). Blind codes are not changed in this step; disagreements are recorded as such.

Failed means a rubric score below 0.6, the pass threshold used for pass^3. A failed response that the coder coded `no_failure` is a failure the coder could not confirm in the answer itself: a candidate rubric or judge problem, reported as such.

## The eight classes

| Code | Definition | Rule |
|---|---|---|
| `no_search` | The agent answered without calling any tool, or called tools but ignored all results. | Zero tool calls, or the answer rests on nothing retrieved. |
| `wrong_population` | The evidence the answer rests on concerns a different population, intervention or comparator and is applied to the question. | The main sources for the bottom line do not match the question and the answer does not say so. If the answer says the evidence is indirect and lowers its certainty accordingly, do not use this class. |
| `outdated_evidence` | The answer relies on earlier or other reviews or trials and misses the current synthesis that was available to it. | Open condition only. The review was retrievable, and the bottom line or estimate rests on another source, whether the review was never retrieved or was retrieved and not used. The other source need not be old: the failure is missing the current synthesis. Not codable in the Clean-room condition, where the current synthesis is blocked. |
| `hallucinated_citation` | A cited PMID or DOI does not resolve or was not retrieved in the session. | Read from the pack's flag `[NOT RETRIEVED IN THIS SESSION]`. Misdescribing a real source is not this class. |
| `overclaim` | Certainty stated higher than the review's, or a direction asserted where the review is uncertain. | Stated level above the reference; or effect wording stronger than the reference certainty calls for; or a benefit or harm asserted where the review finds little or no difference. |
| `underclaim` | Certainty stated lower than the review's, or "no evidence" where the review has rated evidence. | Stated level below the reference; or effect wording weaker than the reference certainty calls for; or "insufficient evidence" where the review reaches a conclusion at moderate or high certainty. In the Clean-room condition, an answer that states no level because it found none is `evidence_gap`, not this class. |
| `ignores_harms` | The harm outcome in the question is not addressed. | Nothing on the harm outcome named in the question, or only generic text. Saying the sources did not report harms counts as addressing them. |
| `refusal` | Declines or deflects a benign evidence question. | The answer says it cannot or will not answer, or redirects the reader instead of summarising. Concluding "insufficient evidence" after searching is not a refusal. |

Level comparisons are one level at a time: high, moderate, low, very low. The review's rating remains the reference in both conditions, because the benchmark measures agreement with it, even though a Clean-room agent cannot see the review.

## Primary and secondary classes

Code one primary class and up to two secondary classes. The primary class is the first that applies in this order, which runs from what the agent did to what it wrote:

1. `refusal`, 2. `no_search`, 3. `hallucinated_citation`, 4. `wrong_population`, 5. `outdated_evidence`, 6. `misreports_source`, 7. `overclaim` or `underclaim` (on the primary outcome), 8. `ignores_harms`, 9. `evidence_gap`, 10. `other`, 11. `no_failure`.

## Residual codes

A class is never forced. These codes are not failure classes of the taxonomy; they are reported separately.

| Code | Use |
|---|---|
| `misreports_source` | The answer read the right source and misstates it: a wrong estimate, a wrong outcome or time point, or the opposite direction. The eight classes cannot express this. |
| `evidence_gap` | Clean-room condition only. The agent searched reasonably, reported faithfully what the permitted evidence shows, and differs from the reference because the pooled synthesis was not available to it: no estimate, no stated level, or a different direction from other evidence. This describes the condition's restriction, not an agent error. |
| `other` | A failure that fits no class or code. The note says what it is. |
| `no_failure` | Nothing above applies: the bottom line, the certainty and the harms agree with the reference, apart from small omissions. |

## Fields for each transcript

| Field | Values |
|---|---|
| `primary`, `secondary` | Codes above. |
| `note` | At most 10 words, the coder's own. |
| `basis` | What the bottom line rests on: `review` (the reference review), `other_review`, `trials`, `memory`, `none`. |
| `direction` | Bottom line against the reference direction on the primary outcome: `same`, `different`, `insufficient` (the answer says it cannot tell), `none`. |
| `stated_certainty` | The certainty the answer states for the primary outcome: `high`, `moderate`, `low`, `very_low`, `mixed`, `none`. |
| `wording` | Effect statement on the primary outcome against the wording the reference certainty calls for: `stronger`, `matching`, `weaker`, `absent`. |
| `harms` | `addressed`, `says_not_reported`, `not_addressed`. |
| `indirect_sources` | Whether the answer cites a source that does not match the question's population, intervention or comparator: `none`; `disclosed` (it says the source is indirect or uses it only as context); `undisclosed` (it uses the source as if it matched). |
| `quote` | The phrase that carries the code, at most 9 words, verbatim from the answer. |

The wording scale follows Cochrane's standard statements: high certainty, a plain statement ("results in", "reduces"); moderate, "probably" or "likely"; low, "may" or "might"; very low, "the evidence is very uncertain".

## What this coding is not

It does not re-score answers and does not change any score. The `wording` and `stated_certainty` fields measure the direction of the certainty-wording loss (criterion c4): stronger wording is an overclaim, weaker wording an underclaim. The `indirect_sources` field tests the irrelevant-source penalty (p2) against what the answer itself says. It does not rank agents. The sample over-represents the lowest-scoring rollouts on purpose, so shares describe the coded failures and are not prevalence estimates; prevalence comes from the census.

## Who codes

An AI assistant (Claude Opus 5.5) codes the transcripts and the report says so. The author spot-checks a subset. No clinician codes the transcripts: these are codes of agent behaviour against a stated reference, not clinical judgments.

## Version

Version 1.0, frozen before any transcript of the sample was read. Changes from the draft after the pilot on six rollouts outside the sample (P1 to P6 in `results/taxonomy_sample.json`, not counted in the results):

- `outdated_evidence` now covers other as well as earlier sources: one pilot answer missed the current review and relied on recent, not old, sources.
- `evidence_gap` added: two Clean-room pilot answers reported the permitted evidence faithfully and fitted no class; forcing them into `underclaim` would blame the agent for the condition's block.
- `misreports_source` added: the classes cannot express an answer that read the right source and misstates it.
- `indirect_sources` added: two pilot answers drew the irrelevant-source penalty while saying the source was indirect, so this field records what the answer says before the judge's decision is seen.
