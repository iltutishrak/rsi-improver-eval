# Can an editor improve how it improves itself?

**The editor changed its own search and scoring rules. Fixed search still won more often.** In a simulated warehouse, both approaches received 3,328 catalog evaluations per run. Across 30 stable runs, the recursive editor won 12 and lost 18 against exhaustive search. After a change in supplier conventions, it won 7 and lost 23.

**Decision for a warehouse operations director:** keep people in charge of routing. The editor could lower its own penalty for mistakes. It could never lower the independent audit standard. Wrong routes blocked all 90 audits.

## Watch the editor judge its own successor

Run with Python 3.12 from the repository root. Everything is synthetic and offline.

```sh
python3 recursive.py --seed 100 --runs 1 --trace
python3 recursive.py
python3 -B -m unittest
```

[Self-editing loop](recursive.py) · [Safety gate](transfer.py#L195) · [Recursion tests](test_recursive.py) · [Earlier experiment](README.md)

**Start at round 7 of seed 100.** By then the editor has changed its internal penalty for a wrong route from $80 to $20. It prefers its current policy, which made one error, over a challenger with zero errors. Its own scores are $1,768 and $1,780. Apply the external $80 price to the same results and the incumbent costs $1,828. The decision flips. This is a training failure a falling internal score can hide.

### Where the recursion happens

The same two functions run at both levels. A policy contains a proposal preference and an error price. At first it draws two distinct options uniformly and charges $80 for a mistake. It can learn to always include one favorite plus a random alternative and to value a mistake at $20, $40, $80, $160 or $320.

| Step | Fix a batch | Change the editor |
|---|---|---|
| Generate | Pick two routing rules out of four | Pick two operators out of four |
| Evaluate | Score the two rules on eight build catalogs | Score the parent and two children on four fresh tasks |
| Retain | Use the winner on eight separate catalogs | The winner proposes and judges the next generation |

A routing rule picks the first repair family for each input channel. Offset zero pairs scanners with case fixes, EDI with dashes, sheets with spaces and portals with zeros. Offsets 1–3 rotate those pairings. Fixed checks skip conflicting aliases and send unmatched scans to review. Each task includes all four channels and group sizes of 4–14.

The four self-edits change the generator, the evaluator, both, or draw a new pair. Each round starts from its current editor, with ties favoring the incumbent. The index used for a routing preference also indexes the mutation menu. This arbitrary coupling can favor a poor operator even when a routing preference works. The editor can change two parameters within 25 possible policies. The mutation code, available features and stopping rule are fixed. The experiment tests recursion in the policy controlling search. It cannot invent new algorithms.

Across 240 rounds the editor accepted 125 proposals. Replaying its original generator with the same draws changed the pair of proposed operators in 113 rounds. Rescoring the same three candidates at $80 changed the winner in 11. These are local comparisons along the observed path. The frozen-controller run below tests the effect over a whole trajectory.

### Did recursion earn its budget?

**Primary comparison.** For each of 30 seeds (100–129), train on stable suppliers for eight rounds. Freeze the resulting editor before evaluating 64 new tasks per scenario, each with eight unseen catalogs. Both trained methods pay for rejected proposals. Each gets 8 rounds × 3 editors × 4 tasks × (2 × 8 build + 8 selection) = 2,304 catalog evaluations, plus 64 × 2 × 8 = 1,024 for future search.

- **Fixed exhaustive** spends the same 3,328 evaluations directly on 64 tasks × 4 rules × 13 build catalogs. This gives it five more labeled catalogs per task. It sees the same first eight. This compares alternative uses of a fixed budget.
- **Frozen controller** tunes the same policy space with identical examples and counts. The initial generator and $80 evaluator always pick the next editor. The selected child can improve routing but cannot steer its own evolution. This isolates the value of handing over control.
- **Fixed random** uses the original two draws on eight catalogs with no training. **Generator only** and **evaluator only** revert one field after training. These diagnose the final policy. They do not retrain separate lineages.

The unit is one policy evaluated on one catalog. The simulator caches outcomes for all options. Only selected queries count toward the budget. It charges repeated queries in full. Each comparison has 512 additional held-out outcomes for reporting. The external audit runs separately. The budget measures access to evidence, with no claim of equal wall time, token use or hardware cost.

### Results for 512 catalogs per run

Mean extra cost of recursion in simulated dollars. Positive numbers favor the comparator. Parentheses show paired 95% bootstrap intervals.

| Supplier conditions | vs exhaustive | vs frozen controller |
|---|---:|---:|
| Stable | +71 (−85 to 230) | +77 (−28 to 190) |
| Rotated conventions | +181 (58 to 295) | +111 (9 to 224) |
| Hidden exceptions | +135 (−143 to 402) | +64 (−56 to 203) |

On stable suppliers the recursive editor averaged **18.23 wrong routes and 13,535 reviews** versus **17.03 and 13,548** for exhaustive search. Fewer reviews failed to offset the errors. Holding its final generator fixed and restoring the original $80 evaluator saved $33 per run on average (paired interval $10–$62). Restoring only the generator saved $9 (−$158 to $171). The scoring change deserves scrutiny.

The runner resamples whole paired seeds 5,000 times. It treats the three scenarios as paired stress tests. I explored seeds 24–33 before running 100–129. The intervals reflect this simulator and these training draws. No adjustment for multiple comparisons. A stable advantage for recursion remains unproven.

### Who controls safety?

The editor supplies two validated integers. The runner owns the catalogs, conflict veto, labels, budget, external $2 review / $80 error / $5 edit prices and [release decision](transfer.py#L195). It reconstructs the policy and scores routes on a separate 160-catalog audit per scenario before testing. Each scenario uses its own eight-catalog build samples at decision time. The editor stays frozen. No test or audit result goes back into evolution. All 90 screens returned **HOLD: wrong route**, including cases where the policy might appear cheaper. A clean screen could only request human approval to observe predictions. Manual review is the fallback.

This boundary relies on restricting edits to data in a trusted Python process. Allowing generated Python to execute in that process would break the assumption. The tests exercise invalid policies, forced alias conflicts, a veto from the external gate, budget parity and separation of training, audit and test IDs.
