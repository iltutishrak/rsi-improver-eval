"""After resetting the warehouse program, can a learned writer repair it better?"""
import argparse
import json
from statistics import mean

import code_search as cs
from locked import SHIFTS
from next_edit import contest, run_batch, compare
from recursive import interval
import transfer as env

SEEDS = range(8800, 8900)
ARMS = ("fresh", "writer", "policy", "both", "control", "local12")


def train_source(seed, recursive):
    program, trace = cs.train(seed, carry=recursive, lock=True, distinct=True)
    return program, dict(source=program.propose, choices=[t["selected"] for t in trace])


def adapt(parent, writer, work):
    """Freeze the writer. Only the recipient changes during the four contests."""
    if len(work) != 4:
        raise ValueError("Expected four local rounds")
    edits = []
    for key, batch in work:
        parent, event = contest(parent, writer, key, batch)
        edits.append(event)
    return parent, edits


def freeze(seed):
    donor, trained = train_source(seed, True)
    fixed, nonrecursive = train_source(seed, False)
    fresh = cs.START
    starts = dict(fresh=(fresh, fresh), writer=(fresh, donor),
                  policy=(donor, fresh), both=(donor, donor),
                  control=(fresh, fixed), local12=(fixed, fresh))
    work = tuple((f"new.{seed}.{i}",
                  tuple(cs.batches(f"new.{seed}.{i}", "select", 4)))
                 for i in range(4))
    programs, traces = {}, {}
    for arm, (parent, writer) in starts.items():
        programs[arm], traces[arm] = adapt(parent, writer, work)
    return programs, dict(seed=seed, recursive=trained, fixed=nonrecursive, traces=traces)


def study(seed):
    programs, record = freeze(seed)
    results = record["results"] = {}
    for shift in SHIFTS:
        audit = tuple(cs.batches(seed, "audit", 20, shift))
        screen = {k: run_batch(p, audit) for k, p in programs.items()}
        incumbent = run_batch(cs.START, audit)
        gates = {k: env.gate(incumbent, rows) for k, rows in screen.items()}
        test = tuple(cs.batches(seed, "test", cs.TASKS, shift))
        rows = {k: run_batch(p, test) for k, p in programs.items()}
        baseline = rows["fresh"]
        results[shift] = dict(scans=env.total(baseline).scans, arms={
            k: dict(**compare(baseline, rows[k]), gate=gates[k],
                    audit_errors=env.total(screen[k]).errors)
            for k in ARMS
        })
    return record


def report(records):
    if [r["seed"] for r in records] != list(SEEDS):
        raise ValueError("Incomplete or reordered runs")
    print("100 paired runs. Lower cost is better. Negative differences favor first arm.")
    for k in ARMS:
        rounds = [t for r in records for t in r["traces"][k]]
        print(k, "accepted", sum(t["chosen"] > 0 for t in rounds),
              "duplicate children", sum(len(set(t["children"])) == 1 for t in rounds))
    for shift in ("stable", "rotated", "hidden"):
        data = [r["results"][shift] for r in records]
        print(shift, "mean scans", mean(d["scans"] for d in data))
        rows = [d["arms"] for d in data]
        for k in ARMS:
            print(k, "cost/reviews/errors", *[
                mean(r[k][field] for r in rows) for field in ("cost", "reviews", "errors")
            ], "holds", sum(r[k]["gate"].startswith("HOLD:") for r in rows))
        for x, y in (("writer", "fresh"), ("policy", "fresh"), ("both", "policy"),
                     ("writer", "control"), ("writer", "local12"), ("both", "local12")):
            d = [r[x]["cost"] - r[y]["cost"] for r in rows]
            print(x, "-", y, mean(d), interval(d), "W/T/L", sum(x < 0 for x in d),
                  d.count(0), sum(x > 0 for x in d))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seed", type=int)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--summary", type=argparse.FileType("r"))
    args = parser.parse_args()
    if args.run:
        for s in SEEDS:
            print(json.dumps(study(s), separators=(",", ":")), flush=True)
    elif args.summary:
        report([json.loads(line) for line in args.summary])
    else:
        print(json.dumps(study(args.seed), indent=2))
