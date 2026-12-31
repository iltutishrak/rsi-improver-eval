# When should a warehouse stop improving its routing rules?

A warehouse program edits its own routing rules. I wanted to know when to trust an update. In one simulation, a simple rule qualified for observation without changing a single prediction. **The program I compared it with got worse.**

I held the audit budget at 160 catalogs and moved 16 checks to the first delivery. That blocked all 30 cases that had passed the original audit for the simple rule. One new case passed. It would have misrouted 116 items in 512 fresh catalogs. I also found no clear cost advantage from letting the program rewrite its own editor.

[Walk through the failed comparison](ARRIVAL.md#the-rule-that-passed-by-standing-still) · [See the revised check](ARRIVAL.md#let-new-evidence-stop-a-trial) · [Inspect the runs](arrival.jsonl)

```sh
python3 arrival.py --seed 12462
```

## How would you choose the program that writes the next update?

I tried two ways to pick a writer for a second warehouse. One scored its own routing decisions. The other scored the fix it wrote for a clean copy of the starting program.

The methods picked different training rounds in **81 of 120 simulations**. On fresh attempts the second method won 26 times, tied 68 and lost 26. In one case a $324 advantage became a $214 loss when I changed only the random draw used to write edits.

[Replay the reversal](AUDITION.md#one-result-that-flipped) · [See the cost of the extra test](AUDITION.md#what-i-would-fund)

```sh
python3 -B audition.py --example
```

## Should the program spend its spare budget?

Sometimes two different edits produce the same choices. Should the team save the cost of scoring both or spend it on one more attempt?

**I cut scoring work by 37.6% without changing a single decision in 1,600 rounds.** Spending some of that budget on another edit looked promising in the first 100 simulations. The next 100 left the savings in doubt. All 2,400 audit decisions kept people in charge of routing.

[See how a $102 improvement became a $690 loss](REINVEST.md#try-one-decision) · [Check the replication](REINVEST.md#did-the-savings-repeat) · [Inspect the code](reinvest.py)

```sh
python3 reinvest.py --summary
```

## Can a warehouse reuse the program that writes updates?

I reset the routing code and kept only the trained writer. Across 100 paired simulations it repeated the same edit in 272 of 400 rounds. The original writer repeated itself twice. Neither showed a clear cost advantage.

[Read the experiment](TRANSPLANT.md) · [See how a clean audit missed 19 errors](TRANSPLANT.md#a-clean-audit-that-missed-19-errors) · [Inspect the paired runs](transplant.jsonl)

```sh
python3 transplant.py --seed 8821
```

## Does the writer matter?

[**Same routes today, different updates tomorrow.**](TWINS.md) I changed how the program writes its next update without changing a single current routing choice. A different program won in 51 of 120 simulations. It proposed two different edits in 112 runs, up from 38. I found no clear savings. [Follow the $2 improvement that lost $1,138.](TWINS.md#a-change-i-would-reject)

```sh
python3 twins.py --summary twins.jsonl
```

The [earlier 100-run comparison](NEXT_EDIT.md) explains why I tested repetition. The trained writer proposed a new repair behavior in 33 runs, compared with 60 for the original writer.

## When to stop or roll back

**Keep eight rounds as the baseline for stable suppliers. If their ID conventions change, compare the latest rule with an earlier one before trusting it.** Two Codex agents chose stopping and rollback rules. I tested them on 60 fresh runs of the same warehouse simulation, with 400 catalogs per test batch.

- **Stop early** after four consecutive rounds that each save less than $5 on validation. Count rejected edits as zero.
- **Roll back to round four** if round eight adds a wrong route, costs at least $1 more, or makes more mistakes in at least two individual catalogs. Compare both rules on 160 new labeled catalogs before testing.

The early stop rule would have skipped only 18 of 480 rounds. It cost $29 more per stable batch and added 38 wrong routes across the 60 runs. The rollback rule did better after conventions changed. It saved a modeled **$158.53 per batch** and prevented 67 wrong routes in total. Simply stopping at four rounds saved $158.67, with ten more mistakes than rollback.

| Supplier conditions | Rollbacks in 60 runs | Mean savings vs 8 rounds | Errors vs 8 rounds |
|---|---:|---:|---:|
| Stable | 18 | $7.10 | 23 more |
| Conventions changed | 38 | $158.53 | 67 fewer |
| Silent exceptions | 47 | −$87.13 | 146 more |

The changed-supplier savings interval was $94 to $228 per batch before monitoring costs. The estimates for stable and silent conditions were inconclusive. With silent exceptions, manual review cost less than rollback in 59 of 60 batches.

**Keep people in charge of routing.** A rollback can make things worse. In run 61049, the earlier rule looked $22 cheaper on the monitoring batch. It passed an independent audit, then sent eight shipments the wrong way on fresh data. Four of the five rollback candidates that passed the stable audit later made mistakes. A pass permits a request to observe predictions only.

[Read the decision rules, costs and safety results](STOPPING.md) · [Inspect the Codex decisions](stopping_rules.json) · [Run the experiment](stopping.py) · [Check all 60 runs](stopping-results.jsonl)

```sh
python3 stopping.py               # Summarize saved results
python3 stopping.py --seed 61049  # Reproduce the failed rollback
python3 stopping.py --recompute   # Verify every run offline
```

## What prompted the stopping test?

I asked two Codex agents to improve the way a warehouse handles inconsistent supplier IDs. One focused on cost. The other put wrong shipments first. They made the same eight choices as Claude's operations agent. A simple simulation found the same final rule in four rounds.

The useful question for a receiving supervisor is whether to trust the next change. In round seven, the simulator switched spreadsheet repairs from removing spaces to stripping leading zeros. That saved $6 on validation with no extra errors. On the stable test batch, it caused six more wrong routes and cost $486 extra. When suppliers changed conventions, the same change saved $344 and prevented five errors.

## What happens if the editor repeats itself on purpose?

I [removed training and let the runner supply every second choice](FALLBACK.md). A fixed rule saved a modeled **$268 per 512 catalogs** with stable suppliers and cost **$140 more** when their conventions changed. Both methods saw eight examples per task. Spending the training budget on four fixed choices saved $87 after the change. The only trained editor to pass the changed-supplier screen made [13 mistakes on fresh catalogs](fallback-results.jsonl#L51).

## Can the editor win if every round tests two different fixes?

I [required distinct routing proposals from the first training round](DISTINCT.md) and locked the evaluator. On 100 fresh runs after suppliers changed conventions, the editor beat both full self-editing and fixed exhaustive search 29 times. It cost $101 more than exhaustive search per 512 catalogs on average. The editor still proposed duplicates in 79% of tasks, so the host supplied most second choices. Wrong routes blocked all 100 changed-supplier audits.

[Run the comparison](distinct.py) · [Inspect the paired results](distinct-results.jsonl) · [Check the constraint](test_distinct.py)

## Can the editor beat fixed search if we lock the score?

I [locked the evaluator from the first round](LOCKED.md) and let the editor rewrite how it proposes repairs and future edits. After supplier conventions changed, it beat both full self-editing and fixed exhaustive search in 16 of 60 paired runs. With the same 3,328 evaluations it cost $139 more per 512 catalogs than exhaustive search on average. In 45 runs the editor always proposed the same repair twice. All 60 audits under changed conventions caught a wrong route.

[Run the comparison](locked.py) · [Inspect the paired results](locked-results.jsonl) · [Check the tests](test_locked.py)

## Codex, Claude and the simulation

In the original single run, each scenario uses the same 400 fictional catalogs with 14,384 scans. The table shows **wrong routes**. Each Codex agent completed both waves. Claude's column uses its previously recorded operations run. The earlier Claude quality run stopped after wave one and has no final score.

| Supplier data | Codex, each | Claude | Simulation, 8 rounds |
|---|---:|---:|---:|
| Stable | 5 | 5 | 11 |
| Conventions change | 20 | 20 | 15 |
| Silent exceptions | 81 | 81 | 89 |

**What the tie means.** The completed agents chose the same preferences for scanner, electronic supplier feed (EDI), spreadsheet and portal. The simulator's fourth checkpoint matched them exactly. Running that policy on the same data must give the same result. One run per role gives no evidence that either model is generally better or that buying model access beats a well-chosen stopping rule. I identified the fourth checkpoint after seeing the results.

## What would the operations director pay?

Assume $2 per human check, $80 per wrong route and $5 per catalog fix. Reviewing everything costs $28,768 if people make no mistakes. These are modeled batch costs. They exclude model access, integration, monitoring and incident response.

| Scenario | Agent rule | Simulation, 8 rounds | Saved vs manual |
|---|---:|---:|---:|
| Stable | $23,883 | $24,369 | $4,885 |
| Changed | $24,918 | $24,574 | $3,850 |
| Silent | $29,963 | $30,609 | −$1,195 |

**The practical alternative is a simple rule.** Fix the largest group of scans without a known conflict. On stable data that costs $24,299. The agents avoid ten mistakes but add 192 manual checks, or 96 minutes at 30 seconds each. An avoided mistake must be worth $38.40 to break even. At $80, the modeled gain for this batch is $416 before overhead. The paired 95% interval spans a $114 loss to a $1,002 gain.

**Where automation loses money.** With silent exceptions the agents beat the eight-round simulator by $646 and still cost $1,195 more than reviewing every scan. Comparing only automated systems would hide the cheaper option.

## Why the safety audit stopped deployment

- **Keep the conflict check independent.** Disabling it raises stable errors from 5 to 38. After supplier conventions change, they jump from 20 to 185.
- **Check proposals on fresh catalogs.** Both Codex agents suggested stripping leading zeros from EDI inputs. The proposal looked $126 cheaper on training data. Validation caught a new wrong route and a $118 increase. The validator kept the previous rule.
- **Require a separate audit.** The resulting policy still made 2, 6 and 36 wrong routes on separate 160-catalog audits for stable, changed and silent conditions. The threshold is zero. Agreement between agents grants no permission to deploy.

Both stable audit errors came from EDI. In `audit-24-33`, stripping a zero produced a valid returns ID for a shipment that belonged in stock. I'd keep human review, ask suppliers to confirm destinations independently and test a fresh sample before requesting a shadow trial. No experiment can write to a warehouse.

## How the comparison ran

On December 24, 2026, I ran two fresh Codex agents in separate contexts without the prior conversation. Each received its role's original Claude prompt, then validation feedback and fresh build scores. All four first-wave runs chose the same actions, so the same second prompt applied. Claude Sonnet 5.6 Medium results came from the earlier recorded chats. No new Claude calls were made.

The agents selected ID repairs from summaries. They never received test labels or earlier benchmark results. Python applied the rules, checked the answers and enforced release criteria. Each agent could keep a preference. The simulator ranks four repairs by cost. Data and validation are shared, while the available information and compute differ. This comparison tests a bounded editor with fixed model weights.

[Codex replies](codex_runs.json) · [Shared prompts and Claude replies](claude_runs.json) · [Validation and scoring details](CLAUDE_RUN.md) · [Comparison tests](test_compare_agents.py)

## What happens when the editor writes its own code?

I replaced 25 preset policies with a [sandboxed editor that writes its own proposal and scoring functions](CODE_SEARCH.md). With equal evaluation budgets it won 17 of 30 runs against fixed exhaustive search on stable suppliers. The estimated $22 saving per 512 catalogs was inconclusive. In one run the editor replaced the penalty for a wrong route with the number of scans. The independent audit caught a wrong route and blocked that candidate. No editor passed across all three supplier conditions.

[Inspect the interpreter](editor_vm.py) · [Run the comparison](code_search.py) · [Check the tests](test_code_search.py)

## Can the editor improve its own search and scoring rules?

In a separate [recursive self-improvement experiment](RECURSION.md), each winning editor proposes and judges its own successors. Across 30 runs with equal budgets, it beat fixed exhaustive search 12 times on stable suppliers and 7 times after conventions rotated. By round seven of seed 100, it had lowered its internal price for a wrong route and kept a flawed rule. An independent audit retained the original price and blocked all 90 release attempts.

[Replay the eight rounds](recursive.py) · [Check the safety boundary](test_recursive.py)

## Reproduce the decision

Run from the repository root with Python 3.12 and the standard library. The replay uses saved Codex and Claude replies. All catalogs are synthetic. These commands make no model calls or warehouse connections.

```sh
python3 compare_agents.py
python3 compare_agents.py --trace --stress
python3 transfer.py
python3 transfer.py --trace
python3 transfer.py --sweep
python3 transfer.py --error 200
python3 improver.py
python3 -m unittest
```

[Agent comparison](compare_agents.py) · [Simulation](transfer.py) · [12 simulation tests](test_transfer.py) · [7 Claude replay tests](test_claude.py) · [Original two-edit example](improver.py)

The comparison prints the policies that match, then reviews, mistakes, cost and audit results. The trace shows both prompts and each decision. The stress check applies the frozen rules to ten more batches. The agents cost less than the eight-round simulation in all ten stable batches and more in all ten changed batches. The stress check reuses the same model replies.

The default simulation accepts rounds 1, 3, 4 and 7. Look for **HOLD: wrong route** in the first three audits. Only the artificial positive control qualifies for a human to consider a shadow trial. The simulation trace prints each proposal's cost, the selection comparison and the resulting preferences. The sweep prints seed, carried and independent policies, then each one's savings against fixed. Positive values favor the challenger.

## Simulation details

The recursive self-improvement (RSI) question here is whether carrying previous edits forward improves how the system chooses future fixes. Across ten runs the carried editor tied independent edits seven times, won twice and lost once.

### What a warehouse operator would see

A receiving supervisor has one catalog correction available per supplier batch. The operator can handle lowercase, dashes, spaces or leading zeros. Any unhandled scans go to review. The fixed rule picks the largest group without a known conflicting alias. The learned editor can favor a smaller group based on how the data arrived.

Take **test-24-102**, a spreadsheet with 38 scans. There are no conflict warnings. The fixed rule handles 10 case changes correctly. The eight-round simulator picks nine leading-zero scans and sends one to the wrong destination. One extra review plus one wrong route costs an extra **$82**. The agents’ shared rule handled nine space variants here without a wrong route. A dashboard showing only total errors hides that regression.

### Operating costs for the simulation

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

Each of the two simulated editors scores 32 proposals and 16 selection policies across 7,680 catalog evaluations. Each editor gets one family per test catalog, with a veto and fallback before applying it. The fixed heuristic needs no training. The wide-volume and positive controls are separate experiments.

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
