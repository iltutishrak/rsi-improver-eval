# What if the editor has to try two different fixes from round one?

**Fixed search still cost less when supplier conventions changed.** In 100 fresh simulations the editor with a locked score and two distinct proposals beat both full self-editing and fixed exhaustive search **29 times**. It averaged $57 less than full self-editing, an uncertain gain. It cost **$101 more than exhaustive search** per 512 catalogs. Each approach spent 3,328 evaluations.

The warehouse would save about 24 manual checks but make 1.85 more routing mistakes per batch versus exhaustive search. All 100 independent audits under changed conventions found at least one wrong route. **Keep people in charge of routing.**

[Run the experiment](distinct.py) · [Inspect the 100 paired runs](distinct-results.jsonl) · [Check the tests](test_distinct.py) · [Previous replay](LOCKED.md)

## What changed before the first round?

The previous experiment allowed duplicates during training. Its follow-up replay replaced duplicates only at test. Here the host enforces two different repair mappings **while choosing every generation**, during the audit and during future search.

For example, the editor might propose the same mapping twice. It prefers lowercase repair for scanners, dash removal for electronic feeds, space removal for spreadsheets and leading-zero repair for portals. The host keeps the first and shifts each preference to the next repair family for the second. The host shifts by one, two or three places according to task index, even when earlier tasks needed no replacement. The cycle restarts for each four-task training round, each audit and each test batch. This reuses the earlier replay rule.

The host [checks the pair](code_search.py#L59) before looking at either candidate's score. It keeps distinct proposals as written. A mapping differs if at least one of the four channel preferences changes. A conflict can still veto a preferred repair, so two different mappings can produce identical actions. Both attempts cost budget. The constraint applies to routing fixes. The two code edits competing to become the next editor can still coincide.

The generator can rewrite how it proposes routing fixes and edits its own future proposal code. The host locks the cost rule before round one for both task choices and succession. It rejects any changed evaluator before the first query. Wrong routes cost $80, manual checks $2 and applied fixes $5. The independent [safety gate](transfer.py#L195) holds any editor that makes a routing mistake on the separate 160-catalog audit.

## Same budget, fresh suppliers

I trained on stable suppliers for eight rounds with fresh seeds 1200–1299. I froze each winner, then rotated the supplier conventions so each channel inherited the next channel's pattern of reliable fixes. Each method could use labeled examples under the new convention to pick repairs. None could retrain its editor on the test outcomes. All methods faced the same 64 tasks and the same 512 future catalogs per seed.

**The table shows simulated cost per 512 catalogs.** Extra cost is the locked two-fix editor's cost minus the other method's cost. Negative values favor the locked editor. Wins, ties and losses also use its perspective.

| Method | Mean cost | Wrong routes | Extra cost with 95% interval | W / T / L |
|---|---:|---:|---:|---:|
| Locked, distinct from round one | $31,159 | 18.88 | Reference | — |
| Full self-editing | $31,216 | 20.06 | −$57 (−146 to +35) | 51 / 4 / 45 |
| Fixed exhaustive search | $31,058 | 17.03 | +$101 (+12 to +188) | 45 / 0 / 55 |
| Full self-editing, also distinct | $31,166 | 19.00 | −$7 (−82 to +67) | 41 / 17 / 42 |
| Locked, duplicates allowed | $31,235 | 20.31 | −$76 (−154 to +5) | 58 / 8 / 34 |
| Locked, distinct only at test | $31,194 | 19.24 | −$36 (−85 to +12) | 35 / 44 / 21 |
| Fixed writer with locked score and distinct fixes | $31,190 | 19.17 | −$32 (−105 to +36) | 49 / 7 / 44 |

**Does locking help once everyone gets two fixes?** The $57 gap against the original full editor shrank to $7 when full self-editing also received the distinctness rule. That comparison isolates the scoring restriction more closely. It still changes the allocation of edits because the locked editor spends every attempt on its proposal code.

**Does carrying the writer forward help?** With an identical locked score and the same distinctness requirement, a fixed writer always uses the original controller to generate changes to an evolving candidate. The locked recursive editor saved $32 on average against it. The interval includes a loss of $36. The data leave the value of recursive control uncertain.

**Why did exhaustive search win on average?** Over 51,200 shifted catalogs the locked editor made 1,888 wrong routes versus 1,703. Its 2,357 fewer human checks saved $4,714. The 185 extra wrong routes cost $14,800. Both applied exactly 51,162 fixes. The net disadvantage was $10,086 across 100 runs. At $2 per check the break-even penalty for a wrong route is about $25.48.

## Did the writer learn to offer alternatives?

The host enforced different inputs to the evaluator. The writer itself still commonly repeated a fix. I evaluated the final generator on all four possible random draws, before any intervention, and replayed the proposal draws for the 6,400 test tasks without requesting any labels.

| Writer | Repeated on every possible draw | Identical raw proposals |
|---|---:|---:|
| Locked from round one, distinct required | 77/100 | 5,064/6,400 |
| Locked, duplicates allowed | 80/100 | 5,286/6,400 |
| Full self-editing, distinct required | 53/100 | 3,465/6,400 |
| Fixed writer, locked and distinct | 58/100 | 4,165/6,400 |

**The host supplied 79% of second fixes** for the locked, distinct editor. Training rewarded the performance of the combined system. A writer could rely on the fallback without learning to produce alternatives. The host has no access to the supplier shift or outcome when making the replacement. The fallback itself supplies a search heuristic.

The earlier replay also provides a direct control. Within each fresh run I took the editor trained with locked scoring and duplicates allowed, then enforced distinctness only at test. The new training rule produced identical costs to that replay in 44 runs. Its $36 mean saving against replay remains uncertain.

## Did the effect generalize?

Mean extra cost of the locked, distinct editor in the two secondary scenarios, using the same trained programs.

| Scenario | vs full self-editing | vs exhaustive | Wrong-route audit holds |
|---|---:|---:|---:|
| Stable | +$216 | +$117 | 100/100 |
| Hidden exceptions | −$9 | −$31 | 100/100 |

The locked editor made fewer mistakes after rotation than full self-editing, yet made more on stable suppliers. Under hidden exceptions its small average cost advantage over exhaustive search had a paired interval from −$206 to +$150. No candidate cleared the independent gate. A human would have to authorize even an observation-only trial. The code routes no real shipments.

## Reproduce or inspect

Python 3.12, standard library, synthetic catalogs. The first two commands use the saved results. The last two regenerate all 100 runs.

```sh
python3 -B -m unittest
python3 -B distinct.py --summary distinct-results.jsonl
python3 -B distinct.py --jsonl > fresh.jsonl
cmp fresh.jsonl distinct-results.jsonl
```

- **Budget.** An evaluation scores one policy on one catalog. Each learned method spends 8 rounds × 3 candidates × 4 tasks × (2 proposals × 8 build catalogs + 8 selection catalogs) = 2,304 evaluations. At test it spends 64 × 2 × 8 = 1,024. Exhaustive search spends 64 × 4 × 13 = 3,328 trying all four cyclic channel mappings. The same budget buys five extra labeled examples per task for exhaustive search. Learned programs can also express noncyclic mappings. The budget matches queries. Unique examples and processor time can differ.
- **Separation.** The 512 future outcomes per scenario and the separate audit cannot influence selection. I screened the primary candidate against the original two-trial benchmark. The audit counts in this report refer to the locked, distinct editor only. Audit queries sit outside the search budget. I scored all arms offline even after a hold to avoid reporting only survivors.
- **Uncertainty.** Each interval uses 5,000 paired bootstrap resamples of whole seeds. The primary question concerns rotation against full self-editing and exhaustive search. Intervals are descriptive, with no multiple-comparison adjustment. Repeated synthetic draws measure variability inside this simulator. Other suppliers, prices and shift mechanisms could change the ranking.
- **Saved fields.** Each line contains one seed, its final programs, accepted changes and three scenarios. The keys in table order are `distinct`, `full`, `exhaustive`, `full_pair`, `locked`, `replay` and `fixed_pair`. The replay shares the earlier locked lineage. Each trial includes a decision for the primary candidate along with reviews, errors, patches and total cost for each method.
