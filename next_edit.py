"""Give two writers the same trained parent and one last edit. Offline only."""
import argparse
import json
from random import Random
from statistics import mean

import code_search as cs
from editor_vm import write
from locked import metrics, SHIFTS
from recursive import interval
import transfer as env

SEEDS = range(4800, 4900)
ARMS = ("carry", "reset")


def contest(parent, writer, seed, selection):
    """The parent stays in the contest and wins ties. No audit/test input."""
    if parent.evaluate != cs.START.evaluate or writer.evaluate != cs.START.evaluate:
        raise ValueError("Scoring must stay locked")
    rng = Random(f"writer.{seed}.8")
    options = [parent] + [write(parent, writer, rng, lock=True) for _ in range(2)]
    if any(p.evaluate != cs.START.evaluate for p in options):
        raise ValueError("Changed score")
    budget = cs.Meter(288)
    costs = [env.total(cs.rollout(p, selection, budget, training=True,
                                 distinct=True)).loss() for p in options]
    budget.finish()
    i = costs.index(min(costs))
    return options[i], dict(children=[p.propose for p in options[1:]],
                            scores=costs, chosen=i)


def freeze(seed):
    parent, history = cs.train(seed, lock=True, distinct=True)
    selection = tuple(cs.batches(f"{seed}.8", "select", 4))
    programs = {"keep": parent}
    trace = {}
    for arm, writer in zip(ARMS, (parent, cs.START)):
        programs[arm], trace[arm] = contest(parent, writer, seed, selection)
    return programs, dict(seed=seed, parent=parent.propose,
                          rounds=[r["selected"] for r in history], edits=trace)


def run_batch(program, work):
    budget = cs.Meter(16 * len(work))
    rows = cs.rollout(program, work, budget, distinct=True)
    budget.finish()
    return rows


def compare(old, new):
    if not old or len(old) != len(new) or any(
        a.key != b.key or a.scans != b.scans for a, b in zip(old, new)
    ):
        raise ValueError("Unpaired catalogs")
    return dict(**metrics(env.total(new)),
                fixes=sum(a.errors - b.errors for a, b in zip(old, new)
                          if a.errors > b.errors),
                regressions=sum(b.errors - a.errors for a, b in zip(old, new)
                                if a.errors < b.errors))


def study(seed):
    programs, record = freeze(seed)
    results = record["results"] = {}
    for shift in SHIFTS:
        audit = tuple(cs.batches(seed, "audit", 20, shift))
        screen = {k: run_batch(p, audit) for k, p in programs.items()}
        decisions = {k: env.gate(screen["keep"], screen[k]) for k in ARMS}
        # All outcomes are counterfactual, including holds. Never deploy a rule.
        test = tuple(cs.batches(seed, "test", cs.TASKS, shift))
        rows = {k: run_batch(p, test) for k, p in programs.items()}
        result = results[shift] = {"keep": metrics(env.total(rows["keep"]))}
        for k in ARMS:
            result[k] = dict(**compare(rows["keep"], rows[k]), gate=decisions[k])
    return record


def signature(source):
    """All ordered proposal pairs after duplicate replacement, without labels."""
    program = cs.Program(source)
    return tuple(cs.distinct_pair(*cs.propose(program, draw), index)
                 for draw in range(4) for index in range(3))


def novelty(record, arm):
    parent = signature(record["parent"])
    children = {signature(p) for p in record["edits"][arm]["children"]}
    return len(children - {parent})


def report(records):
    if not records or len({r["seed"] for r in records}) != len(records):
        raise ValueError("Need distinct paired runs")
    print("runs", len(records))
    changes = {}
    for k in ARMS:
        counts = [novelty(r, k) for r in records]
        changes[k] = [n > 0 for n in counts]
        print(k, "0/1/2 new behaviors", [counts.count(i) for i in range(3)],
              "same child twice", sum(len(set(r["edits"][k]["children"])) == 1
                                      for r in records),
              "accepted", sum(r["edits"][k]["chosen"] > 0 for r in records))
    diff = [100 * (a - b) for a, b in zip(changes["carry"], changes["reset"])]
    print("any new pair behavior, carry minus reset (pp)", mean(diff), interval(diff))
    for shift in SHIFTS:
        rows = [r["results"][shift] for r in records]
        print(shift)
        for k in ("keep", *ARMS):
            print(k, {m: mean(r[k][m] for r in rows) for m in rows[0][k]
                      if m != "gate"}, "shadow requests",
                  sum(r[k].get("gate", "").startswith("SHADOW") for r in rows))
        for a, b in (("carry", "reset"), ("carry", "keep"), ("reset", "keep")):
            gap = [r[a]["cost"] - r[b]["cost"] for r in rows]
            print(a, "minus", b, mean(gap), interval(gap), "wins/ties/losses",
                  sum(d < 0 for d in gap), gap.count(0), sum(d > 0 for d in gap))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--summary", type=argparse.FileType("r"))
    mode.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.run:
        for seed in SEEDS:
            print(json.dumps(study(seed), separators=(",", ":")), flush=True)
    elif args.summary:
        report([json.loads(line) for line in args.summary])
    else:
        print(json.dumps(study(args.seed), indent=2))
