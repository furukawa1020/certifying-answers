# Public audit checklists

The code in this directory computes the number of values an auditor needs to check at three reporting levels before opening the scores. The public list states a scope. A reader can compare that declared scope with the rule. Only an authorized reviewer can reconcile it with the underlying evidence. The code assumes authentic values and truthful reporting.

## Worked example

Use Python 3.12 with assertions enabled and the standard library. From this directory run

```sh
python tool/audit.py costs tool/policy.json
python tool/audit.py plan tool/policy.json --level source
python -B tool/check_example.py
```

The first two commands use only a public rule and its announced result. In the example A wins. For a single known table in tool/scores.json the value A1 alone suffices. To keep the public list invariant across all compatible tables the worst-case minima are 2 (ID, candidate), 3 (Group, source), 4 (Item, item). The Group list contains (A,X), (B,X), (B,Y). The second example in tool/alternate.json changes which B item is offered privately. Both score files are illustrative.

For a private replay use a clean directory for the output files. Never publish the offers or private scores in a real audit.

```sh
python tool/audit.py plan tool/policy.json --level source > public.json
python tool/audit.py offer tool/policy.json tool/scores.json --level source --out evidence.json
python tool/audit.py verify tool/policy.json public.json evidence.json --level source
```

The default mixed level names selected items and rejected sources. Keep the level fixed using only public inputs. The list covers an unordered set in a successful audit. It does not hide time, failures, retries, the auditor's knowledge or information already inferable from the result and the rule.

## Reproduction

Clone the whole repository to include the frozen score tables in the parent directory. Run from audits.

```sh
python -B replay_tables.py
python -B check_interface.py
python -B fields/counts.py
python -B order_test.py
python -B verify_ratio.py
```

- replay_tables.py prints the 15 cost and inference comparisons, including 12 with rejections. Local is the minimum for a stored table. ID, Group and Item are minimum worst-case budgets. The selected_checks column is shared by these three. The four larger batches use the same quota per batch. The code follows the first sufficient item at the smallest optimal cut. It also computes the minimum and maximum correct guesses across all equally cheap certificates. These are sensitivity ranges. No models or inference services are needed.
- check_interface.py checks seven main batches at three levels and performs separate omission and alteration tests on the mixed policy.
- fields/counts.py recalculates the central administrative and sports comparisons from derived counts. Childcare frequencies are from the latest eligible pair for each of 656 services and the 2026 Q3 snapshot. Hygiene data are local-authority totals. Athletics data are aggregates for each final. Source URLs and digests refer to the extracts used. Administrative files at those URLs can be replaced. The script does not download or reconstruct individual reports and cannot establish what reviewers actually consulted.
- order_test.py compares the public planner with direct minimization on small cases. verify_ratio.py independently tests the sharp bound and the two equality families.

## Sources and terms

The [root license](../LICENSE) covers original Python code. Data and derived records retain their own terms. The [original numerical inputs](https://github.com/furukawa1020/certifying-answers/tree/95dbab9b13be883023ce73495b4dff4e4de74197) are unchanged.

The dense group numbers in sections.json are derived from [ConditionalQA 1.0](https://github.com/haitian-sun/ConditionalQA/tree/77bd295952daf415548b3244db10880d3d55cfe0/v1_0) by Haitian Sun, William Cohen and Ruslan Salakhutdinov. They retain [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) and the authors' [request for NLP research use](https://github.com/haitian-sun/ConditionalQA#disclaimer). We removed duplicate lines, assigned lines to the preceding H1–H4 heading or preamble, and relabeled sections within each reply by first appearance. The numbers encode only the grouping needed in this replay. See the [main dataset notes](../README.md) and [SciFact attribution](../transfer/README.md).

Childcare data © Australian Children's Education and Care Quality Authority 2026, [source terms](https://www.acecqa.gov.au/copyright). Food hygiene data from the UK Food Standards Agency and participating local authorities, [source terms](https://ratings.food.gov.uk/terms-and-conditions). Athletics results from World Athletics and its data providers, who retain their rights. The files here are source references and derived counts for independent research. No endorsement by a data provider is implied.
