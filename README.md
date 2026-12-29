For *The Price of Naming Evidence in Private Top-k Audits*, see [the worked example and reproduction instructions in `audits/`](audits/).

# Certifying Selected Answers and Their Conditional Citations

This research artifact covers 135 ConditionalQA development questions, 1,116 training questions evaluated on held-out sources, and a transfer test on 300 SciFact claims. It checks which replies are selected, which lines are attached, and how many verifier scores must be observed. The verifier scores and priorities are fixed. You can run all commands offline on a CPU with Python 3.12 and the standard library.

## What can a reader verify?

| Paper result | Evidence and command from this directory |
|---|---|
| Minimum of 277 for 108 LM replies, Section 7.3 | `python -B check.py` uses only the disclosed checks and the policy. |
| Exact algorithms and finite checks, Section 7.1 | [Enumeration guide](theory/README.md) and `python -B theory/check_all.py`. |
| Theorem 6, Nearest, Table 6 and Appendix D | [Audit code](theory/checks.py) and `python -B theory/audit.py`. |
| Tables 1 and 4, grouped requests, List and CAS-PG-T | [Comparison guide](comparisons/README.md) and `python -B comparisons/verify.py`. |
| Random, Table 1 and Appendix C | [800 individual trials](comparisons/seeds.csv) and [costs and ranges](comparisons/costs.csv). |
| Table 7 and Appendix D | [CPU records](comparisons/timings.json), verified arithmetically by the comparison script. |
| Table 3 and Appendix E | [Four training folds](extended/README.md) and [attachment control](extended/results/attachments.csv). |
| Section 7.5 and Section 8.2 | [SciFact replay](transfer/README.md). |

These are numerical replays of the published checks, with the original order and scores. They do not rerun retrieval, model fitting, decoding or hardware benchmarks. Full timing records here describe specific CPU runs. No GPU performance is inferred. The [earlier artifact](https://github.com/furukawa1020/certifying-answers/tree/5ad809017124e45cdf7544d98e9503d6596187fb) contains the original 35 files before the comparison and audit scripts were added.

## Quick start

From the directory containing this file, run the following with Python assertions enabled.

```sh
python -B check.py
python -B replay.py
python -B -m unittest -v
python -B comparisons/verify.py
python -B theory/audit.py
python -B theory/check_all.py
python -B extended/replay.py --verify
python -B extended/attachments.py
python -B transfer/replay.py
```

- `check.py` verifies the main certificate using only `policy.json`, `log.json` and `selected.json`. It uses rational arithmetic on the published decimals. It never opens the full scores.
- `replay.py` replays both pointwise verifiers at four quotas. Add `--all` for all 135 integer quotas at the original thresholds. The replay includes an exploratory half-threshold analysis for the 7B verifier.
- The tests delete each of the 277 observations in turn, check both constructed examples for Joint, verify the sensitivity results and compare the weighted minimum with a direct enumeration on small integer instances.

- [The source-fold replay](extended/README.md) reconstructs the calibration cutoffs and all outputs for the 14,407 new Qwen pairs. It compares the numerical results against three bundled CSV files.
- [The SciFact replay](transfer/README.md) tests the stopping rule with no fitted screening advantage. Every sentence has cap one. Joint observes 2,682 of 3,106 pairs, while its own log establishes a minimum of 2,469. Changing the order among tied caps changes the cost. All exact methods agree on the 240 selected claims and their attached sentences.

The two audit questions differ. After 244 CE checks the output is fixed, yet its minimum could be anywhere from 236 to 239 checks. Inspecting one more score establishes 239. That observation helps prove minimality even though the final certificate omits it.

## Main results

| Workload | Selected | Full | Repair | Joint | Price | Minimum |
|---|---:|---:|---:|---:|---:|---:|
| ConditionalQA, development, LM | 108 of 135 | 1,883 | 384 | 277 | 304 | 277 |
| ConditionalQA, source folds, screened 90% target | 892 of 1,116 | 14,407 | 9,239 | 7,428 | 7,454 | 7,384 |
| SciFact, all caps equal to one | 240 of 300 | 3,106 | 3,106 | 2,682 | 2,684 | 2,469 |

At the main LM quota Joint ties our CAS midpoint implementation. CAS-PG-T and the offline selection-first certificate cost 278 checks each. The saving relative to 384 is against Repair. On SciFact the 34-check difference from CAS midpoint is due to the order of tied caps.

Each cost is a count of isolated line or sentence checks. The two ConditionalQA tasks use different pools and reply generators. In the source-fold task, the screened rule cited 120 of 137 retrieved required lines but only 120 of 448 required lines overall. There were 5,596 extra citations and three exact matches. See the numerical controls in extended/results/pooled.csv. Reducing checks preserves the chosen rule's mistakes.

## What does the verifier add after selection?

This post hoc comparison holds the same 892 replies fixed. Selection still uses the saved verifier scores. The first row attaches every line whose cap meets the frozen threshold without using a verifier score to decide whether to attach it.

| Attachment rule | Attached | Required | Extra | Precision | Exact replies |
|---|---:|---:|---:|---:|---:|
| Attach all eligible lines | 7,297 | 125 | 7,172 | 1.71% | 0 |
| Filter with the 7B verifier | 5,716 | 120 | 5,596 | 2.10% | 3 |
| Attach nothing | 0 | 0 | 0 | Undefined | 425 |

The verifier retained 78.3% of eligible lines. It removed 1,576 extras and five required lines, raising precision by 0.39 percentage points. The comparison isolates the attachment step and gives no cost for selecting replies without the verifier. [Check the counts by fold](extended/results/attachments.csv) with `python -B extended/attachments.py`. No prompt, cutoff or candidate pool was changed.

## What 277 means

The 7B verifier has 1,883 candidate lines. At 108 selected replies, 272 checks are needed to decide citations. Five distinct rejected replies each need an exclusion check, because with no penalty each could displace a selected reply. These two sets of checks cannot overlap. The disclosed log attains the lower bound of 277 without using the other 1,606 scores. Under a different accounting rule, one request returns all isolated scores for a question. The same log establishes a minimum of 97 such requests.

| Model | Replies | Cap | Displaced | Repair | Joint | Price | Seq | Opt |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CE | 54 | 303 | 2 | 331 | 145 | 168 | 144 | 144 |
| CE | 81 | 303 | 0 | 330 | 202 | 208 | 194 | 194 |
| CE | 108 | 303 | 1 | 313 | 244 | 251 | 239 | 239 |
| CE | 135 | 303 | 0 | 303 | 303 | 303 | 303 | 303 |
| LM | 54 | 384 | 2 | 413 | 166 | 170 | 154 | 154 |
| LM | 81 | 384 | 1 | 403 | 212 | 225 | 198 | 198 |
| LM | 108 | 384 | 0 | 384 | 277 | 304 | 278 | 277 |
| LM | 135 | 384 | 0 | 384 | 384 | 384 | 384 | 384 |

CE is the MiniLM cross-encoder and LM is Qwen2.5-7B-Instruct Q4_K_M. Cap sets all scores with subthreshold caps to zero. Displaced counts replies that this rule replaces relative to full scoring. Repair extends Cap until membership is certified. Joint and Price are online strategies. Seq and Opt are offline minimum-cost benchmarks for selection followed by citations and for the two decisions together. Each check has unit price in the table.

## Where required lines disappear

All 135 questions together require 90 lines. Retrieval missed 59. At the original LM threshold, the cap barred 20 of the 31 retrieved lines, three more fell below threshold after scoring, and eight were cited. Halving the threshold made 14 of the 20 eligible and seven of those were cited. Total extra citations rose from 98 to 214.

At 108 selected replies, the corresponding recovery was nine eligible and two cited among 15 originally barred required lines. The number of Joint checks rose from 277 to 790. Selection is independent of the citation threshold in this policy. The alternative threshold was evaluated after the main experiment, with no refitting or additional inference. Exact agreement with the exhaustive verifier can preserve incorrect decisions.

## Files and scope

- `policy.json` has the main quota, LM threshold and ordered replies. Each has a public question ID, initial priority, caps and candidate document line numbers after deduplication.
- `log.json` gives triples of reply index, candidate position and observed score. Both indices start at zero. `selected.json` gives the expected reply IDs and citation sets.
- `scores.json` is in the same order. `lm` and `ce` are the final line scores. `ce_low` lists positions with CE threshold 0.01 instead of 0.05. `yes` lists positions where the LM preferred Yes before multiplying by the cap. `required` lists annotated document line numbers, including those outside the pool.
- `methods.py` implements the checking strategies. `optimal.py` computes certificates and tests sufficiency. The replay checks both decisions against exhaustive scoring for Repair, Joint and Price.
- This release is for numerical replay and verification. It contains no question text, answer text, prompts, weights or private training records. It does not run model inference, regenerate wall-clock measurements or evaluate answer wording.

## License

The [MIT License](LICENSE) applies to the original Python source code in this repository. Data files, derived annotations and numerical records retain the terms below and in the corresponding subdirectories. The MIT license does not extend to those materials, upstream datasets or models.

## Data provenance

The numerical tables at the root and in `extended/`, `comparisons/` and `theory/` derive from [ConditionalQA version 1.0](https://github.com/haitian-sun/ConditionalQA/tree/77bd295952daf415548b3244db10880d3d55cfe0/v1_0) by Haitian Sun, William Cohen and Ruslan Salakhutdinov. See [ConditionalQA, ACL 2022](https://aclanthology.org/2022.acl-long.253/) and the [dataset page](https://haitian-sun.github.io/conditionalqa/). The derived ConditionalQA data are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The authors request [NLP research use](https://github.com/haitian-sun/ConditionalQA#disclaimer). Changes include filtering to single-answer binary items in the development and training splits, deduplicating lines, converting condition annotations to line indices and adding model scores, token counts, correctness flags, candidate indices, seed summaries, audit counts and log entries. See [the transfer study](transfer/README.md) for separate attribution and licensing of SciFact and its derived annotations. No model files or source texts are included.
