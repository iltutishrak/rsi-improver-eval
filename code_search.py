"""Symbolic self-editing under a fixed external catalog budget."""

import argparse
from dataclasses import dataclass
from collections import Counter
from random import Random
from statistics import mean
import json

import transfer as env
from editor_vm import Program, write
from recursive import offset_policy, interval

START = Program()
ROUNDS = 8
SIZE = 8
TASKS = 64
SHIFTS = ("stable", "rotated", "hidden")


@dataclass
class Meter:
    left: int

    def charge(self, count):
        if count <= 0 or count > self.left:
            raise ValueError("Evaluation budget exhausted")
        self.left -= count

    def finish(self):
        if self.left:
            raise ValueError("Unused evaluations")


@dataclass(frozen=True)
class Batch:
    build: tuple
    future: tuple
    draw: int


def batches(key, split, count, shift="stable", size=SIZE):
    for i in range(count):
        tag = f"vm.{split}.{key}.{i}"
        build = tuple(env.sample("build", size, shift, tag, wide=True))
        future = tuple(env.sample(split, SIZE, shift, tag, wide=True))
        yield Batch(build, future, Random(tag).randrange(4))


def propose(editor, draw):
    first, second = [
        tuple(editor.emit(channel, i, draw, 4) for channel in range(4))
        for i in range(2)
    ]
    # The runner charges duplicate attempts too. No free retries.
    return first, second


def distinct_pair(first, second, index):
    """Repair a duplicate mapping before either query. Never inspect a label."""
    if first == second:
        second = tuple((family + 1 + index % 3) % 4 for family in first)
    return first, second


def trial(editor, batch, meter, full=False, *, distinct=False, index=0):
    policies = (
        [offset_policy(i) for i in range(4)] if full else propose(editor, batch.draw)
    )
    if distinct and not full:
        policies = distinct_pair(*policies, index)
    return choose(editor, batch, policies, meter)


def choose(editor, batch, policies, meter):
    meter.charge(len(policies) * len(batch.build))
    results = [env.total(env.score(batch.build, p)) for p in policies]
    winner = min(range(len(results)), key=lambda i: editor.value(results[i]))
    return policies[winner]


def rollout(editor, batches, meter, full=False, training=False, *, distinct=False):
    rows = []
    for index, batch in enumerate(batches):
        chosen = trial(editor, batch, meter, full, distinct=distinct, index=index)
        if training:
            meter.charge(len(batch.future))
        rows.extend(env.score(batch.future, chosen))
    return rows


def train(seed, carry=True, *, lock=False, distinct=False):
    parent = START
    history = []
    meter = Meter(2304)
    for g in range(ROUNDS):
        key = f"{seed}.{g}"
        controller = parent if carry else START
        rng = Random("writer." + key)
        children = [write(parent, controller, rng, lock=lock) for _ in range(2)]
        candidates = [parent] + children
        if lock and any(p.evaluate != START.evaluate for p in candidates):
            raise ValueError("Scoring rule changed")
        work = list(batches(key, "select", 4))
        rows = [
            env.total(rollout(p, work, meter, training=True, distinct=distinct))
            for p in candidates
        ]
        scores = [controller.value(r) for r in rows]
        winner = scores.index(min(scores))
        replay = Random("writer." + key)
        original = [write(parent, START, replay, lock=lock) for _ in range(2)]
        history.append(
            dict(
                round=g + 1,
                controller=vars(controller),
                programs=[vars(c) for c in candidates],
                scores=scores,
                losses=[r.loss() for r in rows],
                errors=[r.errors for r in rows],
                selected=winner,
                writer_diff=set(original) != set(children),
                frozen_choice=min(range(3), key=lambda i: rows[i].loss()),
                remaining=meter.left,
            )
        )
        parent = candidates[winner]
    meter.finish()
    return parent, history


def audit(seed, shift, policy, *, distinct=False):
    if type(policy) is not Program:
        raise ValueError("Only validated code is accepted")
    frozen = Program(policy.propose, policy.evaluate)
    data = list(batches(seed, "audit", 20, shift))
    a = rollout(START, data, Meter(320))
    b = rollout(frozen, data, Meter(320), distinct=distinct)
    return env.gate(a, b)


def compare(seed):
    champion, history = train(seed)
    frozen, _ = train(seed, False)
    policies = {
        "recursive": champion,
        "frozen": frozen,
        "fixed": START,
        "generator": Program(champion.propose),
        "evaluator": Program(evaluate=champion.evaluate),
    }
    for shift in SHIFTS:
        decision = audit(seed, shift, champion)
        work = list(batches(seed, "test", TASKS, shift, 13))
        short = [Batch(b.build[:SIZE], b.future, b.draw) for b in work]
        results = {}
        for name, policy in policies.items():
            meter = Meter(1024)
            results[name] = env.total(rollout(policy, short, meter))
            meter.finish()
        meter = Meter(3328)
        results["exhaustive"] = env.total(rollout(START, work, meter, full=True))
        meter.finish()
        # Post-hoc diagnostic: what if a domain expert supplied offset zero?
        # No build queries or search. Charge the same held-out outcomes.
        results["expert"] = env.total(
            row for batch in work for row in env.score(batch.future, offset_policy(0))
        )
        yield shift, results, decision, history


def report(runs):
    histories = [h for s, _, _, h in runs if s == "stable"]
    edits = [t for h in histories for t in h]
    print(
        "rounds, accepted, different children, changed winners",
        len(edits),
        sum(t["selected"] != 0 for t in edits),
        sum(t["writer_diff"] for t in edits),
        sum(t["selected"] != t["frozen_choice"] for t in edits),
    )
    finals = [Program(**h[-1]["programs"][h[-1]["selected"]]) for h in histories]
    print(
        "changed proposal, evaluation, both",
        sum(p.propose != START.propose for p in finals),
        sum(p.evaluate != START.evaluate for p in finals),
        sum(
            p.propose != START.propose and p.evaluate != START.evaluate for p in finals
        ),
    )
    eligible = [
        seed_index
        for seed_index in range(len(histories))
        if all(
            row[2].startswith("SHADOW ONLY")
            for row in runs[seed_index * 3 : seed_index * 3 + 3]
        )
    ]
    print("eligible across all shifts", len(eligible))
    for shift in SHIFTS:
        groups = [(rows, gate) for s, rows, gate, _ in runs if s == shift]
        print(shift, Counter(g for _, g in groups))
        print(
            "arm | mean loss, errors, reviews | savings versus arm, paired interval, W/T/L"
        )
        for name in groups[0][0]:
            rows = [x[name] for x, _ in groups]
            delta = [x[name].loss() - x["recursive"].loss() for x, _ in groups]
            print(
                name,
                *(
                    round(mean(f(r) for r in rows), 2)
                    for f in (
                        lambda r: r.loss(),
                        lambda r: r.errors,
                        lambda r: r.reviews,
                    )
                ),
                round(mean(delta), 2),
                interval(delta),
                sum(d > 0 for d in delta),
                delta.count(0),
                sum(d < 0 for d in delta),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=400)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument(
        "--jsonl",
        action="store_true",
        help="Emit paired per-seed results instead of summary",
    )
    args = parser.parse_args()
    if args.trace and args.jsonl:
        parser.error("Use trace and JSONL separately")
    if not 1 <= args.runs <= 100:
        parser.error("Choose 1 to 100 runs")
    runs = []
    for seed in range(args.seed, args.seed + args.runs):
        rows = list(compare(seed))
        if args.trace:
            print(json.dumps(rows[0][-1], indent=2))
        if args.jsonl:
            for shift, arms, decision, _ in rows:
                print(
                    json.dumps(
                        dict(
                            seed=seed,
                            shift=shift,
                            audit=decision,
                            arms={
                                k: dict(
                                    loss=r.loss(),
                                    errors=r.errors,
                                    reviews=r.reviews,
                                    patches=r.patches,
                                    scans=r.scans,
                                )
                                for k, r in arms.items()
                            },
                        )
                    )
                )
        runs.extend(rows)
    if not args.jsonl:
        report(runs)
