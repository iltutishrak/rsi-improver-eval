# Should the editor keep writing fixes if we lock the score?

**No reliable win after supplier conventions changed.** The editor could rewrite the function that proposes repairs and the edits it would try next. I locked both levels of scoring before the first round. Across 60 paired runs it was cheaper than both full self-editing and fixed exhaustive search in **16 runs**. All 60 shifted audits blocked it for a wrong route.

The receiving team would save about 52 human checks per 512 catalogs versus fixed search, but pay for 3.03 more wrong routes. At $2 per check and $80 per wrong route that adds **$139 per batch**. The fixed rule also made mistakes. Keep manual review in place.

[Experiment](locked.py) · [Paired results and final programs](locked-results.jsonl) · [Tests](test_locked.py) · [Earlier code-writing study](CODE_SEARCH.md)

## What changed in training?

Previously I took a fully self-edited winner and restored its original evaluator **after** training. Any earlier scoring mistake could already have eliminated a promising writer. This time the editor never gets to change a price.

- The writer can generate new expressions for its own edits and for warehouse fixes in the [bounded interpreter](editor_vm.py). The runner consumes the target draw and restricts the edit to the proposal function. It rejects any changed scoring source before running a trial.
- Original prices govern both decisions. Pick the better of two candidate repairs, then choose which of three editors survives the round. The host charges $2 per review, $80 per wrong route and $5 per applied patch. Ties keep the first candidate, with the parent first during training.
- A winning generator writes the next two challengers. The independent conflict check, query meter, prices used for reporting, audit labels and [human approval gate](transfer.py#L195) stay with the host.

The locked run directs all edit attempts toward proposals. Full self-editing can spend attempts on either function. This changes which edits are available as well as who can change the score. The fixed-writer control below isolates the effect of carrying the writer forward within the same restricted grammar.

## Primary test: rotate the conventions

I used 60 new seeds (600–659) and trained on stable suppliers. For the primary test each channel inherits the next channel's pattern of reliable repairs. The editor gets eight labeled build catalogs from the changed setting per task. It chooses a policy before seeing the next eight catalogs. The editor's code stays frozen throughout testing. This measures transfer with fresh examples. It does not measure retraining after the shift.

Each run scores the same 64 tasks and 512 future catalogs for all methods. Below, **extra cost** means locked cost minus comparator cost. Wins, ties and losses are from the locked editor's perspective.

| Comparator | Mean cost | Wrong routes | Locked extra cost (95% interval) | W / T / L |
|---|---:|---:|---:|---:|
| Locked evaluator | $31,341 | 21.17 | — | — |
| Full self-editing | $31,259 | 19.80 | +$82 (−$25 to +$197) | 25 / 11 / 24 |
| Fixed exhaustive search | $31,202 | 18.13 | +$139 (+$36 to +$247) | 24 / 0 / 36 |
| Fixed writer, same proposal language | $31,218 | 19.62 | +$123 (+$1 to +$248) | 20 / 10 / 30 |
| Fixed writer, both functions editable | $31,280 | 20.52 | +$61 (−$48 to +$173) | 28 / 4 / 28 |
| Restore evaluator after training | $31,259 | 19.53 | +$82 (−$30 to +$205) | 24 / 11 / 25 |

**Full self-editing** lets each winning editor write and score its successors. **Fixed exhaustive** spends its entire budget searching the four cyclic supplier mappings. **Fixed writer** always uses the starting controller to propose and judge changes to an evolving candidate. Its proposal-only variant uses the same function space, scoring rule, task batches and budget as the locked editor. It tests whether the writer itself improved by taking over the next round. I added this stricter control during the replication.

The average cost disadvantage against full self-editing is uncertain. The interval against exhaustive search excludes zero. The fixed-writer result is close to zero at its lower bound and exploratory. I resampled complete paired seeds 5,000 times for each 95% interval. The comparisons share data and have no multiple-testing correction. All costs are simulated.

### Was the disadvantage specific to the change?

| Supplier scenario | Locked extra cost vs full | Locked extra cost vs exhaustive | Locked audit holds |
|---|---:|---:|---:|
| Stable | +$16 | −$32 | 59/60 |
| Conventions rotate | +$82 | +$139 | 60/60 |
| Hidden exceptions | −$20 | +$39 | 60/60 |

Compared with stable conditions, rotation worsened the locked editor's relative cost by $171 against exhaustive search (paired 95% interval −$1.50 to +$362.67). That interval just includes zero. We can distinguish losing on the rotated benchmark from proving that rotation itself caused the loss. All scenarios use the same training histories, volumes and draws. Hidden exceptions add unannounced faults to 20% of repair families.

## Why did a locked score still fail?

**The editor often spent both trials on the same fix.** The host accepted 167 replacements in 480 rounds. I ran each final proposer on every possible random draw. In 45 of 60 locked programs both proposed mappings were identical on all four draws. The corresponding count was 22 for full self-editing and 36 for the fixed writer with locked scoring. Both attempts cost budget. A perfect comparison rule has no alternative to choose when both proposals are identical.

**I tested that explanation after seeing the results.** In a separate replay I replaced a duplicate second proposal before either build score was visible. I cycled through the three nonzero family offsets by task index. The same two queries were charged, with no retraining. This saved $55 under rotation (95% interval −$26 to +$137) and cost $138 more with silent exceptions. The replay still cost $84 more than exhaustive search under rotation. Duplicate fixes alone cannot explain the result. This exploratory replay is scored offline and never enters the release decision.

**Seed 621 shows why the external gate matters.** Its stable audit found no wrong routes and allowed a human to consider observing predictions. Its subsequent 512 stable test catalogs contained one wrong route. On rotation, the same program made 30 wrong routes against 15 for exhaustive search. It saved 246 reviews but cost $708 more. Both shifted audits halted it. No locked editor qualified for a shadow trial across all three scenarios.

## Reproduce the comparison

Use Python 3.12 and the standard library. All catalogs are synthetic and local.

```sh
python3 -B -m unittest
python3 -B locked.py --seed 621 --runs 1 --trace
python3 -B locked.py
python3 -B locked.py --jsonl > replay.jsonl
cmp replay.jsonl locked-results.jsonl
```

**Budget per method per scenario.** Eight rounds × three candidates × four tasks × (two repairs × eight build catalogs + eight selection catalogs) = 2,304 evaluations. Add 64 × two × eight = 1,024 future search evaluations. Exhaustive search uses 64 × four × 13 = 3,328 evaluations directly. All methods share the first eight build catalogs. Exhaustive search receives five additional examples per task. Charging every trial, including rejected and repeated edits, equalizes policy-catalog evaluations. Elapsed time and unique labels can differ.

The 512 final outcomes are reporting only. A separate 160-catalog audit compares the locked editor with the initial two-trial rule. Its 320 build queries per policy and held-out labels cannot inform search. The host rejects any wrong route and requires lower cost than both manual review and the initial rule, plus a positive lower confidence bound against the initial rule. A pass can only request human approval for observation. The experiment has no deployment path.

**Reading the output.** The console and tables report locked cost minus comparator cost. Negative values favor locking. JSONL records include source for every final program, the number of accepted challengers, audit outcomes and cost components. The fields are `locked`, `recursive`, `exhaustive`, `fixed_writer`, `frozen`, `restore` and the exploratory `distinct` replay. The trace adds all eight locked rounds. I reran the original comparisons with the extra fixed-writer control and verified all shared results matched exactly.
