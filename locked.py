"""Matched supplier shift test. Positive extra cost favors the comparator."""

import argparse
from collections import Counter
from statistics import mean
import json

import code_search as cs
import transfer as env
from recursive import interval

SHIFTS = ("rotated", "stable", "hidden")


def distinct_replay(program, work):
    """Exploratory replay. Replace a duplicate before querying either policy."""
    meter = cs.Meter(1024)
    held = []
    for i, batch in enumerate(work):
        first, second = cs.propose(program, batch.draw)
        if first == second:
            # Cycle over all nonzero displacements, independent of the labels.
            second = tuple((family + 1 + i % 3) % 4 for family in first)
        winner = cs.choose(program, batch, (first, second), meter)
        held.extend(env.score(batch.future, winner))
    meter.finish()
    return env.total(held)


def metrics(totals):
    return dict(
        cost=totals.loss(),
        errors=totals.errors,
        reviews=totals.reviews,
        patches=totals.patches,
    )


def evaluate(seed, shift, policies):
    # The screen is separate from training and never selects a winner.
    decision = cs.audit(seed, shift, policies["locked"])
    work = list(cs.batches(seed, "test", cs.TASKS, shift, 13))
    short = [cs.Batch(b.build[: cs.SIZE], b.future, b.draw) for b in work]
    outcomes = {}
    for arm, program in policies.items():
        full = arm == "exhaustive"
        meter = cs.Meter(3328 if full else 1024)
        totals = env.total(
            cs.rollout(program, work if full else short, meter, full=full)
        )
        meter.finish()
        outcomes[arm] = metrics(totals)
    outcomes["distinct"] = metrics(distinct_replay(policies["locked"], short))
    return dict(shift=shift, audit=decision, results=outcomes)


def study(seed, trace=False):
    winner, history = cs.train(seed, lock=True)
    recursive, _ = cs.train(seed)
    frozen, _ = cs.train(seed, False)
    fixed_writer, _ = cs.train(seed, False, lock=True)
    policies = {
        "locked": winner,
        "recursive": recursive,
        "exhaustive": cs.START,
        "frozen": frozen,
        "fixed_writer": fixed_writer,
        "restore": cs.Program(recursive.propose),
    }
    record = dict(
        seed=seed,
        programs={k: vars(p) for k, p in policies.items()},
        accepted=sum(row["selected"] != 0 for row in history),
        trials=[evaluate(seed, shift, policies) for shift in SHIFTS],
    )
    if trace:
        record["history"] = history
    return record


def distinct_draws(program):
    """How many of the four possible draws yield two different fixes?"""
    editor = cs.Program(**program)
    return sum(len(set(cs.propose(editor, i))) == 2 for i in range(4))


def summarize(records):
    for name in ("locked", "recursive", "fixed_writer"):
        print(
            name,
            "number of draws with distinct proposals",
            sorted(
                Counter(distinct_draws(r["programs"][name]) for r in records).items()
            ),
        )

    print(
        "seeds, accepted edits, retained initial generator",
        len(records),
        sum(r["accepted"] for r in records),
        sum(r["programs"]["locked"] == vars(cs.START) for r in records),
    )
    for shift in SHIFTS:
        cases = [
            trial
            for record in records
            for trial in record["trials"]
            if trial["shift"] == shift
        ]
        print(shift, Counter(t["audit"] for t in cases))
        paired = [t["results"] for t in cases]
        print(
            "arm | cost errors reviews patches | locked extra cost, paired 95% interval, W/T/L"
        )
        for arm in paired[0]:
            diffs = [p["locked"]["cost"] - p[arm]["cost"] for p in paired]
            print(
                arm,
                *(
                    round(mean(p[arm][k] for p in paired), 2)
                    for k in ("cost", "errors", "reviews", "patches")
                ),
                round(mean(diffs), 2),
                interval(diffs),
                sum(d < 0 for d in diffs),
                diffs.count(0),
                sum(d > 0 for d in diffs)
            )
        print(
            "strict wins over full and exhaustive",
            sum(
                p["locked"]["cost"]
                < min(p["recursive"]["cost"], p["exhaustive"]["cost"])
                for p in paired
            ),
        )
    for arm in ("recursive", "exhaustive", "fixed_writer"):
        changes = []
        for record in records:
            outcomes = {t["shift"]: t["results"] for t in record["trials"]}

            def extra_cost(shift):
                return outcomes[shift]["locked"]["cost"] - outcomes[shift][arm]["cost"]

            changes.append(extra_cost("rotated") - extra_cost("stable"))
        print(
            "rotation minus stable extra cost versus",
            arm,
            round(mean(changes), 2),
            interval(changes),
        )
    print(
        "shadow eligible under all shifts",
        sum(
            all(t["audit"].startswith("SHADOW ONLY") for t in r["trials"])
            for r in records
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=600)
    parser.add_argument("--runs", type=int, default=60)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--jsonl", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.runs <= 200:
        parser.error("Use 1 to 200 runs")
    records = []
    for seed in range(args.seed, args.seed + args.runs):
        record = study(seed, args.trace)
        if args.jsonl or args.trace:
            print(json.dumps(record), flush=True)
        records.append(record)
    if not args.jsonl:
        summarize(records)
