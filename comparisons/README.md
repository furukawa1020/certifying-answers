# Development comparisons and timing records

From the repository root, use Python 3.12 with assertions enabled.

```sh
python -B comparisons/verify.py
```

This offline check uses the standard library. It reads the root policy and scores, reruns the decision algorithms and compares the results to the five archived CSVs below. You need no model weights or question text. It performs no new inference, calibration or timing runs.

## Checks and tokens

- [costs.csv](costs.csv) covers Table 1 and Appendix C. Each of the 96 rows gives both checks and unpadded input tokens, including cached prefixes. Price, Seq and Opt plan separately for each cost unit, so their two columns can represent different sets of checks. The matched column counts replies with both the same ID and the same citation set as Full. Only Cap can disagree.
- [seeds.csv](seeds.csv) gives every Random result for both engines, the four quotas and seeds 0 through 99. The corresponding Random rows of costs.csv give the unrounded mean, minimum and maximum of each cost. Python's Random(seed).shuffle permutes the pairs in reply-major order. Random stops at the first prefix fixing selection, then checks the outstanding potential citations of the selected replies. At 135 replies the selection prefix is empty.
- [baselines.py](baselines.py) implements Row, Out, Random and two local adaptations of [Certified Adaptive Selection](https://arxiv.org/abs/2610.14996). CAS midpoint follows a half-cap prediction. CAS-PG-T shares observations by candidate position across replies. It adjusts the midpoint by the residual sum at that position divided by one plus its observation count, clipping the result to the allowed interval. These predictions only affect which line to check. The verifier uses all observed scores when certifying the result. The checker also tests that Joint and CAS midpoint use the same ordered pairs on these development data. Tied caps can break that equivalence on other inputs.

## One request per reply

- [grouped.csv](grouped.csv) compares the [grouped scan and minimum](grouped.py) for both pointwise engines at all 135 quotas. Grouped immediately uses every isolated score for a reply once requested. This is a different cost unit. At 108 selected LM replies, the 97 requests return 1,342 line scores.
- [list.csv](list.csv) compares the pointwise LM with the shared-context List model at four quotas. List places all candidates in the original order in a single prompt. Each subsequent Yes/No label depends on earlier decoded labels. The separate group counts use each function's own score table. Replacements are counted once per dropped ID. At 108 replies, 105 IDs are shared, 40 of these have different citations and 65 match fully. Strict counts on common IDs compare to the human annotations.
- [quality.csv](quality.csv) holds the 14 rows of Table 4. The two initial controls select by confidence. The first-four policies restrict both priority and citations to the generator's input lines. Strict agreement requires a correct binary answer and exactly the annotated citation set.

[inputs.json](inputs.json) follows the reply and candidate order of the root policy. It gives per-line token counts for CE and LM, the prompt length and final capped scores for List, and four derived draft fields. These fields record binary correctness, confidence, input line numbers and initial citations. The numerical inputs derive from ConditionalQA 1.0 under the [root data terms](../README.md#data-provenance).

## CPU timings

[timings.json](timings.json) records the original runs. Appendix D describes an AMD EPYC 9V74 CPU with llama-cpp-python 0.3.38 and ONNX Runtime 1.32.0. The script checks Table 7 using the median of three CE trials at batch size one (lazy denotes Joint), one packed CE run and one LM run per schedule. The LM runs exclude tokenization. CE includes it. Packing uses a different worker layout. List ran separately with concurrent validation and logging. No GPU timings were collected.

The timing file also gives per-worker generation durations, the LM batch breakdown, and the matched-stream runs with early dispatch and a barrier. The approximate 1,650 and 958 seconds are sums of the longest generation stream and each verification time. These estimates exclude startup, retrieval and synchronization. The script verifies the arithmetic on observed times. It cannot infer hardware performance from a score table.

[packed.json](packed.json) contains the separately measured packed CE and LM scores in the original order. The checker compares the packed and single-pair outputs at 108 replies, then verifies the scan against its own packed reference at all four quotas. At 108 replies, the selected IDs agree but the citations change on three CE replies and two LM replies.
