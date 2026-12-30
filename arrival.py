"""Move part of a fixed warehouse audit to the supplier's first delivery."""
import argparse
import json
from pathlib import Path
from statistics import mean

import code_search as cs
import transfer as env
from recursive import interval

SEEDS = range(12300, 12500)
ARMS = ("recursive", "fixed", "channel")
TIMES = (0, 8, 16, 32)
AUDIT = 160
TEST = 512


def frozen(seed):
    """Replay training using only selection data. No archived outcomes as inputs."""
    return {name: cs.train(seed, carry=carry, lock=True, distinct=True)[0]
            for name, carry in (("recursive", True), ("fixed", False))}


def block(seed, split, size):
    """Hold build data and visible inputs fixed. Change only future labels."""
    if split not in ("audit", "test") or size <= 0 or size % 8:
        raise ValueError("Expected complete evaluation tasks")
    stable, hidden = [list(cs.batches(f"arrival.{seed}", split, size // 8, shift))
                      for shift in ("stable", "hidden")]
    for a, b in zip(stable, hidden, strict=True):
        if a.draw != b.draw or any(x.feed != y.feed or x.key != y.key
                                 for x, y in zip(a.future, b.future, strict=True)):
            raise ValueError("Visible supplier data changed")
    # Deliberately discard all new-regime build examples. Routing gets no alert.
    return stable, [c for task in hidden for c in task.future]


def decisions(program, tasks):
    meter = cs.Meter(16 * len(tasks))
    actions = []
    for i, task in enumerate(tasks):
        if program is None:
            # Favorable control. Refuse a conflict instead of taking a fallback.
            for feed in task.future:
                f = feed.channel
                actions.append(None if f in feed.conflicts else f)
        else:
            policy = cs.trial(program, task, meter, distinct=True, index=i)
            actions.extend(env.plan(feed, policy)[0] for feed in task.future)
    if program is not None:
        meter.finish()
    return actions


def pair(program, data):
    tasks, changed = data
    # Send only old build examples and unlabeled feeds across the boundary.
    inputs = [cs.Batch(t.build, tuple(c.feed for c in t.future), t.draw) for t in tasks]
    actions = decisions(program, inputs)
    before = [c for task in tasks for c in task.future]
    return tuple([env.measure(c, action) for c, action in zip(block, actions, strict=True)]
                 for block in (before, changed))


def window(pair_rows, n):
    old, new = pair_rows
    if n not in TIMES or len(old) != AUDIT or len(new) != AUDIT:
        raise ValueError("Invalid audit window")
    return old[:AUDIT-n] + new[AUDIT-n:]


def veto_only(base, candidate):
    """The last 16 labels can stop a request, never create one."""
    if len(base) != AUDIT or len(candidate) != AUDIT:
        raise ValueError("Missing audit observations")
    if len({a.key for a in base}) != AUDIT or any(
            a.key != b.key or a.scans != b.scans or a.scans <= 0
            for a, b in zip(base, candidate)):
        raise ValueError("Unpaired audit")
    prior = env.gate(base[:144], candidate[:144])
    if any(row.errors for row in candidate[144:]):
        return "HOLD: arrival error"
    return prior


def screen(programs, data):
    baseline = pair(cs.START, data)
    result = {}
    for name, program in programs.items():
        candidate = pair(program, data)
        result[name] = {}
        for n in TIMES:
            rows = window(candidate, n)
            base = window(baseline, n)
            a, b = env.total(base), env.total(rows)
            result[name][str(n)] = dict(errors=b.errors, reference_errors=a.errors,
                cost=b.loss(), reference_cost=a.loss(), decision=env.gate(base, rows))
            if n in (0, 16):
                result[name][str(n)]["veto"] = veto_only(base, rows)
    return result


def study(seed):
    programs = dict(frozen(seed), channel=None)
    gates = screen(programs, block(seed, "audit", AUDIT))
    data = block(seed, "test", TEST)
    results = {}
    for name, program in programs.items():
        old, new = map(env.total, pair(program, data))
        if (old.scans, old.reviews, old.patches) != (new.scans, new.reviews, new.patches):
            raise ValueError("Different decisions across worlds")
        results[name] = dict(audits=gates[name], reviews=old.reviews,
                             patches=old.patches, stable=old.errors, hidden=new.errors)
    return dict(seed=seed, scans=old.scans, results=results)


def allowed(row, n, rule="decision"):
    return row["audits"][str(n)][rule] == "SHADOW ONLY: human approval needed"


def report(records):
    if [r["seed"] for r in records] != list(SEEDS):
        raise ValueError("Expected both blocks in seed order")
    print("200 runs, 160 audit catalogs, 512 future catalogs per run")
    print("mean manual cost", 2 * mean(r["scans"] for r in records))
    for name in ARMS:
        rows = [r["results"][name] for r in records]
        print(name, "shadow requests", [sum(allowed(r, n) for r in rows) for n in TIMES])
        for rule in ("decision", "veto"):
            print(rule, "old and fresh requests, lost, gained",
                  *[sum(allowed(r, n, rule) for r in rows) for n in (0, 16)],
                  sum(allowed(r, 0, rule) and not allowed(r, 16, rule) for r in rows),
                  sum(not allowed(r, 0, rule) and allowed(r, 16, rule) for r in rows))
        print("mean errors stable/hidden", mean(r["stable"] for r in rows),
              mean(r["hidden"] for r in rows))
        print("stable/hidden excess cost vs manual", *[
            mean(2 * (r["reviews"] - s["scans"]) + 5 * r["patches"] + 80 * r[k]
                 for r, s in zip(rows, records)) for k in ("stable", "hidden")])
        print("review share", sum(r["reviews"] for r in rows) / sum(s["scans"] for s in records))
        diff = [100 * (allowed(r, 0) - allowed(r, 16)) for r in rows]
        print("fewer requests with 16, percentage points", mean(diff), interval(diff))
        for n in (0, 16):
            passed = [r for r in rows if allowed(r, n)]
            print(n, "passed then erred stable/hidden", *[
                sum(r[k] > 0 for r in passed) for k in ("stable", "hidden")],
                "hidden errors among passes", sum(r["hidden"] for r in passed))
    for condition in ("stable", "hidden"):
        gaps = []
        for s in records:
            a, b = (s["results"][k] for k in ("recursive", "fixed"))
            gaps.append(80 * (a[condition] - b[condition]) + 2 * (a["reviews"] - b["reviews"])
                        + 5 * (a["patches"] - b["patches"]))
        print(condition, "recursive minus fixed", mean(gaps), interval(gaps))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run", action="store_true")
    group.add_argument("--seed", type=int)
    group.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    if args.run:
        for seed in SEEDS:
            print(json.dumps(study(seed), separators=(",", ":")), flush=True)
    elif args.summary:
        with Path(__file__).with_name("arrival.jsonl").open() as src:
            report([json.loads(line) for line in src])
    else:
        print(json.dumps(study(args.seed), indent=2))
