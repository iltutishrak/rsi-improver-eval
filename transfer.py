"""One catalog fix per supplier. No model calls, customer data or production actions."""

from collections import Counter
from dataclasses import dataclass
from random import Random
import argparse
import json

FAMILIES = ("case", "dash", "space", "zero")
CHANNELS = ("scanner", "EDI", "sheet", "portal")
REVIEW = "review"
BASE = (-1,) * len(CHANNELS)  # -1 chooses the busiest remaining family
# Percent of catalogs on which a family is consistent, by source channel.
RATES = ((98, 58, 71, 55), (53, 98, 69, 82), (62, 49, 97, 66), (58, 71, 55, 99))
ROUNDS = 8


@dataclass(frozen=True)
class Feed:
    channel: int
    # (family, observed scan, canonical ID, destination)
    items: tuple
    # A conflicting alias found in a separate part of the same catalog
    conflicts: tuple


@dataclass(frozen=True)
class Case:
    key: str
    feed: Feed
    labels: tuple


@dataclass(frozen=True)
class Counts:
    key: str
    scans: int = 0
    reviews: int = 0
    errors: int = 0
    patches: int = 0
    vetoes: int = 0

    def __add__(self, other):
        return Counts(
            "",
            self.scans + other.scans,
            self.reviews + other.reviews,
            self.errors + other.errors,
            self.patches + other.patches,
            self.vetoes + other.vetoes,
        )

    def loss(self, review=2, error=80, patch=5):
        return review * self.reviews + error * self.errors + patch * self.patches


def alias(code, family):
    return (
        code.lower(),
        code[:2] + "-" + code[2:],
        code[:2] + " " + code[2:],
        "0" + code,
    )[family]


def sample(split, count, shift="stable", seed=24, wide=False):
    """Changing the shift keeps channels, volumes, IDs and random draws paired."""
    if split not in ("build", "select", "audit", "test") or shift not in (
        "stable",
        "rotated",
        "hidden",
        "control",
    ):
        raise ValueError("Unknown split or shift")
    for i in range(count):
        key = f"{split}-{seed}-{i}"
        rng = Random(key)
        channel = i % len(CHANNELS)
        items, labels, conflicts = [], [], []
        for f in range(len(FAMILIES)):
            u, seen, hidden = (rng.randrange(100) for _ in range(3))
            source = (channel + (shift == "rotated")) % len(CHANNELS)
            bad = u >= RATES[source][f]
            if shift == "control":
                bad = f != channel
            elif bad and seen < 90:
                conflicts.append(f)
            volume = rng.randint(4, 14) if wide else rng.randint(8, 10)
            # One silent exception in a bad family. A new supplier convention
            # can introduce another exception with no catalog warning.
            exception = rng.randrange(volume)
            for j in range(volume):
                code = f'ID{key.replace("-","").upper()}X{f}X{j}'
                dest = rng.choice(("stock", "returns"))
                items.append((f, alias(code, f), code, dest))
                wrong = (bad or (shift == "hidden" and hidden < 20)) and j == exception
                labels.append(
                    ("returns" if dest == "stock" else "stock") if wrong else dest
                )
        yield Case(key, Feed(channel, tuple(items), tuple(conflicts)), tuple(labels))


def plan(feed, policy, guard=True):
    # No labels, shift flag or data generator parameters are passed to the editor.
    if policy is None:
        return None, False
    counts = Counter(x[0] for x in feed.items)
    preferred = policy[feed.channel]
    if preferred not in (-1, 0, 1, 2, 3):
        raise ValueError("Invalid edit")
    order = sorted(counts, key=lambda f: (f != preferred, -counts[f], f))
    for f in order:
        if not guard or f not in feed.conflicts:
            return f, f != order[0]
    return None, True


def route(feed, chosen):
    # A patch only acts on its own family. Everything else waits for review.
    return tuple(
        dest if f == chosen and alias(code, f) == scan else REVIEW
        for f, scan, code, dest in feed.items
    )


def measure(case, chosen, veto=False):
    predictions = route(case.feed, chosen)
    if len(predictions) != len(case.labels):
        raise ValueError("Incomplete labels")
    return Counts(
        case.key,
        len(predictions),
        predictions.count(REVIEW),
        sum(p != REVIEW and p != y for p, y in zip(predictions, case.labels)),
        int(chosen is not None),
        int(veto),
    )


def score(cases, policy, guard=True):
    return [measure(c, *plan(c.feed, policy, guard)) for c in cases]


def total(rows):
    return sum(rows, Counts(""))


def proposals(policy, generation):
    """Same four challenger trials per round. Retain previous channel edits."""
    channel = generation % len(CHANNELS)
    return [policy[:channel] + (f,) + policy[channel + 1 :] for f in range(4)]


def train(seed=24, carry=True, wide=False, control=False):
    # Deliberately optimize with the same dollar assumptions throughout.
    # The build sample ranks proposed changes. Separate selection blocks
    # accept or reject the winner. Neither block is reused across rounds.
    policy, trace = BASE, []
    for g in range(ROUNDS):
        build = tuple(
            sample(
                "build", 160, "control" if control else "stable", seed * 100 + g, wide
            )
        )
        select = tuple(
            sample(
                "select", 160, "control" if control else "stable", seed * 100 + g, wide
            )
        )
        prior = policy if carry else BASE
        options = proposals(prior, g)
        losses = [total(score(build, p)).loss() for p in options]
        winner = options[losses.index(min(losses))]
        old, new = (total(score(select, p)) for p in (prior, winner))
        accept = new.loss() < old.loss() and new.errors <= old.errors
        before = prior
        if accept:
            policy = policy[: g % 4] + (winner[g % 4],) + policy[g % 4 + 1 :]
        trace.append(
            dict(
                round=g + 1,
                prior=before,
                channel=CHANNELS[g % 4],
                build_losses=losses,
                candidate=winner,
                select_loss=[old.loss(), new.loss()],
                select_errors=[old.errors, new.errors],
                accepted=accept,
                after=policy,
            )
        )
    return policy, trace


def gate(baseline, candidate):
    """A screen for a human-approved shadow pilot only. Never activate a route."""
    if not baseline or len(baseline) != len(candidate):
        raise ValueError("Missing or unmatched audit")
    if len({a.key for a in baseline}) != len(baseline) or any(
        a.key != b.key for a, b in zip(baseline, candidate)
    ):
        raise ValueError("Mismatched catalog IDs")
    if any(a.scans != b.scans or a.scans <= 0 for a, b in zip(baseline, candidate)):
        raise ValueError("Mismatched scans")
    if any(b.errors > 0 for a, b in zip(baseline, candidate)):
        return "HOLD: wrong route"
    manual = sum(row.scans for row in baseline) * 2
    if total(candidate).loss() >= min(manual, total(baseline).loss()):
        return "HOLD: no cost advantage"
    if interval(baseline, candidate)[0] <= 0:
        return "HOLD: uncertain advantage"
    return "SHADOW ONLY: human approval needed"


def delta(a, b, review=2, error=80, patch=5):
    return a.loss(review, error, patch) - b.loss(review, error, patch)


def interval(baseline, candidate, prices=(2, 80, 5)):
    # Resample paired whole catalogs, never individual scans.
    diffs = [delta(a, b, *prices) for a, b in zip(baseline, candidate)]
    rng = Random(811)
    estimates = sorted(sum(rng.choices(diffs, k=len(diffs))) for _ in range(1000))
    return [estimates[24], estimates[974]]


def sweep():
    for seed in range(24, 34):
        learned, _ = train(seed)
        independent, _ = train(seed, carry=False)
        tasks = tuple(sample("test", 400, seed=seed))
        fixed = total(score(tasks, BASE))
        print(
            seed,
            learned,
            independent,
            *(delta(fixed, total(score(tasks, p))) for p in (learned, independent)),
        )


def study(seed=24, prices=(2, 80, 5)):
    policy, trace = train(seed)
    reset, _ = train(seed, carry=False)
    print(
        "Independent edits", reset, "| wide volume control", train(seed, wide=True)[0]
    )
    print(
        "Preference by source:",
        dict(zip(CHANNELS, ["volume" if x < 0 else FAMILIES[x] for x in policy])),
    )
    print("Accepted rounds:", [r["round"] for r in trace if r["accepted"]])
    for shift in ("stable", "rotated", "hidden", "control"):
        if shift == "control":
            policy, _ = train(seed, control=True)
            reset, _ = train(seed, carry=False, control=True)
        audit = tuple(sample("audit", 160, shift, seed))
        aa, ab = score(audit, BASE), score(audit, policy)
        release = gate(aa, ab)
        tasks = tuple(sample("test", 400, shift, seed))
        base = score(tasks, BASE)
        adapted = score(tasks, policy)
        print("\n", shift, "| audit:", release)
        print("policy           scans reviews errors edits vetoes  cost   vs fixed")
        for name, rows in [
            ("review all", score(tasks, None)),
            ("volume, no veto", score(tasks, BASE, False)),
            ("fixed", base),
            ("learned, no veto", score(tasks, policy, False)),
            ("independent", score(tasks, reset)),
            ("learned", adapted),
            ("operations", score(tasks, None)),
        ]:
            v = total(rows)
            print(
                f"{name:16}",
                *(f"{n:5}" for n in list(vars(v).values())[1:]),
                f"{v.loss(*prices):7.2f}",
                f"{delta(total(base),v,*prices):+9.2f}",
            )
        wins = sum(delta(a, b, *prices) > 0 for a, b in zip(base, adapted))
        losses = sum(delta(a, b, *prices) < 0 for a, b in zip(base, adapted))
        print(
            "catalogs with added errors",
            sum(b.errors > a.errors for a, b in zip(base, adapted)),
        )
        print(
            "catalog wins/ties/losses",
            wins,
            len(tasks) - wins - losses,
            losses,
            "| paired 95% interval",
            interval(base, adapted, prices),
        )
    return trace


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=24)
    parser.add_argument("--sweep", action="store_true")
    parser.add_argument("--trace", action="store_true")
    for k, v in [("review", 2), ("error", 80), ("patch", 5)]:
        parser.add_argument(
            "--" + k, type=float, default=v, help="Reprice held-out results only"
        )
    args = parser.parse_args()
    prices = args.review, args.error, args.patch
    if not all(0 <= p <= 1e9 for p in prices):
        parser.error("Use finite non-negative costs up to 1e9")
    if args.sweep:
        sweep()
        raise SystemExit
    trace = study(args.seed, prices)
    if args.trace:
        print(json.dumps(trace, indent=2))
