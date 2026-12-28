# Can the writer fix a second warehouse?

A supplier sends item codes with extra spaces, dashes or leading zeros. A warehouse can automate one kind of fix per catalog. Get it wrong and a return might go back into stock.

After eight rounds of improvement, the warehouse has a program that does two jobs. It proposes ways to fix item codes. It also writes edits to its own proposal logic. If a second warehouse starts from scratch, **is the part that writes edits worth keeping?**

I gave the trained writer a clean copy of the starting program. It offered the same edit twice in **272 of 400 rounds**. The original writer did that twice. The trained writer won 46 of 100 paired runs on cost, tied four and lost 50. I found no reliable savings from transferring it.

[Python](transplant.py) · [100 paired traces](transplant.jsonl) · [Tests and safety checks](test_transplant.py)

## A clean audit that missed 19 errors

In [run 8821](transplant.jsonl#L22), eight rounds reduced the writer to a constant. Its entire program was `1 3 max`, meaning “take the larger of one and three.” Every editing decision picked position three, wrapping around shorter lists. Both attempts produced the same code.

The first edit cut the selection score from $1,986 to $1,898. It removed the random offset from the choice of repairs. The next three rounds kept that program.

- **Audit.** On 160 separate catalogs the edited program made zero wrong routes and beat the unedited starting program by $482. The gate allowed a person to consider observing predictions. It could never authorize shipping.
- **Test.** On 512 new catalogs the program made 19 wrong routes. The original writer's four-round result also made 19. The trained writer fixed 12 catalogs and introduced errors in 12 others. An unchanged total hid who got hurt.
- **Cost.** The trained writer needed 136 extra manual checks, adding $272. At 30 seconds per check, that's 68 minutes of staff time.

The audit and the head-to-head test have different comparators. The audit asks whether a candidate beats the unedited starting program. The experiment asks which writer made a better update. Neither comparison warrants automated dispatch.

## What transfers?

After training, I froze the writer for four more rounds. The receiving program could still change. Each writer proposed two edits to the current program. I tested both edits against the parent, kept the cheapest and let the parent win ties. The writer never saw audit or test outcomes.

| Starting routing program | Writer | Stable cost per 512 catalogs | Accepted edits out of 400 |
|---|---|---:|---:|
| Clean | Original | $31,122.09 | 210 |
| Clean | Trained | $31,164.31 | 119 |
| Trained | Original | $31,096.79 | 135 |
| Trained | Trained | $31,191.67 | 48 |

The first two rows isolate writer transfer. The last two test the same choice when the warehouse also inherits the routing program. There, keeping the trained writer cost an extra $94.88 on average (paired 95% interval $16.70 to $170.94). This secondary comparison was one of several. It needs replication.

**Two controls charge the full training budget.** In both, the original writer makes all eight initial rounds of edits. I either use the resulting code as the writer for a clean program (`control`), or keep repairing that code with the original writer for 12 rounds total (`local12`). On stable data, transferring the recursively trained writer cost $8.36 more than the first control and $11.80 more than the second. Both intervals include zero. The original writer can improve a task program through search without ever changing its own editing logic.

## What should the operations director buy?

The comparison below prices the trained writer against four rounds with the original writer, both starting clean. Positive numbers mean the trained writer costs more. Each row averages 100 paired runs of 512 catalogs.

| Supplier data | Extra checks | Extra wrong routes | Extra cost and paired 95% interval |
|---|---:|---:|---:|
| Stable | +12.71 | +0.21 | +$42.22 (−$34.06 to +$118.54) |
| Changed conventions | +17.56 | −0.12 | +$25.52 (−$50.22 to +$99.60) |
| Silent exceptions | +15.28 | −0.66 | −$22.24 (−$148.54 to +$107.14) |

**Keep manual review.** I wouldn't pay a premium for the writer. On stable data it added about six minutes of review work per batch. Across 51,200 stable catalogs, 947 lost an error and 968 gained one. With silent exceptions, even the better point estimate cost $39,056 per batch. Checking all 18,450.97 scans by hand on average would cost about $36,902, assuming perfect human accuracy.

The model charges $2 per review, $80 per wrong route and $5 per patch. Patch counts matched. After conventions changed, the 0.12 avoided mistakes would have to cost about $293 each to offset 17.56 extra reviews. Charging $10 for additional compute and delay raises that threshold to $376. These are assumptions applied to fixed outcomes. No delivery times or realized savings were measured.

The independent [gate](transfer.py#L195) held 1,796 of 1,800 candidates. The other four made 19, 24, 10 and 23 errors on fresh catalogs. They were eligible only to request human permission to observe. The screens share data within runs. Four passes cannot estimate a general failure rate. For any failed trial, discard the update and keep a person routing shipments. Rolling back code alone doesn't make the old program safe.

## Reproduce it

Python 3.12, standard library. From the repository root:

```sh
python3 transplant.py --summary transplant.jsonl
python3 transplant.py --seed 8821
python3 -B -m unittest test_transplant
python3 -B transplant.py --run > replay.jsonl
cmp transplant.jsonl replay.jsonl
```

The summary begins with these two rows after the header. An exact replay prints nothing from `cmp`.

```text
fresh accepted 210 duplicate children 2
writer accepted 119 duplicate children 272
```

## Design and limits

- **Source.** Seeds 8800–8899 train on synthetic stable suppliers. During recursive training the winning program writes next round's edits. During fixed search the initial writer always does. The language, cost function, conflict veto, fallback, budget and gate are fixed by the host. The winner is chosen on routing costs. There is no direct reward for being good at future editing.
- **Recipient.** Each treatment sees the same four new stable selection batches. They use separate keys from the source. An edit can change the random draws consumed, even though writers start each round with the same random seed. A repeated edit still spends both attempts. The host replaces duplicate *routing mappings* with alternatives, never duplicate *code edits*.
- **Budget.** Each round costs 3 programs × 4 tasks × (2 mappings × 8 labeled examples + 8 separate scoring catalogs) = 288 evaluations. All arms spend 1,152 after the handoff. Only the fresh baseline skips the 2,304 source evaluations. Each arm then spends 1,024 evaluations selecting mappings for 64 test tasks. Audit and final outcome scoring are separate. These counts measure work, not wall-clock latency.
- **Trace.** Each line records the two source programs, eight choices per training regime, all four local contests per arm, audit errors, gate decisions and test outcomes. Index zero keeps the parent. To see the source programs at every round, run `python3 -c 'import code_search as c; print(c.train(8821, lock=True, distinct=True)[1])'`.
- **Inference.** The primary comparison is stable cost with only the writer transferred. Intervals resample 100 paired seeds 5,000 times. Other contrasts are exploratory without multiplicity correction. The original gate resamples catalogs. A separate sensitivity test resampled whole eight-catalog tasks for the four passes. All four still passed that cost check. In run 8821 the savings interval widened to $42–$1,040. This check never feeds back into selection.
- **Scope.** The warehouses share a simulator and code language. The trained writer still encodes information about its original task. Resetting the recipient isolates how that information is used, without proving that the writer learned a general method. The four extra rounds are ordinary repair with a frozen writer. No model calls, customer records or production actions are involved.

The reset test was inspired by [Xi et al., December 24, 2026](https://arxiv.org/abs/2612.41292). This warehouse simulation uses a different task, search process and evaluator. The [previous comparison](TWINS.md) asks whether identical current routing choices can hide a change in how the next update gets written.
