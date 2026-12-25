"""Remove training while preserving the host's duplicate replacement."""
import json
import sys
from statistics import mean

import code_search as cs
from locked import metrics, SHIFTS
from recursive import interval
import transfer as env

IDENTITY = cs.Program("x")
SEEDS = range(2500, 2600)


def study(seed):
    editor, history = cs.train(seed, lock=True, distinct=True)
    arms = {
        "trained": (editor, 8),
        "identity": (IDENTITY, 8),
        "expanded": (IDENTITY, 26),
        "initial": (cs.START, 8),
        "exhaustive": (cs.START, 13),
    }
    trials = {}
    for shift in SHIFTS:
        gates = {
            name: cs.audit(seed, shift, program, distinct=True)
            for name, program in (("trained", editor), ("identity", IDENTITY))
        }
        work = list(cs.batches(seed, "test", cs.TASKS, shift, 26))
        results = {}
        for name, (program, size) in arms.items():
            full = name == "exhaustive"
            tasks = [cs.Batch(b.build[:size], b.future, b.draw) for b in work]
            meter = cs.Meter(3328 if full or size == 26 else 1024)
            rows = cs.rollout(program, tasks, meter, full=full, distinct=True)
            meter.finish()
            results[name] = metrics(env.total(rows))
        trials[shift] = dict(gates=gates, results=results)
    return dict(seed=seed, editor=editor.propose,
                rounds=[r["selected"] for r in history], trials=trials)


def summary(records):
    for shift in SHIFTS:
        cases = [r["trials"][shift] for r in records]
        print(shift, "audit holds", {
            arm: sum(c["gates"][arm].startswith("HOLD") for c in cases)
            for arm in ("trained", "identity")
        })
        for arm in cases[0]["results"]:
            rows = [c["results"][arm] for c in cases]
            gaps = [r["cost"] - c["results"]["trained"]["cost"]
                    for r, c in zip(rows, cases)]
            print(arm, {key: mean(r[key] for r in rows) for key in rows[0]},
                  "extra vs trained", mean(gaps), interval(gaps),
                  "wins/ties", sum(g < 0 for g in gaps), gaps.count(0))


if __name__ == "__main__":
    if sys.argv[1:] == ["--run"]:
        for seed in SEEDS:
            print(json.dumps(study(seed)), flush=True)
    elif len(sys.argv) == 2:
        with open(sys.argv[1]) as data:
            summary([json.loads(line) for line in data])
    else:
        raise SystemExit("Pass --run or the saved JSONL path")
