# Should the editor stop early or undo a change?

[Run the experiment](stopping.py) · [Agent decisions](stopping_rules.json) · [60 paired records](stopping-results.jsonl) · [Tests](test_stopping.py)

A supplier can change what a leading zero means without telling the warehouse. Yesterday's improvement can route today's stock to returns. I tested two decisions separately. When should we stop spending time on more fixes? When should we throw away the second pass and restore the first?

## Start with one bad rollback

```sh
python3 stopping.py --seed 61049
python3 stopping.py
python3 stopping.py --recompute
python3 -m unittest
```

Use Python 3.12, standard library only. The first command regenerates one run. The second summarizes the saved records. The third regenerates all 60 runs locally and fails on a mismatch. No model or network access is needed.

For seed **61049**, look at `shadow.stable`. The three numbers are **−1, 22, 0**. Round eight made one fewer mistake than round four, cost $22 more and introduced no new mistakes in individual catalogs. The extra cost alone triggered rollback.

The restored rule passed a separate 160-catalog audit with zero mistakes. On the next 400 catalogs it made **eight mistakes** and cost **$366 more** than keeping round eight. A cheap monitor can be wrong twice. It can favor the wrong checkpoint, then a small audit can miss the damage.

Now try **61005**, under `rotated`. Rolling back saved $554 and cut errors from 21 to 15. Three individual catalogs still got worse, and the audit caught nine wrong routes. The warehouse would keep manual review in both examples.

## How the agents chose

I gave two fresh Codex agents separate decisions and bounded choices. They chose their thresholds before the new results were generated. I then showed the operations agent the first 12 runs one round at a time, withholding future gains. The safety agent saw 18 comparisons from the first six seeds. Both agents' recorded responses matched their rules. Python applied those rules to the full study. These are 60 simulation runs, not 60 independent model conversations.

- **Stop early.** After each round from four to seven, stop if each of the last four accepted dollar gains was below $5. A rejected edit counts as zero. Four rounds cover every input channel once. This rule chooses a checkpoint using validation alone.
- **Roll back.** Finish eight rounds. Compare rounds four and eight on 160 new labeled catalogs reflecting the current supplier conditions. Revert to four if eight adds at least one wrong route, costs at least $1 more, or makes more mistakes in at least two individual catalogs. Otherwise retain eight. The cost trigger can override a safety gain, as in 61049.
- **Controls.** Keep round eight regardless of the monitor, or always stop at four. Both remain subject to the same independent release checks. The four-round control tests whether the additional monitoring buys anything.

This uses the [same eight-round preference editor](transfer.py) as the Codex and Claude comparison. It does not change model weights. The separate experiments in [recursive editing](RECURSION.md) and [self-written proposals](CODE_SEARCH.md) have different budgets and objectives.

## Design and cost

I retrained the editor with seeds 61001–61060. Each round ranks four candidate edits on 160 build catalogs and checks the best against the incumbent on 160 separate validation catalogs. The unchanged editor accepts a cheaper candidate only when total errors do not increase. I saved all checkpoint choices before scoring the audit and test sets.

The monitor uses its own selection seeds (9,000,000 plus the run seed). Audit and test keys use distinct prefixes. Each condition has 60 separate audits of 160 catalogs and 60 tests of 400 catalogs. The same underlying draws are reused across conditions so the comparisons stay paired. There are 863,886 scans per condition. A change in supplier conventions rotates channel reliability. Silent faults change destinations without a new warning.

One review costs $2, a misroute $80 and a catalog edit $5. These are hypothetical costs before infrastructure, labeling and incident response. Manual review assumes perfect accuracy. Results show what the frozen candidates would have done even after a hold. They are not realized savings.

## Results against fixed eight rounds

Savings are **mean dollars per 400-catalog batch**. Positive favors the alternative. Intervals resample 60 paired runs 5,000 times, holding the thresholds fixed. They describe this generator, not uncertainty across real suppliers or arbitrary agent prompts. Wins, ties and losses count batches by cost. Errors are totals across 24,000 catalogs in each condition.

| Condition | Rule | Savings [95% interval] | W / T / L | Errors |
|---|---|---:|---:|---:|
| Stable | Eight | $0 | — | 360 |
| | Four | −$118.73 [−190.20, −46.10] | 12 / 12 / 36 | 531 |
| | Stop early | −$29.00 [−71.93, 8.93] | 2 / 52 / 6 | 398 |
| | Roll back | $7.10 [−33.10, 49.07] | 9 / 42 / 9 | 383 |
| Changed | Eight | $0 | — | 1,250 |
| | Four | $158.67 [79.73, 237.90] | 35 / 12 / 13 | 1,193 |
| | Stop early | $20.20 [0.93, 45.53] | 5 / 52 / 3 | 1,247 |
| | Roll back | $158.53 [94.20, 227.57] | 31 / 22 / 7 | 1,183 |
| Silent | Eight | $0 | — | 5,113 |
| | Four | −$77.40 [−182.57, 25.30] | 21 / 12 / 27 | 5,253 |
| | Stop early | −$3.67 [−53.17, 41.70] | 4 / 52 / 4 | 5,132 |
| | Roll back | −$87.13 [−191.20, 12.43] | 20 / 13 / 27 | 5,259 |

**Search budget.** Early stopping would have skipped 18 of 480 rounds, or 3.75%. I replayed prefixes of full runs so the eight-round control was always available. Those avoided rounds are potential work saved, not measured runtime. Each round costs 960 catalog evaluations. On stable data, each skipped round would need to save about $97 in search costs to offset the additional $1,740 in total routing cost.

**Cost of evidence.** Rollback ran all eight rounds plus 320 evaluations of 160 additional catalogs. It reverted 18 times on stable suppliers, 38 after a convention change and 47 under silent faults. After a change, its $158.53 advantage over eight rounds disappears if the extra evidence costs about $0.99 per labeled catalog for a single batch. Stopping at four already costs about the same and avoids the monitor, but makes ten more errors across 60 changed batches. A supplier's condition is not known in advance.

**Safety.** Rollback improved the changed-condition total by 67 wrong routes while making 122 individual catalogs worse than eight rounds. The external audit held 55 of 60 rollback candidates on stable data and all 120 in the other conditions. Of the five stable candidates eligible for human approval to observe predictions, four made errors on test. No candidate can approve itself or write to production.

**Decision.** Keep the eight-round rule as the stable research baseline. Test four rounds alongside rollback when there is independent evidence of a change. If labels cannot be trusted, escalate to a person. Next I would test a rule that refuses a cost-only rollback when it increases errors. That hypothesis arose from these results and needs new data.
