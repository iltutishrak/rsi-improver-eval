# Who supplied the second fix?

**Removing training saved $268 per 512 catalogs when suppliers kept their conventions. The same shortcut cost $140 extra when those conventions changed.** Both methods saw eight labeled examples per task. The shortcut let the host supply every second choice. It used 69% fewer search evaluations.

**Keep routing with people.** In [run 2550](fallback-results.jsonl#L51) the trained editor passed the rotated audit with zero wrong routes. It then made 13 on fresh catalogs. The shortcut made 25. This was the only trained editor in 100 rotated runs eligible to request human permission for observation.

## What would the receiving manager buy?

A warehouse operations director can fund training or spend the same scoring budget comparing repairs directly. After a supplier change, trying all four cyclic mappings cost **$87 less** on average than training. It prevented an average of 1.57 errors at the price of 19.27 more checks, about ten staff minutes at 30 seconds each. At $2 per check the break-even error cost is $24.55. At $20, training instead saves about $7. At $80, the extra five labels per task can cost at most $0.27 each before the $87 disappears, assuming existing training data are free. Queue delay and compute time are unmeasured.

Modeled cost per 512 fictional catalogs after rotation, at $2 per review, $80 per wrong route and $5 per patch. The last column subtracts the trained editor's cost. Negative favors the alternative.

| Method | Mean cost | Wrong routes | Extra cost (95% interval) |
|---|---:|---:|---:|
| Trained | $31,205 | 18.81 | Reference |
| Channel rule, 8 examples | $31,345 | 21.64 | +$140 (+62 to +215) |
| Channel rule, 26 examples | $31,220 | 19.26 | +$16 (−55 to +86) |
| Initial program, 8 examples | $31,137 | 17.52 | −$68 (−151 to +17) |
| Four mappings, 13 examples | $31,118 | 17.24 | −$87 (−165 to −7) |

**Did self-editing help?** The trained program beat the eight-example channel rule after rotation in 62 runs with five ties. Just keeping the initial program also beat the trained editor in 55 runs. Its interval includes zero. Giving the channel rule 26 examples narrowed the average gap to $16. This experiment measures the value of the whole training procedure against specific shortcuts. The [fixed writer comparison](DISTINCT.md) more narrowly tests who writes the next change.

**Where does the decision reverse?** The eight-example channel rule avoided 5.83 mistakes on stable suppliers but needed 99.37 more reviews, almost 50 extra minutes. The rule saved $268 (95% interval $194 to $342). With hidden exceptions it saved $184 ($31 to $335) yet still averaged 112.79 wrong routes. Even a cheaper policy can fail the safety screen. Both screened methods failed every hidden-exception audit.

Intervals use 5,000 paired bootstrap samples of whole runs. They measure simulator variability across seeds. The three scenarios share seeds and the comparisons are exploratory. I made no adjustment for multiple comparisons. Each method uses the same prices and applies the same number of patches within a scenario.

[Code](fallback.py) · [100 paired runs](fallback-results.jsonl) · [Tests](test_fallback.py) · [Previous experiment](DISTINCT.md)

## What does one line replace?

The [previous editor](DISTINCT.md) offered the same mapping twice on 79% of tasks. The runner supplied a different second option whenever that happened. I wanted to know how much a receiving manager would lose by removing all eight rounds of training and deliberately asking the runner for help every time.

I chose `x` before this run. It returns the channel number for both attempts. The simulator favors this rule by construction on stable suppliers. I had already seen it work in an [earlier diagnostic](CODE_SEARCH.md#L92). This is a hand-coded prior. I did not extract each winner's favorite answer.

For example, the scanner prefers case repair, the electronic feed removes dashes, the spreadsheet removes spaces and the portal strips leading zeros. On task zero the [runner](code_search.py#L59) shifts all four choices forward once. That happens to match the rotated convention. On tasks one and two it shifts twice and three times, then repeats. Two mappings compete on labeled examples. Ties favor the first. A conflict can still force both to take the same action.

The trained editor starts with a cyclic pair chosen by a seeded draw. Its current program writes two challengers in each round and can change how the next round writes code. The host fixes the scoring rule, fallback, budget and veto. The untrained initial program tests what happens if we just turn training off without supplying the channel rule. All arms still select a mapping per task.

## How to check it

Python 3.12, standard library. From the repository root:

```sh
python3 -B -m unittest test_fallback
python3 -B fallback.py fallback-results.jsonl
python3 -B fallback.py --run > replay.jsonl
cmp fallback-results.jsonl replay.jsonl
```

Seeds 2500–2599 each train once on stable data. For the eight round decisions, 0 retains the parent and 1 or 2 selects a child. Run `python3 -B -c 'import code_search as c; print(c.train(2500, lock=True, distinct=True)[1])'` to inspect every program, score and remaining budget for the first run.

Each condition reuses the same random draws across methods. Each of 64 tasks has a shared prefix of labeled catalogs and eight separate future catalogs. The 512 future outcomes never select a mapping. The [audit](transfer.py#L195) uses another 160 catalogs. I scored held policies offline to count failures.

- Training costs 2,304 policy-catalog evaluations. Two choices on eight examples across 64 tasks add 1,024. The two untrained eight-example controls use only 1,024.
- Spending the entire 3,328 on two choices buys 26 examples per task. Trying all four cyclic mappings buys 13. Extra labeled data may be unavailable or expensive. Equal query counts can hide different data requirements.
- The trained and eight-example identity policies receive separate screens against the initial program outside the search budget. The other arms are cost diagnostics. A hold leaves routing with people. Only a person can approve observation after a pass. No system here can dispatch a shipment.
