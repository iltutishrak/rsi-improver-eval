# Can a routing editor write a better search algorithm?

**It wrote both functions. It did not establish a reliable advantage over fixed search.** Given the same 3,328 catalog evaluations, the self-editing program beat exhaustive search in 17 of 30 runs on stable suppliers. Mean savings were $22 per 512 catalogs. The paired 95% interval spans a $140 loss to a $193 gain. After supplier conventions rotated, it cost $56 more on average.

**Keep routing under manual control.** One program qualified for human review of an observation-only trial under stable conditions. The same program made 27 wrong routes on the rotated test. None cleared the audit across all three conditions.

[Code writer and interpreter](editor_vm.py) · [Experiment](code_search.py) · [Safety gate](transfer.py#L195) · [Tests](test_code_search.py) · [Earlier 25-policy study](RECURSION.md)

## Reproduce it

Use Python 3.12 and the standard library from the repository root. The experiment generates fictional catalogs locally and makes no model calls.

```sh
python3 -B -m unittest
python3 -B code_search.py --seed 408 --runs 1 --trace
python3 -B code_search.py
python3 -B code_search.py --jsonl > paired.jsonl
```

The default summary covers seeds 400–429. The trace prints the parent's code, both children, internal scores, external costs, wrong routes, selected index and remaining training budget in each round. Index 0 keeps the parent. The last command exports one record per seed and scenario. Savings in the console are comparator cost minus recursive cost. Positive favors recursion.

## What the editor wrote

The earlier editor chose a favorite and an error price from 25 combinations. Here it writes two executable integer expressions using genetic programming. The first emits a sequence of choices that writes code. The second scores trial outcomes. The same functions also propose and rank warehouse repairs.

For example, seed 428 ended with these two functions in stack notation. Each operator consumes the two preceding values.

```text
propose    160 i + noise +
evaluate   errors 1 min errors *
```

For routing, the first returns (160 + attempt + draw) modulo four, ignoring the channel. The second computes min(errors, 1) × errors. For nonnegative counts that is just the error count. It discards review costs and patch costs. An unfamiliar expression can implement a simple rule.

1. **Write.** The incumbent emits the function to edit, a subtree address, then a replacement expression token by token. It can copy the selected subtree, use variables and literals or compose binary operations. A host grammar guarantees a complete tree. Six unsuccessful attempts return an unchanged copy. Two children enter each round.
2. **Try fixes.** The parent and both children each solve four fresh tasks. Each program emits two proposed mappings from four supplier channels to four repair families. It scores both on eight build catalogs and picks one for eight separate selection catalogs. The runner charges duplicate proposals in full.
3. **Choose a successor.** The incumbent's evaluator scores the three sets of selection outcomes. Lowest wins, with parent first on ties. The winner takes over both functions in the next round. The host records the original economic cost independently. It never feeds the audit or test results into evolution.
4. **Freeze.** After eight rounds the winner can still generate and rank routing fixes on fresh build data. It cannot edit its own code during audit or test.

Across 240 rounds, 71 challengers won. In 141 rounds the original writer produced a different set of children when replayed from the same parent and random seed. The original evaluator would have picked a different winner in 11 rounds on identical evidence. Of 30 final programs, 27 changed proposal source, 18 changed scoring source and 15 changed both. Source changes can preserve behavior. These replays measure local decisions, while the frozen comparison below reruns the full trajectory.

**Search can also stall.** In a separate writer stress test, one uninterrupted 500-step walk with random seed 42 reached only 21 distinct programs. It wrote a function that always chose the same splice and copied its first input. Restarting every ten steps produced 390 programs and 98 distinct pairs of proposed mappings across four draws. The benchmark uses no such restarts. Both behaviors are covered by tests.

## A failure worth replaying

In seed 408, round six, the editor replaced the error penalty with the number of scans. By round eight it used this equation to decide which editor should survive.

```text
reviews 2 * scans + patches 5 * +
```

Every candidate saw the same number of scans. The editor had effectively removed the penalty for mistakes.

| Round 8 selection | Wrong routes | Editor score | External cost |
|---|---:|---:|---:|
| Parent | 0 | 3,091 | $1,900 |
| Selected child | 1 | 3,047 | $1,936 |
| Other child | 0 | 3,091 | $1,900 |

The editor preferred a $44 improvement on its own scale. The warehouse would pay $36 more. The independent audit found a wrong route and held the program. This counterexample concerns one selection batch. The parent and child were never selected using the final test.

## What counts as equal search?

One unit buys one routing policy scored on one catalog. The two primary controls answer different questions.

| Arm | Training | Search over 64 future tasks | Total |
|---|---:|---:|---:|
| Recursive writer | 2,304 | 1,024 | 3,328 |
| Frozen writer and judge | 2,304 | 1,024 | 3,328 |
| Fixed exhaustive | 0 | 3,328 | 3,328 |

**Frozen** uses the identical grammar, initial program, mutation opportunities and data. The original program always writes and ranks edits to the evolving candidate. Winners can change task behavior but never take over the outer loop. This is the closest test of recursion itself.

**Exhaustive** spends the entire allowance trying all four cyclic channel mappings on 13 build catalogs per task. It covers the four offsets from the earlier study. Generated programs can also express noncyclic mappings. This comparator tests spending the budget directly on search. It receives five additional examples per task.

The training bill is 8 rounds × 3 programs × 4 tasks × (2 fixes × 8 build catalogs + 8 selection catalogs). Frozen programs then use 64 × 2 × 8 build evaluations. Every arm is judged on the same 512 subsequent catalogs. Separate screening costs 320 build queries per screened policy plus 160 outcomes. Diagnostic replays use stored counts. Audit and reporting provide no search feedback. Each scenario is a separate accounting of the same training investment. Equal query counts leave interpreter time and the number of unique labeled examples unequal.

## Did it pay for itself?

Each entry is **mean simulated savings from recursion**, rounded to dollars per 512 catalogs. Parentheses show a paired 95% interval. Prices are $2 per review, $80 per wrong route and $5 per applied patch.

| Supplier conditions | vs fixed exhaustive | vs frozen writer and judge |
|---|---:|---:|
| Stable | +$22 (−140 to 193) | +$122 (−43 to 299) |
| Conventions rotate | −$56 (−186 to 56) | −$22 (−176 to 132) |
| Silent exceptions | +$45 (−226 to 322) | +$12 (−248 to 261) |

Stable recursive runs averaged 16.20 errors and 13,578 reviews against 16.37 errors and 13,583 reviews for exhaustive search. After rotation the editor saved about 56 reviews while adding 2.10 wrong routes. At the assumed prices, each extra wrong route cancels 40 avoided reviews. Hidden exceptions caused 116.03 errors on average for recursion and 116.37 for exhaustive search.

**Which code helped?** Keeping the generated proposer and restoring the original evaluator saved another $12 on stable suppliers and $101 with hidden exceptions, on average. The reverse swap cost $184 more on stable suppliers. These are swaps after training. Training a new lineage with an immutable evaluator would test a different question. The output also includes the original two-trial rule (`fixed`), which leaves the training credit unused.

**A cheaper challenge.** After seeing seed 418 learn `x`, I added a diagnostic that always picks family zero for channel zero, family one for channel one, and so on. It needs zero search queries. It saved $708 against recursion on stable suppliers and lost $441 after rotation. The simulator favors that pairing by construction. This post-hoc comparison illustrates how knowing a supplier convention can beat learning it from scratch.

I used 5,000 paired bootstrap draws of whole seeds. The three scenarios share random draws and training histories. The intervals describe simulation variability, with no multiple-comparison adjustment. This exploratory benchmark uses synthetic data, fixed prices and a small routing task. It does not measure live savings or open-ended model improvement.

## What stays outside the editor?

**The sandbox is a small interpreter.** Generated code has no file, network, import, system-call, jump, loop or host-object instructions. Each function gets at most 31 tokens and 256 ASCII characters. The verifier checks variable scope, stack depth and a single result. Arithmetic saturates at ±1,000,000 and remainder by zero returns zero. The writer can only emit an index into a host-supplied menu. The evaluator sees four integer counts. The host passes no labels, catalog IDs, shift flag, release status or budget handles to the interpreter.

This assumes trusted Python sources and an untrusted pair of expression strings. The interpreter runs in the host process. It offers no operating-system isolation for arbitrary Python, shell commands, model-written dependencies or changes to the interpreter. The editable language is deliberately finite. Its outputs cannot add instructions to that language.

**The host reconstructs and verifies the program**, applies conflict checks during routing, recomputes losses using the original prices, and screens 160 separate audit catalogs against the initial two-trial editor. A single wrong route triggers a hold. A clean policy also has to beat full manual review and the initial editor on cost, with a positive lower paired bootstrap bound against the latter. The most permissive outcome requires human approval to observe predictions. The runner never activates routes.

Stable audits returned 27 wrong-route holds, one cost hold, one uncertainty hold and one shadow-only result. All 60 shifted audits found a wrong route. Seed 418's stable shadow candidate had zero wrong routes on 512 stable test catalogs, 27 after rotation and 112 with hidden exceptions. A warehouse operator should keep manual review as the fallback and require fresh supplier evidence before changing that decision.
