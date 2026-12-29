# ConditionalQA training-split extension

## Scope of the plan

This directory specifies a four-fold experiment with a 7B line verifier for 1,116 binary questions in the training split of ConditionalQA 1.0. It is separate from the 135-question development replay in the parent directory. The larger experiment uses fixed tree-generated replies, and the 7B model checks candidate conditions. The source corpus is the same in both experiments.

The [dated analysis plan](Protocol_20261229.md) was frozen locally before this round of scoring. The original development results, prior cross-encoder comparisons and an earlier small training calibration were already known. The local timestamp and the original [input hashes](protocol.sha256) record the plan and the provenance of its inputs. They do not establish an independent timestamp. Some original paths in that manifest refer to non-distributed files.

The four numerical tables and their hashes accompany the release. The replay stops before calibration if any are absent or damaged.

## How to replay a complete release

Use Python 3.12 with the standard library and assertions enabled. Run these commands in this directory.

```sh
python -B replay.py --verify
python -B attachments.py
```

The first command checks the three main CSVs in `results/` byte for byte. The second checks the post hoc attachment comparison. To regenerate the main CSVs in a separate directory, run `python -B replay.py --out regenerated`. To select other locations, supply `--data DIR` and `--out DIR`. The replay checks table hashes, source separation, exact sample counts and valid numerical ranges first. It does not require model weights, text inputs or network access.

| Output | Rows excluding header | Meaning |
|---|---:|---|
| calibration.csv | 76 | Four calibration folds with 19 policy settings each |
| folds.csv | 304 | Four evaluation folds, 19 settings and four quotas |
| pooled.csv | 76 | Counts summed across four tasks at each setting and quota |

For evaluation fold *f*, the calibration fold is (*f* + 1) modulo 4. The other two folds supplied training data for that model. Quotas 112, 167, 223 and 279 apply **per fold**. The primary setting selects 223 per fold, or 892 total, using the screened policy with a calibration target of 90%. The target concerns required lines already in the calibration pool, before reply selection. It gives no lower bound for held-out sources. When screening changes the reply set, quality metrics refer to the newly selected replies.

All six targets are retained for three policies. The screened policy can zero small caps. The unscreened control fits its own cutoff. The same-threshold control uses the screened cutoff without zeroing. The nineteenth setting is a descriptive legacy comparison whose old threshold used training labels. Each strategy is checked against exhaustive scoring within its own policy. Counts of verification checks do not measure latency.

## Numerical release format

The intended data directory contains `fold0.json` through `fold3.json` and `tables.sha256`. A table holds one record per reply in that evaluation fold. The sizes below follow from the frozen inputs, before verifier scoring.

| Fold | Sources | Replies | Candidate pairs | Required lines | Required lines in pool |
|---|---:|---:|---:|---:|---:|
| 0 | 99 | 279 | 3,608 | 151 | 33 |
| 1 | 99 | 279 | 3,582 | 159 | 61 |
| 2 | 99 | 279 | 3,614 | 124 | 36 |
| 3 | 100 | 279 | 3,603 | 172 | 47 |
| Total | 397 | 1,116 | 14,407 | 606 | 177 |

- `i` is a zero-based global ordinal preserving the original tie order. `doc` is a local source-group number. The tables omit the original identifiers.
- `base` is the reply's initial priority. `correct` indicates whether its fixed binary answer is correct.
- `gold` lists zero-based positions of required lines in the fixed candidate order. `absent` counts additional required lines outside the pool. The reader uses negative local positions solely to count these misses.
- `bounds` gives legacy caps. `h` contains condition estimates for this reply's evaluation model. `h_cal` contains estimates for the model that uses this reply for calibration. `g` contains normalized 7B verification scores shared across the two views.
- The public replay omits original text, answer strings, prompts, identifiers, logits, token counts and timing metadata. It reproduces numerical decisions from stored probabilities and excludes token cost metrics. It cannot independently verify the original inference.

## Attribution

The numerical inputs derive from [ConditionalQA 1.0](https://github.com/haitian-sun/ConditionalQA/tree/77bd295952daf415548b3244db10880d3d55cfe0/v1_0) by Haitian Sun, William Cohen and Ruslan Salakhutdinov. See the [ACL 2022 paper](https://aclanthology.org/2022.acl-long.253/) and the [dataset page](https://haitian-sun.github.io/conditionalqa/). Derived numerical tables are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The original authors request [NLP research use](https://github.com/haitian-sun/ConditionalQA#disclaimer). Transformations include selecting single-answer binary training examples, grouping by source, replacing identifiers with ordinals, translating required lines into candidate positions and counts, and adding model predictions and answer correctness flags. The data license applies to the derived tables.

## Interpreting the 90% target

At the primary quota of 223 per fold, screening removed 5,168 of 14,407 potential checks. Repair took 9,239, Joint 7,428 and the unit-price minimum 7,384. Candidates included 137 of 448 required lines for these 892 replies. The cap retained 125 and the verifier cited 120. Only three replies matched exactly, with 5,596 extra citations in total. The descriptive `no_citations` field gives 425 exact matches after dropping all attachments on those same replies.

At the full quota all 1,116 replies were selected. Retrieval found 177 of the 606 required lines. The screened rule cited 155, or 87.6% of 177 and 25.6% of 606. It added 7,138 unannotated lines. Two of the four evaluation folds fell short of the 90% target. These decisions reproduce the verifier's errors.

## Post hoc attachment control

Run `python -B attachments.py` from this directory to check [attachments.csv](results/attachments.csv). The script reconstructs the same 223 replies per fold from the archived verifier scores and saved cutoffs. It then changes only the attachment decision. For each selected reply the first control attaches every line whose cap reaches the cutoff, the reference attaches the lines passing the final score test, and the last control attaches nothing. No scores are recomputed by a model. Precision is empty if the rule emits no citations. This descriptive comparison was requested after the primary analysis. It does not change the dated protocol or provide a verifier-free ranking procedure.
