"""Can an edit invisible to every routing test change the next update?"""
import argparse
from dataclasses import dataclass
import json
from statistics import mean

import code_search as cs
import next_edit as ne
from locked import SHIFTS, metrics
from recursive import interval
import transfer as env

SEEDS = range(7200, 7320)
ARMS = ("carry", "constant", "draw", "reset")


@dataclass(frozen=True)
class Twin:
    """Fixed host intervention on the writer only. Never touches a child."""
    base: cs.Program
    use_draw: bool

    @property
    def evaluate(self):
        return self.base.evaluate

    def emit(self, x, i, noise, n):
        choice = self.base.emit(x, i, noise, n)
        return (choice + 4 * (noise if self.use_draw else 1)) % n


def freeze(seed):
    parent, history = cs.train(seed, lock=True, distinct=True)
    tasks = tuple(cs.batches(f"{seed}.8", "select", 4))
    writers = dict(carry=parent, constant=Twin(parent, False),
                   draw=Twin(parent, True), reset=cs.START)
    # Exhaust raw proposal pairs, before any fallback, labels or scoring.
    for name in ("constant", "draw"):
        for d in range(4):
            if cs.propose(parent, d) != cs.propose(writers[name], d):
                raise ValueError("Twin changed routing")
    programs, edits = {"keep": parent}, {}
    for name, writer in writers.items():
        programs[name], edits[name] = ne.contest(parent, writer, seed, tasks)
    return programs, dict(seed=seed, parent=parent.propose, edits=edits,
                          rounds=[r["selected"] for r in history])


def study(seed):
    programs, record = freeze(seed)
    results = record["results"] = {}
    for shift in SHIFTS:
        audit = tuple(cs.batches(seed, "audit", 20, shift))
        screen = {k: ne.run_batch(p, audit) for k, p in programs.items()}
        gates = {k: env.gate(screen["keep"], screen[k]) for k in ARMS}
        test = tuple(cs.batches(seed, "test", cs.TASKS, shift))
        original = ne.run_batch(programs["keep"], test)
        rows = results[shift] = dict(keep=metrics(env.total(original)),
                                    scans=env.total(original).scans)
        for k in ARMS:
            rows[k] = dict(**ne.compare(original, ne.run_batch(programs[k], test)),
                           gate=gates[k])
    return record


def report(records):
    if [r["seed"] for r in records] != list(SEEDS):
        raise ValueError("Expected the complete ordered seed set")
    print("writer / distinct children / novel proposal / accepted / changed winner vs carry")
    for k in ARMS:
        edits = [r["edits"][k] for r in records]
        print(k, sum(len(set(t["children"])) == 2 for t in edits),
              sum(ne.novelty(r, k) > 0 for r in records),
              sum(t["chosen"] != 0 for t in edits),
              sum(winner(r, k) != winner(r, "carry") for r in records))
    for label, fn in (
        ("distinct", lambda r, k: len(set(r["edits"][k]["children"])) == 2),
        ("novel", lambda r, k: ne.novelty(r, k) > 0),
    ):
        for ref in ("carry", "constant"):
            delta = [100 * (fn(r, "draw") - fn(r, ref)) for r in records]
            print(label, "draw minus", ref, "pp", round(mean(delta), 2), interval(delta))
    print("audit holds across conditions and writers",
          sum(r["results"][s][k]["gate"].startswith("HOLD:")
              for r in records for s in SHIFTS for k in ARMS))
    for shift in SHIFTS:
        rows = [r["results"][shift] for r in records]
        print(shift, "mean scans", mean(r["scans"] for r in rows))
        for k in ("keep", *ARMS):
            print(k, "cost/reviews/errors", *[
                round(mean(r[k][m] for r in rows), 3)
                for m in ("cost", "reviews", "errors")
            ], "wrong-route holds", sum(r[k].get("gate") == "HOLD: wrong route"
                                        for r in rows) if k in ARMS else "n/a")
        for ref in ("carry", "constant", "reset", "keep"):
            d = [r["draw"]["cost"] - r[ref]["cost"] for r in rows]
            print("draw minus", ref, round(mean(d), 2), interval(d),
                  "wins/ties/losses", sum(x < 0 for x in d), d.count(0),
                  sum(x > 0 for x in d))


def winner(record, arm):
    e = record["edits"][arm]
    return [record["parent"], *e["children"]][e["chosen"]]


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
