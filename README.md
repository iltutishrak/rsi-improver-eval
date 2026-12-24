# Does a better editor make warehouse routing safer?

**Keep routing in human hands.** On 400 fictional supplier catalogs, a learned editor cut wrong routes from 15 to 11. It also introduced errors in five catalogs where the fixed rule made fewer mistakes. The extra review work cost more than the four avoided errors were worth.

I built this experiment to ask a narrower question about recursive self-improvement (RSI). When an editor changes how it chooses future fixes, does carrying those changes forward beat choosing each fix independently?

**The simpler approach tied in 7 of 10 runs.** Carrying changes forward won twice and lost once. The most effective intervention was a fixed conflict check. Removing it increased the learned editor's wrong routes from 11 to 64.

## Reproduce the decision

Run from the repository root with Python 3.12 and the standard library. All data are generated locally. There are no model calls or warehouse connections.

```sh
python3 transfer.py
python3 transfer.py --trace
python3 transfer.py --sweep
python3 transfer.py --error 200
python3 improver.py
python3 -m unittest
```

[Experiment](transfer.py) · [12 tests](test_transfer.py) · [Original two-edit example](improver.py)

The default run accepts rounds 1, 3, 4 and 7. Look for **HOLD: wrong route** in the first three audits. Only the artificial positive control qualifies for a human to consider a shadow trial. The trace prints each proposal's cost, the selection comparison and the resulting preferences. The sweep prints seed, carried and independent policies, then each one's savings against fixed. Positive values favor the challenger.

## What a warehouse operator would see

A receiving supervisor has one catalog correction available per supplier batch. The operator can handle lowercase, dashes, spaces or leading zeros. Any unhandled scans go to review. The fixed rule picks the largest group without a known conflicting alias. The learned editor can favor a smaller group based on how the data arrived.

Take **test-24-102**, a spreadsheet with 38 scans. There are no conflict warnings. The fixed rule handles 10 case changes correctly. The learned editor picks nine leading-zero scans and sends one to the wrong destination. One extra review plus one wrong route costs an extra **$82**. A dashboard showing only total errors hides that regression.

### What would the operations director pay?

Assume $2 per human review, $80 per wrong route and $5 per applied catalog change. Manual review is assumed accurate. These are illustrative operating costs for 14,384 scans, before engineering, monitoring or incident response overhead.

| Stable suppliers | Reviews | Wrong routes | Cost |
|---|---:|---:|---:|
| Review everything | 14,384 | 0 | $28,768 |
| Largest group, no conflict check | 10,470 | 122 | $32,700 |
| Fixed with conflict check | 10,552 | 15 | $24,299 |
| Independent edits | 10,695 | 13 | $24,425 |
| Carried edits | 10,747 | 11 | $24,369 |

Both fixed and carried apply 399 changes. The learned rule sends 74.7% of scans to people. At an assumed 30 seconds each, its 195 extra reviews consume 97.5 more staff minutes than fixed. Actual queue latency is unmeasured. The four avoided errors must cost **$97.50 each** to break even against fixed. At $200 each the advantage becomes $410. Repricing leaves training and the audit frozen.

## What improves, and what stays fixed?

[The editor](transfer.py) updates four preferences, one each for scanner, EDI, spreadsheet and portal. A preference determines which repair it proposes first on the next catalog. The search order across channels, edit menu, objective, conflict checks and release criteria stay fixed. This tests a bounded change to an improver. It cannot rewrite its search algorithm or grant itself authority.

1. **Build.** Each of eight rounds explores four possible preferences for one channel on 160 fresh catalogs. Lowest cost wins, with ties going to the first family.
2. **Select.** On another 160 fresh catalogs, accept only lower cost with no increase in total errors. The carried editor starts from its last accepted policy. The independent editor always starts from the volume rule and records the latest accepted edit for each channel. It combines those edits once at the end.
3. **Audit.** Freeze the editor. On 160 separate catalogs, require matching unique IDs and scan counts, zero candidate errors, lower cost than both manual and fixed, and a positive lower paired bootstrap bound against fixed. A pass permits a request for human approval to observe predictions only.
4. **Test.** Score all alternatives offline on 400 further catalogs even after a hold. The operations row always sends every scan to people. Discarding the proposed policy restores that behavior, including when the fixed comparator fails.

Each learned arm scores 32 proposals and 16 selection policies across 7,680 catalog evaluations. Each editor gets one family per test catalog, with a veto and fallback before applying it. The fixed heuristic needs no training. The wide-volume and positive controls are separate experiments.

**Why the tie?** Changing one channel cannot affect another channel's routes. Their costs cancel in paired comparisons. Carrying history can matter when revisiting a channel because the acceptance threshold changes. In round 7 the spreadsheet change passed by just $6 on the selection block. Across seeds 24–33, carried edits saved $142.20 per batch on average against fixed, compared with $163.20 for independent edits. The carried policy beat fixed six times. These ten runs are descriptive.

## When conventions change

Each channel has a different probability of a reliable repair for each family. A bad family has one wrong destination and a 90% chance of a visible warning. Standard groups contain 8–10 scans. Training and scoring use distinct catalog IDs. The three scenarios reuse the same test draws so comparisons stay paired.

| Scenario | Fixed → carried errors | Catalogs worse on errors | Savings vs fixed (95% interval) |
|---|---:|---:|---:|
| Stable | 15 → 11 | 5 | −$70 [−668, 518] |
| Channel conventions rotate | 21 → 15 | 4 | +$178 [−428, 758] |
| Silent exceptions | 93 → 89 | 29 | −$70 [−1,298, 1,220] |

Silent exceptions give each family a 20% chance of a fault even if previously reliable. The observable inputs stay identical. Both automated choices now cost more than full review. A stronger preference cannot reveal an invisible exception. The next evidence I would ask a supplier for is an independently verified destination sample before changing any route.

The intervals resample 400 paired whole catalogs 1,000 times with the fitted editor frozen. They omit training variability and common shocks across suppliers. A clean audit can miss rare errors. The screen assumes trusted labels and is a local function, with no security isolation or live deployment path.

**Controls.** With wider volumes (4–14), seed 24 accepts no preference changes. In a separate easy world where each channel has exactly one reliable family and no warnings, both editors learn the same mapping and cut 300 errors to zero. This checks that the experiment can detect a useful signal. I added the narrower volume range after seeing the wide-volume null result. These synthetic tests are exploratory.

## The original example

[Run the small example](improver.py) to see why fitting visible examples can mislead. Both editors pass 40/40 visible checks. One of four scored inputs per catalog repeats a visible example. Excluding those repeats leaves 60 new inputs across 20 catalogs per setting.

| Setting | Original | Memorize | Learned uppercase |
|---|---:|---:|---:|
| Standard, all 80 | 40 | 60 | 80 |
| Case matters, all 80 | 60 | 80 | 60 |
| Standard, new 60 | 40 | 40 | 60 |
| Case matters, new 60 | 60 | 60 | 40 |

For example, `yf` belongs in stock while `YF` goes to returns. A tie-breaker learned on eight earlier catalogs merges them. The larger experiment asks whether changing that kind of preference repeatedly earns its cost.

The distinction between fixing tasks and improving the editor, and the check for new errors elsewhere, draw on [Li et al., Better at Tasks, Better at Self-Improvement?](https://arxiv.org/abs/2612.16674). The warehouse simulation and cost assumptions are original.
