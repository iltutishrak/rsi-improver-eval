# Spend the spare evaluation budget or keep it?

A warehouse uses a small program to propose fixes for supplier item codes. The same program writes edits to itself. After a few rounds, it can end up writing the same fix twice. A warehouse operator has a choice. Finish the search sooner, let the program try again, or give the spare attempt to the original writer.

**I would keep the cheaper search and leave routing with people.** Reusing identical work cut the number of catalog evaluations by 37.6% without changing any of 1,600 update decisions. A spare attempt from the original writer looked valuable in the first 100 simulations. The next 100 left open the possibility that it actually cost more.

[Run the comparison](reinvest.py) · [Inspect the tests](test_reinvest.py) · [Initial runs](reinvest-initial.jsonl) · [Fresh runs](reinvest-replication.jsonl)

## Try one decision

Python 3.12, standard library only. From the repository root run

```sh
python3 reinvest.py --seed 12361
```

Look at the seventh round under `traces.reset`. The program has 288 catalog evaluations available. Its first three options use only 120. The original writer gets one more try for 96. Its proposal wins.

```text
scores  [2054, 2080, 2054, 1952]
chosen  3
used    216
```

**The extra edit saved $102 on the selection tasks. Its final program cost $690 more on new catalogs.** Both searches entered round seven with the same code. They took different paths into round eight, so the comparison includes the effect on the next update.

| Stable test, 512 catalogs | Stop spending | Extra try from original |
|---|---:|---:|
| Manual checks | 13,406 | 13,471 |
| Wrong routes | 16 | 23 |
| Modeled cost | $30,652 | $31,342 |

The extra attempt fixed seven errors and introduced 14. At $80 per wrong route and $2 per manual check, the difference is 7 × $80 + 65 × $2. Both versions needed 512 patches. Both failed an independent audit before the test. The test measures what would have happened if someone had ignored the hold.

## Why reusing the score is safe here

Each task has eight labeled examples for choosing between two proposed repair mappings and eight separate catalogs for scoring the winner. The host checks each mapping against the same examples. It spends 24 catalog evaluations per task (8 + 8 + 8). A tie favors the first mapping.

When two programs offer the **same ordered pair** for the same task, all three scores are deterministic. The host can reuse the final cost. It clears the cache at the next task. It keeps the actual winning program, because two programs that route identically today can [write different edits tomorrow](TWINS.md).

| Eight rounds per run | Mean catalog evaluations |
|---|---:|
| Score every candidate | 2,304 |
| Reuse only identical program text | 1,935.84 |
| Reuse identical ordered mappings within each task | 1,437 |

The text-only row counts distinct program strings per round at 96 evaluations each. The last row counts catalogs scored during search. I replayed all 200 searches without the cache and checked every child, score and choice. The average reduction was 867 evaluations. Sorting the pair would discard tie order. Sharing across tasks would mix different labels. A changing evaluator or a stochastic judge would also invalidate this shortcut.

## Who should write the extra edit?

The warehouse gets eight rounds. Each starts with the current program and two challengers. Four tasks cost at most 96 evaluations per candidate. If sharing leaves at least 96 of the 288 available, the host can fund one extra challenger. It charges the full 96 even if the extra edit repeats. Leftovers expire each round.

| Search | Extra attempts won / offered | Mean work |
|---|---:|---:|
| Keep the savings (`bank`) | 0 / 0 | 1,437 |
| Current writer gets another try (`self`) | 92 / 1,106 | 1,947 |
| Original writer gets the extra try (`reset`) | 202 / 1,107 | 1,965.60 |
| Original writer makes all edits, no extra try (`fixed`) | 0 / 0 | 1,591.44 |

In the first three searches, the winning code both proposes repairs and writes the next round’s edits. The extra writer never replaces the incumbent by default. It must win on cost. In fixed search only the repair program changes. The host sets the language, tie order, budget, scoring rule, conflict veto and audit. The programs cannot change the cache or decide how to spend spare evaluations.

**Equal ceilings, different spending.** Every arm gets the same tasks and 2,304 maximum catalog evaluations. The two extra writers receive the same random seed for a given round. Earlier wins change later opportunities, so their acceptance fractions describe different paths. Each seed runs all four policies. Audit and test costs are separate and identical across arms.

## Did the savings repeat?

I first ran seeds 12300–12399. After seeing the initial advantage, I repeated the same four policies on seeds 12400–12499. I kept the scoring and supplier distributions unchanged. Each row below compares the original writer’s extra try with keeping the savings. Negative cost differences favor trying again.

| Stable suppliers | Mean difference per 512 catalogs | Paired 95% interval |
|---|---:|---:|
| First 100 | −$73.32 | −$145.14 to −$2.62 |
| Next 100 | −$30.38 | −$91.96 to +$30.54 |
| Combined | −$51.85 | −$100.54 to −$5.69 |

In the combined runs the extra try cost less 68 times, tied 71 times and cost more 61 times. The median difference was zero. Giving the current writer another attempt instead added $24.55 on average (−$7.15 to +$56.31). Against fixed search, the original writer’s extra try saved $39.38 on average, with an interval from a $91.63 saving to a $14.12 loss. I found no clear advantage over that simpler alternative.

| Supplier conditions, 200 runs | Extra checks | Extra errors | Cost difference and 95% interval |
|---|---:|---:|---:|
| Stable | +3.075 | −0.725 | −$51.85 (−$100.54 to −$5.69) |
| ID conventions rotated | −7.94 | +0.15 | −$3.88 (−$52.02 to +$45.28) |
| Silent exceptions | +0.64 | −0.41 | −$31.52 (−$119.22 to +$56.72) |

Each interval resamples entire paired seeds 5,000 times. The three supplier conditions share underlying draws. The 512 catalogs within a run share learned rules. Neither is an independent replication. The pooled comparisons are exploratory, with multiple contrasts and no correction. The second block tests fresh draws from the same simulator.

## What should an operations director fund?

I would enable score reuse in offline experiments only while uncached replay stays identical. Any mismatch disables reuse and triggers a clean replay. I would require a positive lower bound on net savings on fresh runs and no increase in errors across supplier changes before spending the spare budget routinely. Neither condition held for the original writer’s extra try.

- **Labor.** On stable data the extra try sent 13,562.70 of 18,412.895 scans to people on average, about 73.7%. At 30 seconds per check the extra 3.075 checks take about 92 seconds per batch. The $2 review price already includes labor.
- **Compute.** Assume one search per batch and ignore common costs. The extra try consumed 528.6 more evaluations than keeping the savings. The pooled $51.85 benefit disappears above 9.81 cents per extra evaluation. At one cent each the estimate falls to $46.56. At ten cents it becomes a $1.01 loss.
- **Delay.** At a hypothetical 10 ms per serial evaluation, those extra calls add 5.29 seconds. At 100 ms they add 52.86 seconds. A 30-second delay allowance would rule out the second setting. Generation, cache overhead and parallelism are unpriced. I haven’t measured production latency or savings.
- **Safety.** A separate audit of 160 catalogs held all 2,400 candidates (200 seeds × 4 searches × 3 conditions). Even a pass would only let a person consider observing predictions. Under silent exceptions the extra try cost about $38,987 per batch, above the $36,826 cost of perfect manual review. Discard the candidate, restore the previous offline configuration and keep people routing items. No code here dispatches freight.

## Reproduce the result

```sh
python3 -B reinvest.py --summary
python3 -B -m unittest test_reinvest
python3 -B reinvest.py --run > replay.jsonl
cat reinvest-initial.jsonl reinvest-replication.jsonl | cmp - replay.jsonl
```

The summary starts with `initial 100` and ends with the pooled contrasts. A matching replay prints nothing from `cmp`. Each JSON line contains one seed, every edit, selection score, winner index (zero keeps the parent), charged work, gate and held-out outcome. Each search uses 320 mapping evaluations during audit and 1,024 on test per condition, plus 160 and 512 outcome evaluations respectively. The audit compares against the unedited program. The cost table compares against the eight-round search that keeps the savings. No audit or test outcome enters training.

This is a symbolic simulation. No language model generated edits. [OpenEvolve v0.4.2, December 25, 2026](https://github.com/algorithmicsuperintelligence/openevolve/releases/tag/v0.4.2) reports budget tracking and a pre-evaluation novelty check. Here I reuse scores only under exact task equivalence. [SearchEvo, December 9, 2026](https://arxiv.org/abs/2612.15230) separates the execution layers that can evolve from the evaluation layers that stay locked. This experiment uses a different task and tests neither system.
