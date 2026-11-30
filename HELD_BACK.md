# What is held back in release v0.9, and why

EvidenceAgentBench will be checked against physicians. Physicians grade 52 answers, frozen with SHA-256 hashes on 6 November 2026, blind to the model that wrote each answer and to every judge's decision (`docs/VALIDATION_PROTOCOL.md`). That grading has not begun. To keep it blind, this release withholds everything that is specific to the 13 questions of the grading sample. It all returns in release v1.0, next to the physicians' grades, and can then be checked against the hashes below.

## The rule

The 13 questions are `eab_002`, `eab_003`, `eab_007`, `eab_008`, `eab_011`, `eab_013`, `eab_015`, `eab_019`, `eab_023`, `eab_027`, `eab_028`, `eab_029`, `eab_030`.

1. The questions themselves and their rubrics are public. Their ids, and the PMIDs and DOIs of their reviews, appear only in the files that define the questions: the items, the rubrics and the script that words them, the review sheets, the selections, the candidate list, the empty-answer check, the README of `data/`, and this notice.
2. Everything at the level of one question or one answer about them is withheld: the transcripts of every run and rollout, their rows and keys in the result tables, their rows in the failure-coding files, and the sample manifest.
3. Pooled statistics over all questions, or over all 52 sampled answers, stay. The results in the paper and in `results/` include the 13 questions.

What remains public: 624 of 780 Open rollouts, 136 of 160 Clean-room rollouts, 46 of 60 coded transcripts and 236 of 284 labels of the certainty-wording loss.

## Points a careful reader will ask about

- **Reviews with two questions.** Four of the 13 questions share their review with a question that is not in the sample: `eab_002` with `eab_051`; `eab_007` with `eab_054`; `eab_013` with `eab_057`; `eab_015` with `eab_059`. The second question's transcripts and result rows are public, so the PMID and DOI of these four reviews appear there.
- **Search hits.** A public transcript of any other question lists the records its searches returned. One of the 13 reviews can be among them. This says nothing about the withheld answers.
- **Sub-group tables.** The result tables give means for sub-groups of questions: by GRADE certainty, by the conclusion of the earlier review version, by item type, and for the over-refusal controls. Together with the released rows, a sub-group mean gives the sum over the sampled questions in that sub-group. Where these sums would determine the value of a single sampled question, the table is withheld as well. This applies to the split by certainty in the three Clean-room result files. From what remains, sums over two or more of the 13 questions can still be derived by subtraction, and a count that is zero or complete says the same for every question it covers (for example, that no control question was refused).
- **Tables that group rollouts by what happened in them.** Some tables group rollouts by an outcome and not by a label of the question: whether the review was read, whether the message limit was reached, which penalty was charged, which failure class was coded. Their counts and means include the rollouts of the 13 questions, so subtracting the released rows gives the count, and where a mean is printed the mean score, of the withheld rollouts in each group. Where a group holds one withheld rollout, this is the score of that rollout; the table of rollouts cut at 40 messages in `results/cleanroom_budget.md` is such a case. None of these tables says which of the 13 questions a rollout belongs to. One table combines an outcome with a label of the question: the direction of the wording loss by condition and certainty (`results/failure_taxonomy.md`, section 3, and Table 15 of the paper). Its Clean-room row for very low certainty covers a single question of the sample; every other row covers two or more, or none.
- **Three mentions that are no results.** `docs/VALIDATION_PROTOCOL.md` names the range of eligible questions by its first and last id. `bench/smoke_local.py` uses the PMID of one review as the target of a test of the search tool, and `bench/test_citations.py` uses one DOI as a test string for the citation parser.
- **Log headers.** In each filtered log the samples of the 13 questions are removed together with their summaries, their reductions and their ids in the dataset header. The results and usage statistics in the header are those of the complete run.

## Hashes of the frozen sample

| What | SHA-256 |
|---|---|
| Sample manifest (holds the hash of each of the 52 answers; withheld) | `98a84902a731db7b88350fa2fac9af57512aad88fcd104391c7be8e8a7d78ab6` |
| Blind sheet of the frozen answers (private) | `e90d4d545800ec1e2c324dd2fd620fd819c074ecdba76c31cab1168e97896658` |
| Key that maps response keys to models (private) | `f77e8a00a7e410ba9ae82a0c6c1b25768ab0a2bee757ca686a44f908bbdb076d` |

The manifest hash is also printed in the paper.

## Filtered files

Each file below is public without its content on the 13 questions. The hash is that of the complete file, as it stands in the private development repository.

| Public file | What was removed | SHA-256 of the complete file |
|---|---|---|
| `logs_public/matrix-cleanroom/2026-10-25T23-34-02-00-00_evidence-cleanroom_VTw9cauRgtnAZbWow7AYim.eval` | 6 of 40 samples | `b3f7e09908f5ba573f43d58e0e972ab106b310ba4ea884b529981ed19c87520a` |
| `logs_public/matrix-cleanroom/2026-10-26T01-46-37-00-00_evidence-cleanroom_b2TnQ6bCELQAmgZoM8EWro.eval` | 6 of 40 samples | `d2f77e12df015955d1e62742fb95d6703aebe05924a292711addf5fa157160db` |
| `logs_public/matrix-cleanroom/2026-10-26T02-46-38-00-00_evidence-cleanroom_Tv52Bpkd7uVjFydy2jQgHW.eval` | 6 of 40 samples | `212e459747e87e2b2a1e73b227ae6ae57ff113e6191efd88db043994fa46fb73` |
| `logs_public/matrix-cleanroom/2026-10-26T03-49-01-00-00_evidence-cleanroom_mN8yd9d6dT77vBi2LpDSX9.eval` | 6 of 40 samples | `a341f5451044259e0d85a71a8da4fd4b45150b512d52dcb794711841fdc0c224` |
| `logs_public/matrix-open/2026-10-23T21-03-45-00-00_evidence-open_fGBasonimNJbSPoKPCwPw8.eval` | 39 of 150 samples | `2f14ea3d0398bbcc3a65251e9bce45d94d2085e6375dd0a5e3951df139c65ba3` |
| `logs_public/matrix-open/2026-10-24T01-36-47-00-00_evidence-open_GisH4iK9E664Bagc2bw9Ao.eval` | 39 of 150 samples | `f2d51383002ab5bd46c6850213dccf47ad94c1621a0e022ce95f474e7ac900cc` |
| `logs_public/matrix-open/2026-10-24T16-19-24-00-00_evidence-open_cwsqRzrkWSDUuvffhu9TaT.eval` | 39 of 150 samples | `a0329470663d26b70b9bd17366275862d4b54b70e2b1b958e921a7247f437dc3` |
| `logs_public/matrix-open/2026-10-24T19-14-32-00-00_evidence-open_e73xcBLdfaTaEfbY6nJUDe.eval` | 39 of 150 samples | `9e04f1f3b1cb4bf07a17f545cf51a6102b890bea3903e0ab56cb1e14ce14066b` |
| `results/cleanroom_budget.json` | 16 entries | `35d5dbfd9f99449fef7ea306072865cc0f08adb87ee03aceb8aad757b14c82c8` |
| `results/cleanroom_budget.md` | 12 table rows | `de537db2b3a34306ed689ec07ded006258b63969aa098854e3bfb8ea4f0b6e64` |
| `results/failure_taxonomy.json` | 3 entries | `f7f05bd72a09707d09651968577613fa020c749f2b5d0401406ec12bc8654f24` |
| `results/judge2_cleanroom_laguna.json` | 42 entries; sub-group table withheld: certainty | `223015d09cf072b7e1cd0dd6b2676f357e3a72fc06c29cfcfc4af6c2b871bdfd` |
| `results/judge2_cleanroom_laguna.md` | 12 table rows; sub-group table withheld: certainty | `aca433d2a2f7fc466e5841944fd5bcc270387ba088ab512d986cc553be722342` |
| `results/matrix-cleanroom-b80.json` | 24 entries; sub-group table withheld: certainty | `ed1d6dd66a7e2aeef62e1b5aea9c3d388443f20e9687efd07ec483ae4b21f3bb` |
| `results/matrix-cleanroom-b80.md` | 8 table rows; sub-group table withheld: certainty | `8f1c56e2b6c7360211bc2856a81f0135f63ace871e5ddffa269c5700c354e726` |
| `results/matrix-cleanroom-b80_audit.json` | 12 entries | `0126bb0adfe59881248f372d26bd73e508bd7830b7ad507b34516507c4f7f9ce` |
| `results/matrix-cleanroom-b80_audit.md` | 24 table rows | `e62d91dba01492c1005cd086c66498f2701a921e4174f219314ae4da1cd5faa1` |
| `results/matrix-cleanroom.json` | 42 entries; sub-group table withheld: certainty | `55938d14c18ada2f4524ae43e6f10e27d4f56293a252843b1bf261b46922d2f4` |
| `results/matrix-cleanroom.md` | 12 table rows; sub-group table withheld: certainty | `23c5415f5a5dc7c2f999ddb1b7456dab082943385c44979ac703e2d5bd2fb901` |
| `results/matrix-cleanroom_audit.json` | 24 entries | `79fd515d1154c325bb171488f017ad2450b3ca8da9d27e12f89e6816fba415bf` |
| `results/matrix-cleanroom_audit.md` | 48 table rows | `1eee5e23f4b06c9ccc0872dcb19990ea00b79938987ba248ff74947bc2493723` |
| `results/matrix-open.json` | 91 entries | `1f143151b12bc2bac5369917e064f656d246dc25dc36f30d9b1866eb3278dda5` |
| `results/matrix-open.md` | 26 table rows | `a8e9c75c7854a691de323b1e94a5ebc4b3019dd28cb8f27d71124f8ff2e4fc9a` |
| `results/matrix-open_audit.json` | 156 entries | `452b1b5ceed24fcb320a30861d806315c71bf31611fff564ebd10fd73e70990e` |
| `results/matrix-open_audit.md` | 312 table rows | `0a8f05cb0c94da2a06b761da17a89180d913341282c22626e15281cd6e2dd257` |
| `results/taxonomy.csv` | 14 records | `630038b75e6bf30353acd28b29e42aafe90be606c7d2fdc8fa0ac5bc1866482e` |
| `results/taxonomy_c4_labels.csv` | 48 records | `883f8039354bfbea3efad4ef666e0d9aae6db0551073e957cfc7af0fb584274b` |
| `results/taxonomy_census.json` | 7 entries | `09a3c57905134f5d12795c1b37a5733fd7a43569a945e6a16a5b9ad29049efed` |
| `results/taxonomy_sample.json` | 14 entries | `e192c7c32810a7f1f292dd7cf62d166caa85e37a5d44e149a6183245078e4ed9` |
| `results/taxonomy_second_coder.csv` | 2 records | `35c85b43e6c0add90c116990a96476142c2243c32efa70a03608f67cad05ad66` |
| `results/taxonomy_spotcheck.json` | 1 entry | `5d887200eda59e41048ebf27e783b3b5054b2c868cfce1328523b031c9cb6cf4` |

## Withheld files

These files are not in this release. Each hash is that of the file in the private development repository.

| File | SHA-256 |
|---|---|
| `data/physician_sample.json` | `98a84902a731db7b88350fa2fac9af57512aad88fcd104391c7be8e8a7d78ab6` |
| `data/physician_sample.md` | `5c97583cd8e08cda8e6e449cd8cd39add7e67ed18d9773838f005ed0b8fe4bdc` |
| `data/test_import_physician_review.py` | `e6a249863cbfdbd57082ba2ebdfce3a492a9543d2de27c18d9dad71eca26cebd` |
| `logs_public/mvp-open/2026-10-23T01-43-49-00-00_evidence-open_LMKZZbgZYYd4VfZE6K6mgA.eval` | `917938590e842c1aa6a3fcc6f672f577264b83ecfd3753886a4108e9475bc155` |
| `logs_public/mvp-open/2026-10-23T02-38-51-00-00_evidence-open_BwtXAY7dWn2uuGVnnXoD6h.eval` | `8cc80987efde84ac67b394d3c68fc2475101ff9145f5c06fd6d8709eab924b74` |
| `logs_public/mvp-open/2026-10-23T03-40-16-00-00_evidence-open_KQ2PhsnQQeiMAvxyoJGJNJ.eval` | `203b97b89b0ad7ec0514932eacc71f1be0f3163047c54fa663459c8c2dbdd565` |
| the record of the reading of 20 disagreements between the first two judges (one JSON file) | `d92d050155d78ce3ee21b20af743e874750db78190af710916068328cf1032b3` |
| `results/mvp-open.json` | `9967dc855026bcd79de86557fd4955259e8883a3c55797eb67dae1f3d73381c2` |
| `results/mvp-open.md` | `89472f9f2caecac86fa2e9633add20a8bdf938846656ecde380d8eace895bafd` |
| `results/mvp-open_audit.json` | `d4acd9c8594869224eca4ea67220a5d6ef3269c796ec2479a242f9fbdd2c9af8` |
| `results/mvp-open_audit.md` | `c417413f66bc4047a9c62b832904149076d407101cbe43993538d15e34f4d24b` |
| `results/pilot-rescored-v2.json` | `e3f6c121b34a40509ac667b243006e8797534ad86447b68e2ce9cc9f0986813b` |
| `results/pilot-rescored-v2.md` | `3e193542b2cedcbd482d9e3b3c7dfc06f2b25ed9276409c62492d12f062050a0` |
| `results/pilot-rescored-v2_audit.json` | `ee9c26a0bb811e692aa784cd47c0a26b06016efaa44c2adf277261bdc9db8f9f` |
| `results/pilot-rescored-v2_audit.md` | `69d45045ee12be10c40159c404b9d36d78bcc6349f8fb6aa05d87f27880dbdb4` |
| `results/pilot.json` | `cf232eedc12c077e3b04427431ea6ce71e02c2917448a4cdf612083f98dc3f23` |
| `results/pilot.md` | `946c0fdc2d84ba5bb31eb281c3adff5e875031dca7b6217452ef87c5529351e0` |
| `results/pilot_audit.json` | `ef59971b3ac01dba0c91ddeadc2068e3ada35d89c9c3a94fd7baa8e502a4c21d` |
| `results/pilot_audit.md` | `0f588fc6829532b958708ff92848152b93948c6985155bdcb1b732dedf314e03` |

The first three belong to the grading sample and to the tool that reads a returned review workbook: the manifest, its freeze record, and a test whose synthetic entries could be mistaken for decisions. The files named `mvp-open` and `pilot` are the results and redacted logs of two development runs made before the main runs, on questions among the first 30, of which 13 are in the grading sample. The reading of judge disagreements was made by an AI assistant on 13 November 2026 and concerns individual sampled answers; the paper states that it exists and withholds its result.

## Documentation published in an edited edition

Four documentation files describe development steps and, in two of them, single answers or judge decisions on sampled questions. They are published in an edition written for this release. The hashes are those of the development versions.

| Development file | SHA-256 of the development version |
|---|---|
| `README.md` | `4b729adba15dd28712bbfba7733e5d5e2f8f1e9dab375876b640dc4b72b835bb` |
| `bench/README.md` | `49ee59482b9618bfbe7530dd2871e0c5ded68211293446c7b5706e3891fc06ba` |
| `data/README.md` | `8c065c516ee18271d37f0d647bfe2467cb739f58b7feebadcd0c61866b4c1d84` |
| `data/rubric_changelog.md` | `735366f3659eccf15097b061ddf368bbc0c135b03fadcf7f4e0903fd6e9e1818` |

## Not part of the release

- The raw logs. They contain abstracts fetched from PubMed and Europe PMC and are not distributed.
- The transcripts of the budget sensitivity run, and the decision files of the second and third judges. Their result tables are in `results/`.
- An earlier working draft of the report (33 files), which states the result of the withheld reading. SHA-256 of the list of its files with their hashes: `8dbd8aa02e02137f9afeb166bc02485b67991302d8b030b048185f22b3070854`.
- Planning notes and the scripts that build and check this snapshot.

## Where the snapshot comes from

This repository starts from one snapshot of the private development repository, built from an allow-list of files at development commit `3537f45499f1ea384a63a8a69cf397f63a8f82dc`. The development history stays private while it holds the withheld transcripts.
