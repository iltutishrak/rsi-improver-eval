# Would you let a routing rule write its own next update?

A warehouse has spent eight rounds tuning how it reads supplier item codes. Now it needs two ideas for the next update. Should the latest program write them, or should the original writer take another turn?

**The original writer found a new way to propose repairs in 60 of 100 runs. The trained writer did so in 33.** Both edited the exact same program in each run. The extra variety produced more accepted changes, but no clear savings on fresh catalogs. Every independent audit found a wrong route. Keep shipments under manual review.

[Run the experiment](next_edit.py) · [Inspect 100 paired runs](next-edit.jsonl) · [Check the tests](test_next_edit.py)

## A change I would roll back

In [run 4836](next-edit.jsonl#L37), the trained writer replaced the first input of the routing program with a constant. Its second edit cut the selection cost from $2,034 to $1,938. Both proposals from the original writer tied the parent, so it kept the old code.

After supplier conventions changed, the accepted edit saved 21 manual checks on 512 fresh catalogs. It cleared errors in five catalogs and introduced errors in thirteen others. Wrong routes rose from 11 to 19. At $2 per check and $80 per mistake, the edit saved $42 in labor and added $640 in mistakes. **The $96 improvement on selection became a $598 loss on a different, larger batch.** Even the unchanged parent made errors. Rolling the code back would still leave routing with people.

## Where did the search narrow?

| Round nine, 100 paired runs | Trained writer | Original writer |
|---|---:|---:|
| Wrote the same child program twice | 63 | 0 |
| Offered at least one new proposal behavior | 33 | 60 |
| Offered two different new behaviors | 11 | 27 |
| Beat the parent on selection | 12 | 32 |

There are two kinds of proposal here. A **writer** proposes two child programs. Each **program** proposes two ways to handle supplier IDs, such as changing case for scanner inputs or removing dashes from electronic feeds. The host replaces identical routing proposals with a second choice. It does nothing when the writer repeats a child program.

To check whether an edit matters, I enumerated all four random inputs and all three positions in the host's fallback cycle. I compared the ordered pair of mappings after the fallback for each of those 12 combinations. An edit counts as new if any pair differs from the parent's. For example, adding four to every preference changes the code but gives exactly the same answer modulo four. Even a new pair can lead to the same shipment decision after selection or a conflict veto. This check says nothing about the child's ability to write a tenth generation.

The difference in runs with a new behavior was **−27 percentage points** for the trained writer (paired 95% interval −38 to −16). I examined diversity after seeing the acceptance gap. It is an exploratory diagnostic. Fewer choices could also protect a good incumbent against noisy selection.

## What would a receiving manager pay for one more round?

Each number below is a modeled mean per 512 future catalogs. Negative cost differences favor the trained writer. The interval compares the two writers on the same runs.

| Supplier data | Stop at eight | Trained writer | Original writer | Difference (95% interval) |
|---|---:|---:|---:|---:|
| Changed conventions | $31,157.95 | $31,136.71 | $31,181.45 | −$44.74 (−94.88 to +5.64) |
| Stable conventions | $31,196.13 | $31,186.51 | $31,178.79 | +$7.72 (−23.64 to +39.14) |
| Silent exceptions | $38,991.23 | $38,958.05 | $38,972.21 | −$14.16 (−87.92 to +69.24) |

On changed conventions, carrying the writer beat resetting it 21 times, tied 67 times and lost 12 times. Compared with stopping at eight, carrying saved a modeled **$21.24** per batch (95% interval from a $5.50 loss to a $50.20 saving). That caps what an operations director could spend on an extra round at the point estimate, assuming one batch of use and no change in audit costs.

- The extra round saved 2.62 checks out of 13,562.70 and 0.20 wrong routes on average. At 30 seconds per check, that frees about 79 seconds of staff time. It does not establish faster delivery.
- With an assumed $10 cost for extra compute and delay, net savings are $11.24. If mistakes cost $20 instead of $80, net savings fall to −$0.76. The break-even penalty is $23.80. This reprices the same decisions. Compute latency and labor rates are assumptions or unknowns.
- Keep the manual process. The trained writer still averaged 18.23 wrong routes after the change. All 100 runs of each writer failed the independent screen in each condition, including runs that kept the parent. No claimed savings are realized.

## Reproduce it

Python 3.12, standard library. From the repository root:

```sh
python3 -B next_edit.py --summary next-edit.jsonl
python3 -B next_edit.py --seed 4836
python3 -B -m unittest test_next_edit
python3 -B next_edit.py --run > replay.jsonl
cmp next-edit.jsonl replay.jsonl
```

The first command prints 12 accepted changes for carry and 32 for reset. The second shows both sets of child programs and the outcomes above. A matching replay prints nothing from `cmp`. The saved rows include all eight earlier winner indices (0 keeps the parent, 1 or 2 selects a child). To inspect their programs, scores and remaining budgets:

```sh
python3 -B -c 'import code_search as c; print(c.train(4836, lock=True, distinct=True)[1])'
```

## What the comparison isolates

1. **Train once per seed.** Seeds 4800–4899 each produce one parent through eight rounds on stable synthetic suppliers. The program can change the arithmetic that proposes routing fixes and writes future edits. The host fixes the [instruction set](editor_vm.py), costs, conflict veto, fallback and permissions. This is an offline symbolic simulation. No language model chose edits in this run.
2. **Fork only the writer.** In round nine the parent edits itself in one arm. In the other, the initial writer edits that same trained parent. Each starts the random stream at the same seed. Different edits can consume different numbers of draws. Each compares the parent and two children on the same four fresh stable tasks. Each task has eight labeled examples to choose a mapping and eight separate catalogs to score it. Lowest cost wins. The parent wins ties.
3. **Freeze before the audit.** Each condition gets a separate 160-catalog [audit](transfer.py#L195) against its own unchanged parent. A single wrong route blocks the candidate. A pass could only request human approval to observe. The simulated gate has no dispatch capability. The offline test scores even the held policies to expose failures.
4. **Measure transfer.** Each condition uses 64 new tasks with eight labeled examples and eight future catalogs per task. The changed condition rotates channel conventions. The hidden condition adds silent exceptions. Each catalog has at most one automated repair family with at most one wrong route. Fixes and regressions count catalogs moving between zero and one errors. They miss swaps between two wrong destinations and can include deferrals to a person.
5. **Count the budget.** The common eight rounds cost 2,304 policy-catalog evaluations. Round nine adds 3 × 4 × (2 × 8 + 8) = 288. Both writers then spend 1,024 on task selection. Stopping at eight saves 288. The separate audit and final outcome scoring never feed back into search. Each patch costs $5 and patch counts match within a condition.
6. **Resample whole runs.** Intervals use 5,000 paired bootstrap draws over 100 seeds. The conditions share seeds. They are dependent comparisons without a multiple-testing adjustment. This tests one more edit in a small language under a specific host. It cannot establish a general advantage for recursive improvement.

The same-start comparison draws on [Li et al., December 10, 2026](https://arxiv.org/abs/2612.16674). The warehouse task and prices are fictional. For a different question, see [what happens when the host supplies the second repair](FALLBACK.md) or [what happens when the writer stays fixed for all eight rounds](DISTINCT.md).
