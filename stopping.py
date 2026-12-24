"""Stop or revert? Offline comparison on fresh transfer.py workloads."""

import argparse
import json
from pathlib import Path
from random import Random
from statistics import mean

import transfer as sim

ROOT = Path(__file__).resolve().parent
RULES = json.loads((ROOT / "stopping_rules.json").read_text())
FIRST, LAST = RULES["training_seeds"]
SHIFTS = ("stable", "rotated", "hidden")
ARMS = ("eight", "four", "stop", "rollback")


def stop_at(gains):
    """Consume validation gains in order. Never inspect a later round to stop."""
    rule = RULES["operations"]
    recent = []
    for i, gain in enumerate(gains, 1):
        if type(gain) is not int or gain < 0:
            raise ValueError("Expected nonnegative realized gains")
        recent.append(gain)
        if i >= 4 and max(recent[-rule["patience"] :]) < rule["threshold"]:
            return i
        if i == 7:
            return 8
    raise ValueError("Missing validation rounds")


def rollback(errors, cost, harms):
    r = RULES["safety"]
    if any(type(n) is not int for n in (errors, cost, harms)) or harms < 0:
        raise ValueError("Invalid shadow counts")
    return (
        errors >= r["excess_errors"]
        or cost >= r["excess_cost"]
        or harms >= r["new_harms"]
    )


def shadow(seed, shift):
    # Use a disjoint seed namespace for observation. Selection uses seed*100 + g.
    return tuple(sim.sample("select", 160, shift, seed + RULES["shadow_offset"]))


def observe(tasks, four, eight):
    if len(tasks) != 160 or len({x.key for x in tasks}) != 160:
        raise ValueError("Incomplete or duplicate shadow batch")
    a, b = sim.score(tasks, four), sim.score(tasks, eight)
    x, y = sim.total(a), sim.total(b)
    return [
        y.errors - x.errors,
        y.loss() - x.loss(),
        sum(n.errors > o.errors for o, n in zip(a, b)),
    ]


def plan(seed):
    eight, trace = sim.train(seed)
    gains = [
        t["select_loss"][0] - t["select_loss"][1] if t["accepted"] else 0
        for t in trace[:7]
    ]
    stop = stop_at(gains)
    four = trace[3]["after"]
    observations = {k: observe(shadow(seed, k), four, eight) for k in SHIFTS}
    return dict(
        seed=seed,
        gains=gains,
        stop=stop,
        four=four,
        eight=eight,
        early=trace[stop - 1]["after"],
        shadow=observations,
        rollback={k: rollback(*v) for k, v in observations.items()},
    )


def evaluate(p, shift):
    """Freeze every arm before looking at audit or test rows."""
    seed = p["seed"]
    chosen = {
        "eight": p["eight"],
        "four": p["four"],
        "stop": p["early"],
        "rollback": p["four"] if p["rollback"][shift] else p["eight"],
    }
    audit = tuple(sim.sample("audit", 160, shift, seed))
    tasks = tuple(sim.sample("test", 400, shift, seed))
    fixed = sim.score(audit, sim.BASE)
    base = sim.score(tasks, p["eight"])
    baseline = sim.total(base)
    result = {}
    cache = {}
    for arm, policy in chosen.items():
        if policy not in cache:
            check = sim.score(audit, policy)
            release = sim.gate(fixed, check)
            rows = sim.score(tasks, policy)
            total = sim.total(rows)
            cache[policy] = dict(
                cost=total.loss(),
                reviews=total.reviews,
                errors=total.errors,
                saving=sim.delta(baseline, total),
                new_harms=sum(b.errors > a.errors for a, b in zip(base, rows)),
                audit_errors=sim.total(check).errors,
                decision=release,
            )
        result[arm] = cache[policy]
    return dict(scans=baseline.scans, manual=baseline.scans * 2, arms=result)


def study(seed):
    p = plan(seed)
    return dict(**p, outcomes={shift: evaluate(p, shift) for shift in SHIFTS})


def interval(values):
    rng = Random(724)
    estimates = sorted(
        sum(rng.choices(values, k=len(values))) / len(values) for _ in range(5000)
    )
    return [round(estimates[124], 2), round(estimates[4874], 2)]


def report(records):
    print(
        "Runs",
        len(records),
        "| stops before round 8",
        sum(p["stop"] < 8 for p in records),
        "| total rounds",
        sum(p["stop"] for p in records),
        "vs",
        8 * len(records),
    )
    print("Scans per scenario", sum(p["outcomes"]["stable"]["scans"] for p in records))
    for shift in SHIFTS:
        print(
            "\n",
            shift,
            "| rollbacks",
            sum(p["rollback"][shift] for p in records),
            "| manual mean",
            mean(p["outcomes"][shift]["manual"] for p in records),
        )
        for arm in ARMS:
            rows = [p["outcomes"][shift]["arms"][arm] for p in records]
            savings = [r["saving"] for r in rows]
            passed = [r for r in rows if r["decision"].startswith("SHADOW")]
            print(
                arm,
                "mean cost",
                round(mean(r["cost"] for r in rows), 2),
                "saving",
                round(mean(savings), 2),
                interval(savings),
                "wins/ties/losses",
                sum(x > 0 for x in savings),
                savings.count(0),
                sum(x < 0 for x in savings),
                "errors",
                sum(r["errors"] for r in rows),
                "reviews",
                sum(r["reviews"] for r in rows),
                "new harms",
                sum(r["new_harms"] for r in rows),
                "holds",
                sum(r["decision"].startswith("HOLD") for r in rows),
                "shadow passes with later errors",
                sum(r["errors"] > 0 for r in passed),
                "costlier than manual",
                sum(
                    r["cost"] > p["outcomes"][shift]["manual"]
                    for r, p in zip(rows, records)
                ),
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--recompute", action="store_true", help="Regenerate and check all records"
    )
    group.add_argument("--seed", type=int, help="Run one fresh eight-round comparison")
    args = parser.parse_args()
    if args.seed is not None:
        if not 0 <= args.seed < 90000:
            parser.error("Choose a seed between 0 and 89999")
        print(json.dumps(study(args.seed), indent=2))
        return
    records = [
        json.loads(line)
        for line in (ROOT / "stopping-results.jsonl").read_text().splitlines()
    ]
    if [p["seed"] for p in records] != list(range(FIRST, LAST + 1)):
        raise ValueError("Incomplete or unordered run set")
    if args.recompute:
        for p in records:
            new = json.loads(json.dumps(study(p["seed"])))
            if new != p:
                raise ValueError(f"Mismatch for seed {p['seed']}")
        print("All records reproduced.")
    report(records)


if __name__ == "__main__":
    main()
