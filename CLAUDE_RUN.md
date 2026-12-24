# Claude as the editor · December 24, 2026

[Decision and assumptions](README.md) · [Recorded prompts and replies](claude_runs.json) · [Scoring code](claude_replay.py) · [Tests](test_claude.py)

## Replay the evidence

```sh
python3 claude_replay.py --trace --stress
python3 -m unittest
```

The trace rebuilds each prompt from the original training blocks. It prints the recorded decisions, the validator's feedback, and the frozen policy for each completed checkpoint. No network or API key is needed. For a fresh run, use the first prompt for each role in a separate chat. Regenerate the second prompt with `prompt(role, 1, *advance(sim.BASE, 0, picks))` in the replay module using that role's actual four choices. Reusing the recorded follow-up after different choices would give incorrect feedback.

## What changed between waves?

I passed synthetic cost and error summaries to two separate Claude web chats with the interface set to Sonnet 5.6 Medium. I relayed feedback and recorded the returned arrays. Neither chat operated the warehouse simulator directly. There were three model replies. A fourth was unavailable at the message limit. Each role has one trajectory at most, with no estimate of variation between model runs.

The column order is scanner, electronic data interchange (EDI), spreadsheet, supplier portal. A preference is the first ID repair to try. `keep` leaves the previous preference in place. An unseen conflict can still fool any repair.

| Role and wave | Scanner | EDI | Sheet | Portal |
|---|---|---|---|---|
| Operations 1 | case | keep | space | keep |
| Quality 1 | case | keep | space | keep |
| Operations 2 | keep | zero | keep | zero |
| Final validated operations rule | case | volume | space | zero |

The validator rejected the second EDI proposal. Stripping leading zeros looked cheaper on the build sample ($2,330 versus $2,456). On fresh validation catalogs it added an error and raised cost from $2,296 to $2,414. The old rule remained. For the portal, the same edit cut two errors to zero and saved $110. This is why I validate by source before allowing a change.

## A fair comparison needs a stopping rule

The [original simulator](https://github.com/iltutishrak/rsi-improver-eval/tree/0dcaa54fde0558ce48405bbf0a7558eef291a8ed) changes one source per round. Each 160-catalog block has 40 relevant catalogs. The other 120 cannot affect the difference between candidates. Claude saw only those 40-catalog aggregates for each source, grouped into two batches of four decisions. Training and selection used separate blocks. A test replays the simulator's proposals through this grouped evaluator and checks both checkpoints.

Claude could explicitly keep the current rule and saw the errors behind the costs. The simulator ranked four repairs by cost. To check this difference, I also ran a simple rule that picks the cheapest of all five options, favoring keep on ties. The comparisons match the catalogs and validation criteria. They do not match compute or information exactly.

| Stable test, seed 24 | Reviews | Errors | Cost |
|---|---:|---:|---:|
| Fixed volume | 10,552 | 15 | $24,299 |
| Simulation after four decisions | 10,744 | 5 | $23,883 |
| Both Claude roles after four decisions, each | 10,662 | 8 | $23,959 |
| Simulation after eight decisions | 10,747 | 11 | $24,369 |
| Cheapest including keep after eight | 10,695 | 13 | $24,425 |
| Claude operations after eight | 10,744 | 5 | $23,883 |

The four-decision simulation and the final operations agent produced exactly the same preferences on all three scenarios. Picking that checkpoint after seeing the results is exploratory. A prospective test should lock the stopping rule before viewing another audit. In particular, compare stopping at four with requiring a minimum validation gain before revising a working rule.

## What changes when a supplier changes?

Savings below compare the completed Claude run against the eight-decision simulation. Positive means Claude's rule cost less. The intervals resample 400 paired catalogs 1,000 times. New errors count catalogs where the Claude policy made more mistakes, even when the total improved.

| Scenario | Savings | Paired 95% interval | Catalogs with more errors |
|---|---:|---:|---:|
| Stable | $486 | $148 to $892 | 0 |
| Rotated | −$344 | −$724 to −$28 | 5 |
| Hidden | $646 | −$248 to $1,434 | 11 |

With both policies frozen, I generated ten additional test batches (seeds 25–34). Claude's rule cost less on all ten stable batches, more on all ten rotated batches and less on eight hidden batches. Mean savings were $367.80, −$488 and $431.80 respectively. These are new synthetic workloads scored with the same recorded choices. They do not count as additional Claude runs.

The prior clean control and wide-volume experiment remain simulation-only. No real warehouse, actual savings, inference bill or production latency was measured. The audit blocks the policies even when the price comparison favors automation.
