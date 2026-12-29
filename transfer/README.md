# SciFact transfer with unit caps

If any sentence might trigger a citation, how much work can selection still save? In this diagnostic the verifier assigns a contradiction probability to every claim–sentence pair. Joint skipped 424 of 3,106 checks (13.65%) and reproduced all 240 selected claim IDs and all their attached sentence IDs. The aggregate cost says nothing about whether those flags are reliable.

## Verify offline

Run from the package root with Python 3.12, assertions enabled, and the standard library. The two shared modules are `methods.py` and `optimal.py` in the parent directory. The replay uses no model, source text, or network.

```sh
python -B transfer/replay.py
python -B transfer/replay.py --transcript > transfer-transcript.json
```

The first command verifies the input digest and the entire report, checks that every method fixes the same selection and attachments as exhaustive scoring, and compares a SHA-256 digest of the regenerated transcript with the digest recorded in the full run. The optional second command writes that transcript. Its digest is `0b99e75315c25417113cee19b343050935ad31e274d199f1eb489ef0f92cd2aa` for UTF-8 with a final LF.

- Each line in `pairs.jsonl` contains six numbers in order, the claim ID, document ID, zero-based sentence index, membership in the union of annotated CONTRADICT rationales (0 or 1), token count including special tokens, and contradiction probability. We retained the exact stored probabilities and omitted logits and source text.
- The transcript indexes `pairs.jsonl` lines starting at zero. `checks` lists each method's observations in order. Opt is a hindsight set in sorted order. `output` lists the selected claim IDs and the corresponding citation indices. `joint_subcertificate` gives a minimum subset of the Joint log.
- `plan.md` and `frozen_utc.txt` preserve the local plan and timestamp. The study was not externally preregistered. `report.json` is the original numerical report. `scans.py` implements the CAS midpoint adaptation and row-wise comparison used here.

## Task

We used all 300 development claims from the original SciFact release and every sentence of their cited abstracts, ordered by numeric claim ID, numeric document ID, then sentence index. A duplicate cited document within one claim was counted once. There were 339 distinct claim–document pairs. The authors' supplied citations bypass retrieval. Training and development share 181 cited documents. No training scores or labels were used to fit this task.

We scored each sentence–claim pair once, sentence first, on a single CPU thread at batch size one. The verifier was [cross-encoder/nli-deberta-v3-small](https://huggingface.co/cross-encoder/nli-deberta-v3-small/tree/fa2804872c3b4bd748f38c0185cc85775361e735), using `onnx/model_quint8_avx2.onnx`, longest-first truncation to 384 tokens and class 0 after a binary64 softmax. All policies replay the same scores. We set each claim's initial priority and each cap to 1. Selection retains the 240 claims with the lowest maximum contradiction probability, with ties going to smaller claim IDs. An attached sentence flags potential contradiction at probability at least 0.5.

| Method | Checks | Input tokens | Both outputs match Full |
|---|---:|---:|---|
| Full, Cap, Repair, Row | 3,106 each | 167,088 each | Yes |
| Joint | 2,682 | 145,402 | Yes |
| Price | 2,684 | 145,024 | Yes |
| CAS midpoint | 2,716 | 147,602 | Yes |
| Opt | 2,469 | 134,252 | Yes |

The caps are tied. Joint checks larger sentence positions first and the CAS midpoint implementation checks smaller positions first. Their difference reflects this ordering. Opt minimizes checks. Its token count describes one such certificate. No latency benchmark is implied.

All 2,409 sentences on selected claims require checks because each cap permits a citation. Each of the 60 rejected claims needs a check because a completely unchecked claim could outrank the weakest selection. A sentence attaining its maximum is sufficient. The Joint log alone yields the same lower and upper bound of 2,469, so 213 checks could be removed from the completed log.

## Interpretation and credit

Among the 240 selected claims, 39 have annotated contradictions. The verifier cited 34 of 73 annotated sentences and 405 others. It missed at least one annotated sentence on 25 of those 39 claims and missed all on 18. Across all 300 claims the fixed verifier cited 83 of 131 annotated sentences plus 745 others. We flattened each claim's CONTRADICT rationales into a union, ignored SUPPORT labels and counted any citation outside that union as extra. Such extras need not all be false contradictions. This diagnostic measures exact replication on supplied documents. It does not evaluate the official SciFact task or establish that a claim is true.

The source is [SciFact](https://github.com/allenai/scifact), by David Wadden, Shanchuan Lin, Kyle Lo, Lucy Lu Wang, Madeleine van Zuylen, Arman Cohan and Hannaneh Hajishirzi, [Fact or Fiction? Verifying Scientific Claims](https://arxiv.org/abs/2004.14974), EMNLP 2020. The [source archive](https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz) had SHA-256 `11c621288d41ac144d29b13b0f8503b3820b7d6e8b1f6ff24dff335c196d76be`. Under the [upstream terms](https://github.com/allenai/scifact/blob/master/LICENSE.md), claims and annotations use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The derived annotation flags in this directory carry that same license. The source abstracts come from [Semantic Scholar S2ORC](https://github.com/allenai/s2orc) under [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/). The numerical table adds model scores and token counts.
