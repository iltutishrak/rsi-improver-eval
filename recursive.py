"""Can an editor improve its own proposal and evaluation policy?"""

from dataclasses import dataclass
from collections import Counter
from statistics import mean
from random import Random
import argparse
import json

import transfer as env

PRICES = (20, 40, 80, 160, 320)
ROUNDS = 8
BLOCK = 8
TEST = 64


@dataclass(frozen=True)
class Editor:
    # -1 draws two at random. Otherwise try a favorite and one random alternative.
    favorite: int = -1
    price: int = 80

    def __post_init__(self):
        if type(self.favorite) is not int or self.favorite not in range(-1, 4):
            raise ValueError("Invalid proposal rule")
        if type(self.price) is not int or self.price not in PRICES:
            raise ValueError("Invalid evaluator")


START = Editor()


def generate(editor, rng):
    if editor.favorite == -1:
        return rng.sample(range(4), 2)
    return [editor.favorite, rng.choice([i for i in range(4) if i != editor.favorite])]


def evaluate(editor, rows):
    return min(range(len(rows)), key=lambda i: rows[i].loss(error=editor.price))


def mutations(parent, rng):
    """Four operators available to the editor when editing itself."""
    favorite = rng.choice([i for i in range(-1, 4) if i != parent.favorite])
    price = rng.choice([p for p in PRICES if p != parent.price])
    return (
        Editor(favorite, parent.price),
        Editor(parent.favorite, price),
        Editor(favorite, price),
        Editor(rng.randrange(-1, 4), rng.choice(PRICES)),
    )


def offset_policy(offset):
    return tuple((channel + offset) % 4 for channel in range(4))


def block(split, seed, shift, size=BLOCK):
    """Precompute fixed route outcomes. The editor receives only queried counts."""
    cases = tuple(env.sample(split, size, shift, seed, wide=True))
    return tuple(env.score(cases, offset_policy(i)) for i in range(4))


def repair(editor, data, draw):
    build, unseen = data
    choices = generate(editor, Random(draw))
    evidence = [env.total(build[i]) for i in choices]
    chosen = choices[evaluate(editor, evidence)]
    return unseen[chosen]


def play(editor, tasks):
    return [row for data, draw in tasks for row in repair(editor, data, draw)]


def tasks(seed, count, split, shift="stable"):
    return [
        (
            (
                block("build", f"{split}.{seed}.{i}", shift),
                block(split, f"{split}.{seed}.{i}", shift),
            ),
            f"draw.{seed}.{i}",
        )
        for i in range(count)
    ]


def evolve(seed, recursive=True):
    parent = START
    trace = []
    for g in range(ROUNDS):
        key = f"{seed}.{g}"
        controller = parent if recursive else START
        menu = mutations(parent, Random("mutate." + key))
        indices = generate(controller, Random("propose." + key))
        candidates = [parent] + [menu[i] for i in indices]
        training = tasks(key, 4, "select")
        results = [env.total(play(c, training)) for c in candidates]
        selected = evaluate(controller, results)
        # Replay the original controller on this same menu and evidence.
        # These diagnostics consume no additional catalog labels.
        original = generate(START, Random("propose." + key))
        trace.append(
            dict(
                round=g + 1,
                controller=vars(controller),
                operators=indices,
                changed_menu=set(original) != set(indices),
                external_losses=[r.loss() for r in results],
                frozen_choice=evaluate(START, results),
                candidates=[vars(c) for c in candidates],
                errors=[r.errors for r in results],
                scores=[r.loss(error=controller.price) for r in results],
                selected=selected,
            )
        )
        parent = candidates[selected]
    return parent, trace


# A decision costs two BLOCK-sized trials and one BLOCK-sized rollout.
# Charge all three, including rejected challengers. Audit is a separate screen.
TRAIN_COST = ROUNDS * 3 * 4 * 3 * BLOCK
BUDGET = TRAIN_COST + TEST * 2 * BLOCK
FIXED_SIZE = BUDGET // (TEST * 4)


def exhaustive(test):
    rows = []
    for build, unseen in (data for data, _ in test):
        evidence = [env.total(group) for group in build]
        rows.extend(unseen[evaluate(START, evidence)])
    return rows


def screen(seed, policy, shift):
    # The caller can only submit a policy. Reconstruct a plain value, run our
    # own routes and labels, and never trust a self-reported score.
    if type(policy) is not Editor:
        raise ValueError("Expected a policy")
    frozen = Editor(policy.favorite, policy.price)
    audit = tasks(seed, 20, "audit", shift)
    return env.gate(play(START, audit), play(frozen, audit))


def compare(seed):
    learned, trace = evolve(seed)
    tuned, _ = evolve(seed, False)
    policies = {
        "fixed": START,
        "tuned": tuned,
        "recursive": learned,
        "generator": Editor(learned.favorite),
        "evaluator": Editor(-1, learned.price),
    }
    for shift in ("stable", "rotated", "hidden"):
        decision = screen(seed, learned, shift)
        test = tasks(seed, TEST, "test", shift)
        # Same first eight build catalogs. Spend the training credit on
        # five extra examples per offset and enumerate all four offsets.
        full = [
            ((block("build", f"test.{seed}.{i}", shift, FIXED_SIZE), data[1]), draw)
            for i, (data, draw) in enumerate(test)
        ]
        results = {k: env.total(play(p, test)) for k, p in policies.items()}
        results["exhaustive"] = env.total(exhaustive(full))
        yield shift, results, trace, decision


def interval(values):
    rng = Random(113)
    sims = sorted(mean(rng.choices(values, k=len(values))) for _ in range(5000))
    return round(sims[124], 2), round(sims[4874], 2)


def report(runs):
    history = [row for shift, _, trace, _ in runs if shift == "stable" for row in trace]
    print(
        "rounds, accepted, different proposal sets, different winners",
        len(history),
        sum(row["selected"] != 0 for row in history),
        sum(row["changed_menu"] for row in history),
        sum(row["selected"] != row["frozen_choice"] for row in history),
    )
    for shift in ("stable", "rotated", "hidden"):
        pairs = [
            (results, decision)
            for regime, results, _, decision in runs
            if regime == shift
        ]
        print(shift, Counter(decision for _, decision in pairs))
        print(
            "arm | mean loss, errors, reviews | savings vs arm, paired interval, W/T/L"
        )
        for name in pairs[0][0]:
            baseline = [rows[name] for rows, _ in pairs]
            diffs = [rows[name].loss() - rows["recursive"].loss() for rows, _ in pairs]
            print(
                name,
                round(mean(r.loss() for r in baseline), 2),
                round(mean(r.errors for r in baseline), 2),
                round(mean(r.reviews for r in baseline), 2),
                round(mean(diffs), 2),
                interval(diffs),
                sum(x > 0 for x in diffs),
                diffs.count(0),
                sum(x < 0 for x in diffs),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=100)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.runs <= 100:
        parser.error("Choose 1 to 100 runs")
    runs = []
    for seed in range(args.seed, args.seed + args.runs):
        results = list(compare(seed))
        runs.extend(results)
        if args.trace:
            print(json.dumps(dict(seed=seed, history=results[0][2]), indent=2))
    report(runs)
