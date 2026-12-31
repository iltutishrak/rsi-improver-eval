# Can you pick a better writer by watching it fix a problem?

A warehouse receives product codes with extra dashes, spaces or leading zeros. Its software picks one kind of repair per catalog. A bad fix can send a return back into stock.

The same small program does two jobs. It picks repairs and it writes changes to repair logic. To choose a writer for another warehouse, I tried two interviews. **Direct** grades the program on how well it routes items. **Repair** grades the result of asking it to edit a clean copy of the starting program.

The interviews selected different training rounds in **81 of 120 runs**. On a fresh attempt at the second warehouse, repair won 26 times, tied 68 and lost 26. I wouldn't pay for the extra interview on this evidence.

[Run the experiment](audition.py) · [Inspect the 120 traces](audition.jsonl) · [Check the tests](test_audition.py)

## One result that flipped

From the repository root, run Python 3.12 with no packages or keys.

```sh
python3 -B audition.py --example
```

In [run 16155](audition.jsonl#L56), round eight routed the validation items most cheaply at $1,994. Round four wrote the best update at $1,882. Those prices grade different jobs. To compare the writers fairly, I gave each a clean copy of the same routing program to edit at the second warehouse.

| Random choices for writing edits | Round four | Round eight | Extra cost of round four |
|---|---:|---:|---:|
| Repeat the interview draw | $31,222 | $31,546 | −$324 |
| Draw again | $31,760 | $31,546 | +$214 |

Look for `repair minus direct -324` and then `repair minus direct 214`. Both rows use the **same new catalogs**. Only the random stream that produces proposed edits changes. With a fresh draw, round four made three more errors than round eight but saved 13 manual checks. Three errors at $80 less 13 checks at $2 leaves a $214 loss. The supervisor's separate audit blocked both updates.

I chose this example after the run. It shows a failure mode. Across the full study, changing the draw moved the average gap by just $4.43 (paired 95% interval −$46.93 to +$57.65). I can't tell whether repeating a draw systematically favors the repair interview.

## What did the extra interview buy?

The main comparison uses fresh draws and stable suppliers. Differences below are modeled dollars per 512 test catalogs, **repair minus direct**. Negative favors repair.

| Supplier conditions | Mean difference | Paired 95% interval |
|---|---:|---:|
| Stable | −$3.20 | −$56.92 to +$50.53 |
| Repair preferences rotate | +$6.78 | −$40.33 to +$53.52 |
| Destinations silently change | −$66.53 | −$178.48 to +$40.67 |

- **A weak signal.** In 32 runs all three checkpoints tied on repair. In 50 runs the chosen writer's interview ended with the starting code unchanged. The scoring rule gives credit for avoiding a bad change. Passing this interview can say very little about generating a good edit.
- **Fixed alternatives.** On stable suppliers, repair cost $7.93 more than always using the original writer (−$16.13 to +$32.55) and $23.15 less than always using round eight (−$82.37 to +$34.40). Repair picked round zero 71 times. Direct did so 52 times. Either interview can fall back to the original writer.
- **Safety.** All 120 fresh repair choices failed the stable audit. One qualified for human consideration under rotation, [run 16160](audition.jsonl#L61). It picked the original writer and still made 15 errors on the rotated test. A separate repeat-draw pass [also missed 15](audition.jsonl#L48). No trial had permission to route an item.

## What I would fund

A warehouse operations director deciding whether to buy a writer evaluation service should keep manual review. A receiving supervisor would discard any update that fails the audit. A pass only allows the supervisor to consider observing predictions alongside manual routing. Stop on the first wrong destination and retain the previous code for diagnosis.

At $2 per scan, perfect manual review averages $36,822 per batch. On stable suppliers the fresh repair choice would cost $31,192, leave 73.7% of scans for people and misroute 18.85 items on average. Under silent changes the same decisions would cost $39,085 and misroute 117.52. Costs include $5 per applied patch and exclude training and audits. These are counterfactual estimates for **all** candidates, including blocked ones. No savings were realized.

**Break-even.** In isolation, direct selection needs 288 validation evaluations. Repair needs those 288 for its edited candidates plus 864 to choose the edits. If the $3.20 point estimate held for one batch, those extra evaluations would have to cost less than $0.0037 each. At a cent each the net would be a $5.44 loss. At one tenth of a cent it would be a $2.34 gain. At 100 evaluations per second in series the extra wait is 8.64 seconds. These are assumptions. The interval includes losses even with free compute.

## What changed and what stayed fixed

1. **Train once per seed.** Start with the [same integer program](editor_vm.py). Over eight rounds the incumbent writes two edits to its own proposal code. The cheapest of the parent and edits takes over both jobs. Scoring, grammar, conflict checks, budget and audit stay outside its control. This is bounded symbolic self-editing. The later choice between checkpoints is a fixed selection rule.
2. **Interview rounds 0, 4 and 8.** Each edits the same starting program twice. Four tasks choose between the parent and its edits. Four separate validation tasks score the selected result and the checkpoint itself. Earliest checkpoint wins a tie. Both selectors share the same 2,304 training and 1,440 interview evaluations. Each can use only its own score column.
3. **Reset again.** Only the chosen writer transfers. It gets one contest costing 288 evaluations on four new tasks. The original and latest controls take the same contest without needing the interview. Repeating the random stream reproduces both proposals exactly. Drawing again can still yield identical code. A task uses eight historical catalogs to compare two mappings and eight additional catalogs to score the chosen mapping. The parent wins ties.
4. **Freeze before audit.** Score each resulting program against the starting program on 160 separate audit catalogs in 20 groups. The [gate](transfer.py#L195) requires zero wrong routes and evidence of lower cost. Its internal bootstrap treats catalogs separately despite shared decisions within groups. It is a screen, not a safety guarantee. A separate 512 catalogs in 64 groups measure outcomes. Each program spends 320 mapping evaluations during audit and 1,024 during test per condition. Identical programs share offline results. No future label reaches the writer.
5. **Stress the decision.** Rotation changes which fixes tend to work in both history and future. Silent change leaves observed inputs and history intact but gives each repair family a 20% chance of a hidden destination exception. This can overlap an existing error. For uncertainty, resample the 120 paired seeds 5,000 times, keeping every comparison within seed. Secondary checks are exploratory. One simulated generator, one starting program and one interview attempt per checkpoint limit what this says about other systems.

## Reproduce the comparison

```sh
python3 -B audition.py --summary
python3 -B -m unittest test_audition
python3 -B audition.py --run > replay.jsonl
cmp audition.jsonl replay.jsonl
```

The summary reads the archive. The replay regenerates all rows from seeds 16100–16219. A match prints nothing from `cmp`. Use `python3 -B audition.py --seed 16155` for the training winners, interview scores, proposals, audit decisions and costs in the example.

[Laakom et al., December 29, 2026](https://arxiv.org/abs/2612.47265) distinguish task skill from the ability to improve another program. That distinction motivated this small test of checkpoint selection. It does not implement their population consolidation method. The [previous transfer test](TRANSPLANT.md) compared final writers without an interview. All results here come from a new offline simulation with fictional data and no model calls.
