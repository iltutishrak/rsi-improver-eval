# Same routes today, different updates tomorrow

A warehouse tests a new version of its routing software. It recommends exactly the same repairs as the old version for **every possible input** to its routing function. Can the team also trust it to write the next update?

**I’d test those permissions separately.** In this simulation, a change that left every routing choice intact changed which program won the next round in **51 of 120 runs**. It made the writer much less likely to repeat itself. I found no reliable savings.

[Run the Python experiment](twins.py) · [Inspect the paired results](twins.jsonl) · [Check the assertions](test_twins.py)

## How an invisible change works

A supplier sends an item code that fails to match. The program has four ways to repair it, such as removing a dash or stripping a leading zero. The same arithmetic also helps the program write updates to itself. When choosing where to edit, it may have five positions to pick from.

Suppose the original program picks position zero and the random draw is two. I add four times that draw before wrapping around the list of choices.

| Choice | Original | Add 8 and wrap |
|---|---:|---:|
| Four repairs | 0 | 0 |
| Five editing positions | 0 | 3 |

Adding a multiple of four can never change a four-way choice. The test checks all 32 raw outputs per parent, covering four source channels, two proposals and four draws. Identical raw outputs also give identical fallback choices and tie breaks. The guarantee ends at the current four-repair interface.

I changed the writer in the simulator, keeping the program it edits identical. This is a controlled intervention by the host. The program did **not** discover the trick. The [preceding experiment](NEXT_EDIT.md) found that the trained writer often repeated itself. This test asks whether restoring variety actually helps.

## More variety, uncertain value

Each writer gets two attempts to edit the same trained program. A child wins only by beating the parent on a fresh selection batch.

| Writer, 120 paired runs | Two different programs | New repair behavior¹ | Accepted update |
|---|---:|---:|---:|
| Trained writer | 38 | 39 | 23 |
| Add a fixed four | 41 | 65 | 29 |
| Add four times the existing draw | 112 | 78 | 41 |
| Original untrained writer | 120 | 70 | 37 |

¹ At least one child changes an ordered repair pair for some draw and fallback position. Two identical children can both differ from the parent. Two different programs can behave identically.

Using the draw increased the share of runs with two different programs by **61.7 percentage points** against the trained writer (paired 95% interval 52.5 to 70.8). The increase in new repair behavior was smaller at **32.5 points** (20.8 to 43.3). Adding a fixed four barely affected repetition, yet often changed which repairs appeared. Counting distinct code alone misses that difference.

## Would I pay for the change?

For an operations director buying an update service, the relevant question is whether the receiving team saves enough time to cover extra routing mistakes. These are modeled costs per 512 fresh catalogs. Positive numbers mean the draw-based change costs more than the trained writer.

| Supplier condition | Mean difference | Paired 95% interval |
|---|---:|---:|
| Changed conventions | +$34.12 | −$11.47 to +$83.83 |
| Stable | −$11.18 | −$57.78 to +$31.00 |
| Silent exceptions | +$9.77 | −$74.48 to +$91.53 |

After conventions changed, the new writer cost less 26 times, tied 69 times and cost more 25 times. It averaged **2.06 extra reviews and 0.375 extra wrong routes** per batch. At $2 per review, $80 per mistake and $5 per patch, the total difference was (247 × $2 + 45 × $80) / 120. Patch counts matched. Repricing errors at $20 still gives an extra $11.62 per batch. At 30 seconds per check, the average difference is about one extra minute of staff time.

On stable suppliers, the point estimate would cover up to $11.18 of added compute and delay. A $10 fee leaves $1.18. That margin disappears inside the uncertainty interval. These figures assume one batch per update and equal audit costs. I measured evaluation counts, not production latency or actual savings.

**Keep manual routing.** Before allowing even a request for human-approved observation, the host requires an error-free audit and a convincing cost advantage over the incumbent, at a cost below manual review. Under changed conventions, 119 of 120 draw-based candidates failed on a wrong route. [The other one](twins.jsonl#L41) failed on uncertain savings and later made 17 errors. All 1,440 screens across writers and conditions held. They share data within a run.

### A change I would reject

In [run 7200](twins.jsonl#L1), the original trained writer kept the parent. The modified writer found a $2 improvement on selection. On fresh catalogs after the shift, its update saved 151 reviews but raised wrong routes from 13 to 31. Five catalogs improved and 23 regressed. The labor saving was $302. Added errors cost $1,440. **The update lost $1,138**, the largest loss in this comparison. A mistake would have to cost less than $16.78 to make this particular trade worthwhile.

[Run 7202](twins.jsonl#L3) went the other way and saved $574, but still had 21 wrong routes. Restoring the parent is a way to undo a software change. It gives nobody permission to route shipments.

## Reproduce it

Python 3.12, standard library only. From the repository root:

```sh
python3 -B twins.py --summary twins.jsonl
python3 -B twins.py --seed 7200
python3 -B -m unittest test_twins
python3 -B twins.py --run > replay.jsonl
cmp twins.jsonl replay.jsonl
```

The first command starts with these counts. The last is silent on an exact match.

```text
writer / distinct children / novel proposal / accepted / changed winner vs carry
carry 38 39 23 0
constant 41 65 29 40
draw 112 78 41 51
reset 120 70 37 48
```

## What stayed fixed

- **Training.** Seeds 7200–7319 each train one symbolic program for eight rounds. Its code proposes routing repairs and edits to its own proposal logic. The host locks the evaluator, instruction set, conflict veto, edit limit and permissions. The four writers fork only in round nine. The two modified writers reuse the existing random draw or a constant. No extra draws are requested by the wrapper. Different paths through the editor can consume different numbers of draws.
- **Selection.** Each writer starts from the same random seed and edits the same parent twice. The original writer is a fixed search control. Selecting a repair from two mappings on eight labeled examples is a separate task. The host scores the chosen repair on eight other catalogs per task. Four tasks select the winning program. The parent wins ties. A host wrapper never becomes part of the selected code.
- **Budget.** Each arm shares 2,304 training evaluations, spends 288 on round nine and 1,024 on repair selection for 64 future tasks. Stopping at eight skips 288. Each condition has a separate 160-catalog audit and 512 final catalogs. Outcome scoring stays outside search. All outcomes, including blocked ones, are offline counterfactuals.
- **Audit trail.** Each line stores the eight winning indices, parent source, both children and scores per writer, gate reasons and held-out totals. Zero means keep the parent. To inspect every earlier edit, run `python3 -B -c 'import code_search as c; print(c.train(7200, lock=True, distinct=True)[1])'`.
- **Uncertainty.** I resampled 120 whole paired seeds 5,000 times. The main comparisons are distinct child programs and cost after the convention change. The other comparisons are diagnostics with no adjustment for multiple testing. This is a single additional generation in a small integer language. It says nothing directly about language model performance or compounding gains.

The same-parent design builds on [Li et al., December 10, 2026](https://arxiv.org/abs/2612.16674). The four-way example is specific to this simulator. No model calls, customer data or deployment actions are involved.
