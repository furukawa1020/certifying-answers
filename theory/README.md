# Certificate checks and audit replay

Run from the repository root with Python 3.12 and assertions enabled. Both commands use the standard library, run offline and make no model calls.

```sh
python -B theory/check_all.py
python -B theory/audit.py
```

## Section 7.1 · Finite checks

The first command rebuilds the original finite cases with their original seeds. It compares the algorithms with exhaustive enumeration on each specified domain. These counts describe checks of the implementation. The proofs cover continuous intervals.

| Script | What the count measures | Expected result |
|---|---|---|
| [test_opt.py](test_opt.py) and [fixtures.py](fixtures.py) | Theorem 2 and the cost of separating the outputs. Count each quota separately. | 19,890 instances, 211,481 completions, 186,148 subsets and 39,780 price assignments |
| [check_interval.py](check_interval.py) | Theorem 5. Both endpoints and the least cost using the observed log, with unit and heterogeneous prices. | 3,599 sufficient logs × 2 price schedules = 7,198 checks |
| [check_min.py](check_min.py) | Theorem 6. Enumerate every extension of each sufficient log and check that Nearest also terminates with the correct minimum cost. | 26,891 + 78,998 log–table pairs, of which 56 + 2,738 need extra checks |
| [independent9.py](independent9.py) | Separate targeted test. Keep every nontrivial extension problem plus one zero-cost control per realized table. | 52,158 pairs, including 36,350 nontrivial cases. Of these, 26,968 need one more check, 8,572 need two and 810 need three. |
| [sharp10.py](sharp10.py) | Theorem 7. Joint's unit-price bound and attaining examples. | 106,146 cases and 5,834,706 subsets. The tight case with k = 20 and m = 3 costs 63 checks against one. |

[checks.py](checks.py) contains `interval` (Theorem 5), `cheapest` (Theorem 6), `nearest` (Appendix B), `finish` (First) and `largest` (Max). The offline function `cheapest` takes the full table and returns a minimum set of additional checks at unit prices. Nearest receives the current observations, selected replies and a callback for one new score at a time. It can spend more than the offline minimum.

[api.py](api.py) imports the same [online methods](../methods.py) and [certificate implementation](../optimal.py) used in the development replay. It also contains the secondary weighted sweep and the parallel scan used in the checks. The original numerical routines have been collected here with revised imports and summary checks.

## Appendix D · Table 6 and audit strategies

The second command replays the CE and LM development tables and four auxiliary CE folds, starting each audit with Joint's checks. At k = 108 on CE, Joint spends 244 checks and leaves the minimum between 236 and 239. Nearest checks line 77 of dev-254 and establishes 239. That extra line is absent from the final certificate.

| Settings | First | Max | Nearest | Best |
|---|---:|---:|---:|---:|
| Six tables at 40%, 60% and 80% coverage | 218 | 185 | 67 | 63 |
| The other six deciles below full coverage | 437 | 503 | 147 | 138 |

These are sums of *additional* checks over 18 and 36 settings. Nearest was designed after seeing First and hindsight costs on the 18 main settings. The remaining deciles reuse the same tables.

- [audit_grid.csv](audit_grid.csv) holds the archived per-setting counts. The script compares against all 54 rows. Full coverage is printed separately with the other Table 6 quotas.
- [ce_values.jsonl](ce_values.jsonl) holds 14,407 CE scores in 1,116 arrays. Index each array by the zero-based reply ordinal `i` in [the source folds](../extended/data/). Within the array use candidate order. The folds provide the original bases and caps. The CE threshold is 0.05 throughout these four folds. The 7B calibration analysis uses different scores.
- These numerical tables derive from [ConditionalQA 1.0](https://github.com/haitian-sun/ConditionalQA/tree/77bd295952daf415548b3244db10880d3d55cfe0/v1_0) by Haitian Sun, William Cohen and Ruslan Salakhutdinov. We added CE scores and aggregate audit counts and removed training identifiers and text. The tables are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). See [data attribution and transformations](../extended/README.md#attribution).
