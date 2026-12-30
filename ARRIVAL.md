# Can a worse reference make an update look safe?

A supplier changes which items go to stock and which go to returns. The scanner still sees the same IDs. The only way to learn about the change is to check where the items actually belong.

I gave a warehouse supervisor 160 catalog checks. Should all of them use the last delivery, or should some wait for the next one? Moving 16 checks caught a problem in all 30 cases where a simple rule had qualified for observation. **It also created one new pass.**

[Code](arrival.py) · [200 paired runs](arrival.jsonl) · [Tests](test_arrival.py)

## The rule that passed by standing still

Run this from the repository root with Python 3.12. No packages or model keys are needed.

```sh
python3 arrival.py --seed 12462
```

Look under `results.channel.audits`. This rule uses the source of the item code to choose a repair. For example, it removes an extra dash in an electronic order. A conflict sends the catalog to a person.

| Checks from the new delivery | Rule cost | Reference cost | Wrong routes, rule / reference | Decision |
|---:|---:|---:|---:|---|
| 0 | $9,383 | $9,618 | 0 / 5 | Hold |
| 16 | $9,383 | $10,018 | 0 / 10 | Ask to observe |
| 32 | $9,863 | $10,178 | 6 / 12 | Hold |

The original screen required zero wrong routes and convincing savings. With 16 new checks, the reference made five more mistakes. At $80 each that raised its cost by $400. The proposed rule had **identical results on every audit catalog**. The lower end of its estimated savings interval rose from −$97 to +$184. That was enough to clear the screen.

On 512 separate catalogs the rule would have made one mistake under the old convention and **116 with the silent change**. Neither outcome was available during the audit. No shipment moved.

## What changed for the self-editing program?

The example above is a hand-coded control. I also compared two programs that compete to write better routing code. Each starts with the same program, gets eight rounds and spends 2,304 training evaluations. The recursive version lets the winning program write the next edits. The fixed writer keeps the original editing logic while the routing code evolves.

| Program | Old audit passes | Passes with 16 new checks | Mean errors on 512 catalogs, old → changed |
|---|---:|---:|---:|
| Recursive writer | 1 | 0 | 18.02 → 117.50 |
| Fixed writer | 0 | 0 | 18.06 → 117.23 |
| Hand-coded channel rule | 30 | 1 | 1.01 → 101.36 |

One recursive candidate passed the old audit. In [run 12375](arrival.jsonl#L76), 16 new labels revealed four mistakes. Its future errors rose from 6 to 118. With so few passes there is little evidence for estimating the benefit of moving checks for the trained programs.

The recursive writer cost $5.15 more per stable batch than the fixed writer on average (paired 95% interval −$46.22 to +$56.69). After the change the difference was +$30.35 (−$77.67 to +$139.30). I found no reliable benefit from rewriting the editor. The simpler rule has an advantage by design. It knows which repair the simulator usually favors and can abstain when that repair conflicts. It uses no search budget.

## Let new evidence stop a trial

I tested a second rule after seeing run 12462. Use the first 144 catalogs to decide whether the candidate is worth observing. Use the last 16 only to veto that decision if the candidate makes a mistake. Worsening reference performance on the last 16 cannot turn a hold into a pass.

For the channel rule this split allowed 33 observation requests when all labels came from the old convention and zero when the last 16 came from the new one. The original screen allowed 30 and one respectively. The revised check blocked [run 12462](arrival.jsonl#L163). It also qualified more runs on the old data. It changes the economic comparison from 160 observations to 144. This is an exploratory safeguard, designed and tested on the same runs.

**Where it fails.** If the supplier changes after the last check, every audit sees the old labels. All 30 original channel passes would still make errors on the changed test. Even without a shift, 22 of the 30 made at least one error on the stable test. A clean sample cannot certify a zero-error route.

## What would I fund?

I would pay for independent destination checks before buying more search. A receiving supervisor should keep routing items manually. A pass only lets the supervisor consider comparing predictions against actual destinations in the background. A wrong destination ends that comparison. Discard the update and stay on manual review. Rolling back the code cannot restore an old supplier convention.

**Modeled costs per 512 catalogs.** Perfect manual review at $2 per scan costs $36,851.53 on average. The channel rule leaves 75.4% of scans for people. It would save $6,472 on stable suppliers but cost about $1,556 extra after the change. The recursive program leaves 73.6% for people and costs about $2,238 extra after the change. These comparisons price all candidates, including blocked ones, at $5 per patch and $80 per wrong route. They exclude training and audit costs. No savings were realized.

**What is a timely label worth?** Suppose a wasted observation trial costs $500 in staff time and a supplier has a 10% chance of changing before the checks. Moving 16 labels cut the channel rule’s requests by 29 per 200 changed runs. Expected avoidable cost is 0.10 × 0.145 × $500 = $7.25 per audit. The break-even premium per moved label is about $0.45. At a 1% change rate it falls to about $0.045. This assumes unchanged behavior otherwise and no benefit from observing a failing trial. At two minutes per label on one workstation, waiting adds 32 minutes. A queue that cannot wait should stay manual.

## Check the design

```sh
python3 -B arrival.py --summary
python3 -B -m unittest test_arrival
python3 -B arrival.py --run > replay.jsonl
cmp arrival.jsonl replay.jsonl
```

The summary starts with `200 runs, 160 audit catalogs, 512 future catalogs per run`. Look for `channel shadow requests [30, 10, 1, 0]` for 0, 8, 16 and 32 checks moved. A matching replay prints nothing from `cmp`.

- **Frozen before audit.** I replayed training on seeds 12300–12499 from the [previous study](REINVEST.md). Its [first](reinvest-initial.jsonl) and [second](reinvest-replication.jsonl) trace files record each round under `bank` and `fixed`. The new script regenerates the programs without reading those files. It uses fresh audit and test keys. Each trained program compares two mappings on eight historical examples per task, costing 320 catalog evaluations during audit and 1,024 during test. Both programs keep the same evaluator, conflict checks, duplicate handling and budget. No audit or test label reaches the writer.
- **Same predictions.** The [simulator](transfer.py) generates two versions of each catalog. A silent change gives each repair family an independent 20% chance of a wrong destination for one item, which can overlap an existing error. Visible scans, warnings and IDs match exactly. I make each decision once and score it against both labels. Each audit uses 160 labels total. The last 0, 8, 16 or 32 use the changed convention. The old-only audit also represents the late-change case. Real supplier errors can cluster and defeat this sampling plan.
- **Independent decision.** The [original gate](transfer.py#L195) requires zero candidate errors, lower cost than both manual review and the starting program, and a positive lower bound on savings against that program. It resamples individual audit catalogs, which can understate uncertainty because eight catalogs share a mapping. I kept that rule unchanged to expose its behavior. The separate study intervals resample 200 paired seeds 5,000 times. The original channel pass rate fell by 14.5 percentage points (95% interval 9.5–20). For the recursive writer it fell by just 0.5 points (0–1.5). The windows overlap. These are exploratory comparisons.
- **Scope.** This is an offline symbolic simulation. No model calls or real shipments. [Li et al., December 27, 2026](https://arxiv.org/abs/2612.43788) study how much validation to allocate to a candidate under noisy scores. I kept the number of checks fixed and changed when the operator could verify destinations. This experiment does not evaluate their method.
