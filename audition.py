"""Does an editor's successful repair transfer to a fresh mutation draw?"""
import argparse
import json
from pathlib import Path
from statistics import mean

import arrival
import code_search as cs
from locked import metrics
from next_edit import contest
from recursive import interval
import transfer as env

SEEDS = range(16100, 16220)
CHECKPOINTS = (0, 4, 8)
ARMS = ("repair", "direct", "original", "latest")
CONDITIONS = ("repeat", "fresh")
SHIFTS = ("stable", "hidden", "rotated")


def audition(seed):
    _, history = cs.train(seed, lock=True, distinct=True)
    path = [cs.START] + [cs.Program(**h["programs"][h["selected"]]) for h in history]
    selection = tuple(cs.batches(f"cast.{seed}", "select", 4))
    validation = tuple(cs.batches(f"judge.{seed}", "select", 4))
    meter = cs.Meter(2 * len(CHECKPOINTS) * 96)

    def score(program):
        rows = cs.rollout(program, validation, meter, training=True, distinct=True)
        return env.total(rows).loss()

    scores = {}
    for i in CHECKPOINTS:
        winner, event = contest(cs.START, path[i], f"draw.{seed}", selection)
        scores[i] = dict(edit=event, direct=score(path[i]), repair=score(winner))
    meter.finish()
    picks = {arm: min(CHECKPOINTS, key=lambda i: scores[i][arm])
             for arm in ("repair", "direct")}
    picks.update(original=0, latest=8)
    writers = {k: path[i] for k, i in picks.items()}
    rounds = [dict(winner=p.propose, costs=h["losses"], index=h["selected"])
              for p, h in zip(path[1:], history, strict=True)]
    return writers, dict(seed=seed, rounds=rounds, scores=scores, picks=picks)


def freeze(seed):
    """Use exactly the same new warehouse cases in both conditions."""
    writers, record = audition(seed)
    selection = tuple(cs.batches(f"local.{seed}", "select", 4))
    programs = {}
    record["edits"] = {}
    for condition, tag in zip(CONDITIONS, ("draw", "reroll"), strict=True):
        programs[condition] = {}
        events = record["edits"][condition] = {}
        for arm, writer in writers.items():
            program, events[arm] = contest(cs.START, writer, f"{tag}.{seed}", selection)
            programs[condition][arm] = program
    return programs, record


def outcomes(seed, split, size, programs):
    tag = f"audition.{seed}"
    matched = arrival.block(tag, split, size)
    rotated = list(cs.batches(f"arrival.{tag}", split, size // 8, "rotated"))
    changed = (rotated, [case for task in rotated for case in task.future])
    # Reuse identical programs' offline measurements across counterfactuals.
    return {p: dict(zip(SHIFTS, (*arrival.pair(p, matched), arrival.pair(p, changed)[0]),
                        strict=True)) for p in programs}


def study(seed):
    programs, record = freeze(seed)
    distinct = {cs.START} | {p for group in programs.values() for p in group.values()}
    audit = outcomes(seed, "audit", 160, distinct)
    gates = {p: {s: env.gate(audit[cs.START][s], audit[p][s]) for s in SHIFTS}
             for p in distinct}
    test = outcomes(seed, "test", 512, distinct)
    record["results"] = {
        s: {mode: {arm: dict(**metrics(env.total(test[p][s])), gate=gates[p][s])
                   for arm, p in group.items()} for mode, group in programs.items()}
        for s in SHIFTS}
    record["scans"] = env.total(test[cs.START]["stable"]).scans
    return record


def example(record):
    print("Seed", record["seed"], "· stable suppliers · 512 test catalogs")
    for key, row in record["scores"].items():
        print("round", key, "direct", row["direct"], "repair", row["repair"])
    print("Selected rounds", record["picks"])
    for mode in CONDITIONS:
        group = record["results"]["stable"][mode]
        for arm in ARMS[:2]:
            row = group[arm]
            print(mode, arm, "cost", row["cost"], "errors", row["errors"], row["gate"])
        print("repair minus direct", group["repair"]["cost"] - group["direct"]["cost"])


def report(records):
    if [r["seed"] for r in records] != list(SEEDS):
        raise ValueError("Expected all paired seeds in order")
    print("120 paired runs. Negative cost differences favor the first selector.")
    for arm in ARMS[:2]:
        print(arm, "picks 0/4/8", [sum(r["picks"][arm] == n for r in records)
                                   for n in CHECKPOINTS])
    print("different picks", sum(r["picks"]["repair"] != r["picks"]["direct"]
                                 for r in records))
    print("repair ties across all checkpoints",
          sum(len({v["repair"] for v in r["scores"].values()}) == 1 for r in records))
    print("repair pick kept unedited program during audition",
          sum(not r["scores"][str(r["picks"]["repair"])]["edit"]["chosen"] for r in records))
    print("mean scans", mean(r["scans"] for r in records))
    for shift in SHIFTS:
        gaps = {}
        for mode in CONDITIONS:
            rows = [r["results"][shift][mode] for r in records]
            for arm in ARMS:
                print(shift, mode, arm, "cost, errors, reviews, patches, requests",
                      *[round(mean(x[arm][m] for x in rows), 4)
                        for m in ("cost", "errors", "reviews", "patches")],
                      sum(x[arm]["gate"].startswith("SHADOW") for x in rows))
            for other in ARMS[1:]:
                d = [x["repair"]["cost"] - x[other]["cost"] for x in rows]
                print("repair minus", other, round(mean(d), 2), interval(d),
                      "W/T/L", sum(x < 0 for x in d), d.count(0), sum(x > 0 for x in d))
                if other == "direct":
                    gaps[mode] = d
        change = [a-b for a, b in zip(gaps["fresh"], gaps["repeat"], strict=True)]
        print("fresh minus repeat gap", round(mean(change), 2), interval(change))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--seed", type=int)
    options.add_argument("--example", action="store_true")
    options.add_argument("--run", action="store_true")
    options.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    if args.run:
        for seed in SEEDS:
            print(json.dumps(study(seed), separators=(",", ":")), flush=True)
    elif args.example:
        example(study(16155))
    elif args.summary:
        with Path(__file__).with_name("audition.jsonl").open() as src:
            report([json.loads(line) for line in src])
    else:
        print(json.dumps(study(args.seed), indent=2))
