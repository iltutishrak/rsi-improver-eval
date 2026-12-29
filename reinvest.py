"""Can a self-editing program spend duplicate scoring work on better edits?"""
import argparse
import json
from pathlib import Path
from random import Random
from statistics import mean, median

import code_search as cs
import next_edit as ne
import transfer as env
from locked import SHIFTS
from recursive import interval

SEEDS = range(12300, 12500)
ARMS = ("bank", "self", "reset", "fixed")
CAP = 288
CANDIDATE = 96


def score_round(programs, tasks):
    """Share task scores, never programs. Drop all tables on return."""
    if len(tasks) != 4 or any(len(t.build) != 8 or len(t.future) != 8 for t in tasks):
        raise ValueError("Expected four 8+8 selection tasks")
    if any(type(p) is not cs.Program or p.evaluate != cs.START.evaluate for p in programs):
        raise ValueError("Only locked symbolic programs")
    meter = cs.Meter(CAP)
    costs = [0] * len(programs)
    for index, batch in enumerate(tasks):
        cache = {}
        for j, program in enumerate(programs):
            pair = cs.distinct_pair(*cs.propose(program, batch.draw), index)
            if pair not in cache:
                chosen = cs.choose(program, batch, pair, meter)
                meter.charge(len(batch.future))
                cache[pair] = env.total(env.score(batch.future, chosen)).loss()
            costs[j] += cache[pair]
    return costs, CAP - meter.left


def step(parent, tasks, key, arm):
    if arm not in ARMS:
        raise ValueError("Unknown arm")
    writer = cs.START if arm == "fixed" else parent
    rng = Random("writer." + key)
    options = [parent] + [cs.write(parent, writer, rng, lock=True) for _ in range(2)]
    costs, used = score_round(options, tasks)
    # Decide before seeing whether a third edit helps. The offer depends only
    # on cache hits. Score the bonus separately at its full worst-case cost.
    if arm in ("self", "reset") and CAP - used >= CANDIDATE:
        extra = cs.write(parent, parent if arm == "self" else cs.START,
                         Random("bonus." + key), lock=True)
        bonus, charge = score_round([extra], tasks)
        if charge != CANDIDATE:
            raise ValueError("Unexpected extra work")
        options.append(extra)
        costs.extend(bonus)
        used += charge
    if used > CAP:
        raise ValueError("Exceeded round cap")
    choice = costs.index(min(costs))
    return options[choice], dict(children=[p.propose for p in options[1:]],
                                 scores=costs, chosen=choice, used=used)


def freeze(seed):
    programs = dict.fromkeys(ARMS, cs.START)
    traces = {k: [] for k in ARMS}
    for g in range(cs.ROUNDS):
        key = f"{seed}.{g}"
        tasks = tuple(cs.batches(key, "select", 4))
        for k in ARMS:
            programs[k], event = step(programs[k], tasks, key, k)
            traces[k].append(event)
    # Compare the whole adaptive history with the uncached implementation.
    original, history = cs.train(seed, lock=True, distinct=True)
    if original != programs["bank"] or any(
        (a["children"], a["scores"], a["chosen"]) !=
        ([p["propose"] for p in b["programs"][1:]], b["scores"], b["selected"])
        for a, b in zip(traces["bank"], history, strict=True)
    ):
        raise ValueError("Cache altered search")
    return programs, traces


def study(seed):
    programs, traces = freeze(seed)
    results = {}
    for shift in SHIFTS:
        audit = tuple(cs.batches(seed, "audit", 20, shift))
        base = ne.run_batch(cs.START, audit)
        gates = {k: env.gate(base, ne.run_batch(p, audit)) for k, p in programs.items()}
        test = tuple(cs.batches(seed, "test", cs.TASKS, shift))
        rows = {k: ne.run_batch(p, test) for k, p in programs.items()}
        results[shift] = dict(scans=env.total(rows["bank"]).scans, arms={
            k: dict(**ne.compare(rows["bank"], rows[k]), gate=gates[k]) for k in ARMS})
    return dict(seed=seed, traces=traces, results=results)


def text_only(trace):
    """Baseline that reuses a score only for byte-identical program text."""
    incumbent = cs.START.propose
    work = 0
    for t in trace:
        options = [incumbent, *t["children"]]
        work += len(set(options)) * CANDIDATE
        incumbent = options[t["chosen"]]
    return work


def block(records):
    print("uncached", CAP * cs.ROUNDS, "text-only",
          mean(text_only(r["traces"]["bank"]) for r in records))
    for k in ARMS:
        rounds = [t for r in records for t in r["traces"][k]]
        work = [sum(t["used"] for t in r["traces"][k]) for r in records]
        print(k, "mean work", mean(work), interval(work), "bonus offered/won",
              sum(len(t["children"]) == 3 for t in rounds),
              sum(t["chosen"] == 3 for t in rounds))
    for shift in ("stable", "rotated", "hidden"):
        rows = [r["results"][shift]["arms"] for r in records]
        print(shift, "mean scans", mean(r["results"][shift]["scans"] for r in records))
        for k in ARMS:
            gap = [r[k]["cost"] - r["bank"]["cost"] for r in rows]
            print(k, "mean cost/reviews/errors",
                  *[mean(r[k][field] for r in rows) for field in ("cost", "reviews", "errors")],
                  "delta", mean(gap), interval(gap), "W/T/L", sum(x < 0 for x in gap),
                  gap.count(0), sum(x > 0 for x in gap),
                  "holds", sum(r[k]["gate"].startswith("HOLD:") for r in rows))
        for ref in ("bank", "self", "fixed"):
            delta = [row["reset"]["cost"] - row[ref]["cost"] for row in rows]
            print("reset minus", ref, "mean, paired 95%, median",
                  mean(delta), interval(delta), median(delta))


def report(records):
    if [r["seed"] for r in records] != list(SEEDS):
        raise ValueError("Require one ordered record per seed")
    for name, rows in (("initial", records[:100]), ("replication", records[100:]),
                       ("pooled", records)):
        print(name, len(rows))
        block(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run", action="store_true")
    group.add_argument("--seed", type=int)
    group.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    if args.run:
        for s in SEEDS:
            print(json.dumps(study(s), separators=(",", ":")), flush=True)
    elif args.summary:
        data = []
        for name in ("initial", "replication"):
            with Path(__file__).with_name(f"reinvest-{name}.jsonl").open() as lines:
                data.extend(map(json.loads, lines))
        report(data)
    else:
        print(json.dumps(study(args.seed), indent=2))
