"""Replay bounded Claude proposals against the same synthetic workload as transfer.py."""

from pathlib import Path
import json
import transfer as sim

HERE = Path(__file__).resolve().parent
ROLES = {
    "cost": "You are the operations agent. Optimize expected cost, including mistakes.",
    "risk": "You are the quality agent. Prioritize avoiding wrong routes, then cost.",
}
OPTIONS = sim.FAMILIES + ("keep",)


def block(split, g):
    if split not in ("build", "select") or g not in range(8):
        raise ValueError("Invalid training block")
    return tuple(
        c for c in sim.sample(split, 160, seed=2400 + g) if c.feed.channel == g % 4
    )


def metrics(cases, policy):
    x = sim.total(sim.score(cases, policy))
    return (x.errors, x.loss())


def prompt(role, wave, policy, feedback):
    lines = []
    if wave == 0:
        lines.append(
            ROLES[role]
            + " Fictional supplier routing experiment. No tools or external context. You choose a preferred ID repair per channel. case = uppercase, dash = strip dash, space = strip space, zero = strip leading zero. Default volume picks the busiest repair. The system skips known conflicts and falls back to the busiest eligible repair. Only the chosen family is automated. Humans review the rest. A review costs $2, a wrong route $80 and a catalog edit $5. A separate validator only accepts a change if cheaper with no more mistakes on fresh data. You cannot change the validator. There are two waves. Choose one candidate per channel or keep its current rule. Consider small sample uncertainty."
        )
    else:
        lines.append(
            "Wave 2. Revise your proposals using fresh training data and the first wave validation feedback below. Same role, constraints and output format."
        )
        lines.extend(feedback)
    lines.append(
        "Build data per channel, 40 catalogs each. Each option shows wrong routes/total dollars. keep repeats the current rule."
    )
    for i, channel in enumerate(sim.CHANNELS):
        cases = block("build", 4 * wave + i)
        current = "volume" if policy[i] == -1 else sim.FAMILIES[policy[i]]
        candidates = sim.proposals(policy, i) + [policy]
        row = []
        for name, p in zip(OPTIONS, candidates):
            errors, cost = metrics(cases, p)
            row.append(f"{name}={errors}/{cost}")
        lines.append(f"{channel} current={current} " + " ".join(row))
    lines.append(
        'Return only a JSON array of four strings in scanner, EDI, sheet, portal order. Allowed strings: "case", "dash", "space", "zero", "keep".'
    )
    return "\n".join(lines)


def advance(policy, wave, picks):
    if (
        type(picks) is not list
        or len(picks) != 4
        or any(type(p) is not str or p not in OPTIONS for p in picks)
    ):
        raise ValueError("Expected four permitted proposals")
    feedback = []
    for i, pick in enumerate(picks):
        g = 4 * wave + i
        cases = block("select", g)
        candidate = (sim.proposals(policy, g) + [policy])[OPTIONS.index(pick)]
        e0, c0 = metrics(cases, policy)
        e1, c1 = metrics(cases, candidate)
        passed = c1 < c0 and e1 <= e0
        if passed:
            policy = candidate
        state = "kept" if pick == "keep" else "accepted" if passed else "rejected"
        feedback.append(
            f"{sim.CHANNELS[i]} {pick} {state}, validation errors/cost {e0}/{c0} -> {e1}/{c1}"
        )
    return policy, feedback


def replay(role, records, verbose=False):
    """Each channel has disjoint cases. Four updates can share one model turn."""
    if role not in ROLES or len(records) != 2 or records[0] is None:
        raise ValueError("Unknown or incomplete run")
    policy, feedback = sim.BASE, []
    checkpoints = []
    for wave, picks in enumerate(records):
        if verbose:
            print(prompt(role, wave, policy, feedback))
        if picks is None:
            print(role, "wave", wave + 1, "missing, no score")
            break
        policy, feedback = advance(policy, wave, picks)
        if verbose:
            print("Recorded reply:", json.dumps(picks))
            print(*feedback, sep="\n")
        checkpoints.append(policy)
    return checkpoints


def greedy():
    """Add the option to keep, break cost ties in favor of keeping."""
    policy = sim.BASE
    for wave in range(2):
        picks = []
        for i in range(4):
            cases = block("build", 4 * wave + i)
            options = sim.proposals(policy, i) + [policy]
            j = min(range(5), key=lambda k: (metrics(cases, options[k])[1], k != 4))
            picks.append(OPTIONS[j])
        policy, _ = advance(policy, wave, picks)
    return policy


def compare(shift, policies):
    audit = list(sim.sample("audit", 160, shift, 24))
    test = list(sim.sample("test", 400, shift, 24))
    ref = sim.score(test, policies["simulation 8"])
    rows = {}
    for name, policy in policies.items():
        checks = sim.score(audit, policy)
        out = sim.score(test, policy)
        x = sim.total(out)
        rows[name] = dict(
            reviews=x.reviews,
            errors=x.errors,
            cost=x.loss(),
            savings=sim.delta(sim.total(ref), x),
            ci=sim.interval(ref, out),
            new_errors=sum(b.errors > a.errors for a, b in zip(ref, out)),
            audit_errors=sim.total(checks).errors,
            decision=sim.gate(sim.score(audit, sim.BASE), checks),
        )
    return rows


def stress(policy, simulated):
    """Descriptive sensitivity only. No retraining or additional Claude calls."""
    for shift in ("stable", "rotated", "hidden"):
        diffs = []
        for seed in range(25, 35):
            test = list(sim.sample("test", 400, shift, seed))
            diffs.append(
                sim.delta(
                    sim.total(sim.score(test, simulated)),
                    sim.total(sim.score(test, policy)),
                )
            )
        print(
            shift,
            "savings vs simulation for test seeds 25 to 34",
            diffs,
            "mean",
            sum(diffs) / len(diffs),
        )


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--trace", action="store_true", help="Print prompts and recorded proposals"
    )
    parser.add_argument(
        "--stress",
        action="store_true",
        help="Score frozen policies on ten more samples",
    )
    args = parser.parse_args()
    runs = json.loads((HERE / "claude_runs.json").read_text())
    print("Offline replay of", runs["interface"], runs["date"])
    final, trace = sim.train()
    policies = {
        "fixed": sim.BASE,
        "simulation 4": trace[3]["after"],
        "simulation 8": final,
        "greedy + keep": greedy(),
    }
    for role in ROLES:
        for i, policy in enumerate(replay(role, runs[role], args.trace)):
            policies[f"{role} {4*(i+1)}"] = policy
    for name, policy in policies.items():
        print(name, [sim.FAMILIES[p] if p >= 0 else "volume" for p in policy])
    for shift in ("stable", "rotated", "hidden"):
        print("\n", shift, "| savings and new errors relative to simulation 8")
        for name, result in compare(shift, policies).items():
            print(f"{name:14}", json.dumps(result))
    test = list(sim.sample("test", 400))
    print(
        "Stable policy without conflict check:",
        sim.total(sim.score(test, policies["cost 8"], False)),
    )
    print(
        "Stable savings interval vs fixed:",
        sim.interval(sim.score(test, sim.BASE), sim.score(test, policies["cost 8"])),
    )
    if args.trace:
        policy = policies["cost 8"]
        for case in sim.sample("audit", 160):
            family, veto = sim.plan(case.feed, policy)
            if sim.measure(case, family, veto).errors:
                print(
                    "Stable audit failure:",
                    case.key,
                    sim.CHANNELS[case.feed.channel],
                    sim.FAMILIES[family],
                )
    if args.stress:
        stress(policies["cost 8"], final)


if __name__ == "__main__":
    main()
