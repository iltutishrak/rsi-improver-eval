"""Require distinct repair mappings during selection, audit and future search."""

import argparse
from collections import Counter
from statistics import mean
from random import Random
import json

import code_search as cs
from locked import metrics, SHIFTS, distinct_draws
from recursive import interval
import transfer as env

PRIMARY = "distinct"
CONSTRAINED = ("distinct", "full_pair", "fixed_pair", "replay")


def study(seed):
    # Freeze all lineages before drawing the first audit or test task.
    programs = {}
    changes = {}
    for name, carry, lock in [
        (PRIMARY, True, True),
        ("full", True, False),
        ("locked", True, True),
        ("full_pair", True, False),
        ("fixed_pair", False, True),
    ]:
        program, history = cs.train(
            seed, carry, lock=lock, distinct=name in CONSTRAINED
        )
        programs[name] = program
        changes[name] = sum(row["selected"] != 0 for row in history)
    # This diagnostic shares the locked arm's lineage, with a test-only change.
    programs["replay"] = programs["locked"]
    programs["exhaustive"] = cs.START
    trials = []
    for shift in SHIFTS:
        decision = cs.audit(seed, shift, programs[PRIMARY], distinct=True)
        work = list(cs.batches(seed, "test", cs.TASKS, shift, 13))
        short = [cs.Batch(b.build[: cs.SIZE], b.future, b.draw) for b in work]
        outcomes = {}
        for name, program in programs.items():
            full = name == "exhaustive"
            meter = cs.Meter(3328 if full else 1024)
            rows = cs.rollout(
                program,
                work if full else short,
                meter,
                full=full,
                distinct=name in CONSTRAINED,
            )
            meter.finish()
            outcomes[name] = metrics(env.total(rows))
        trials.append(dict(shift=shift, audit=decision, results=outcomes))
    return dict(
        seed=seed,
        programs={k: vars(p) for k, p in programs.items()},
        accepted=changes,
        trials=trials,
    )


def duplicate_count(record, arm):
    # Replay only public proposal draws. No catalog or score queries.
    editor = cs.Program(**record["programs"][arm])
    count = 0
    for task in range(cs.TASKS):
        draw = Random(f"vm.test.{record['seed']}.{task}").randrange(4)
        first, second = cs.propose(editor, draw)
        count += first == second
    return count


def summarize(records):
    print("Runs", len(records))
    print("Raw draws with two different mappings before host intervention")
    for name in records[0]["accepted"]:
        print(
            name,
            sorted(
                Counter(distinct_draws(r["programs"][name]) for r in records).items()
            ),
            "duplicate tasks",
            sum(duplicate_count(r, name) for r in records),
        )
    for shift in SHIFTS:
        trials = [t for r in records for t in r["trials"] if t["shift"] == shift]
        print(shift, Counter(t["audit"] for t in trials))
        rows = [t["results"] for t in trials]
        print(
            "method | cost errors reviews patches | distinct extra cost, paired interval, W/T/L"
        )
        for arm in rows[0]:
            diff = [p[PRIMARY]["cost"] - p[arm]["cost"] for p in rows]
            print(
                arm,
                *(
                    round(mean(r[arm][k] for r in rows), 2)
                    for k in ("cost", "errors", "reviews", "patches")
                ),
                round(mean(diff), 2),
                interval(diff),
                sum(d < 0 for d in diff),
                diff.count(0),
                sum(d > 0 for d in diff),
            )
        print(
            "strict wins vs full and exhaustive",
            sum(
                p[PRIMARY]["cost"] < min(p["full"]["cost"], p["exhaustive"]["cost"])
                for p in rows
            ),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=1200)
    parser.add_argument("--runs", type=int, default=100)
    parser.add_argument("--jsonl", action="store_true")
    parser.add_argument(
        "--summary", type=argparse.FileType("r"), help="Summarize a saved JSONL run"
    )
    args = parser.parse_args()
    if args.summary:
        records = [json.loads(line) for line in args.summary]
        if not records or len(set(r["seed"] for r in records)) != len(records):
            parser.error("Expected one record per unique seed")
        summarize(records)
    else:
        if not 1 <= args.runs <= 200:
            parser.error("Use 1 to 200 runs")
        records = []
        for seed in range(args.seed, args.seed + args.runs):
            record = study(seed)
            if args.jsonl:
                print(json.dumps(record), flush=True)
            records.append(record)
        if not args.jsonl:
            summarize(records)
