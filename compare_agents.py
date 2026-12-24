"""Verify prompt parity and compare recorded proposals. No live model calls."""

import argparse
import json
from pathlib import Path

import claude_replay as protocol
import transfer as sim

ROOT = Path(__file__).resolve().parent
SCENARIOS = ("stable", "rotated", "hidden")


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def run_role(role, replies, prompts, verbose=False):
    """Reject drift in feedback rather than giving a different agent old feedback."""
    if role not in protocol.ROLES or len(replies) != 2 or replies[0] is None:
        raise ValueError("Missing initial decision or wrong number of waves")
    policy, feedback = sim.BASE, []
    checkpoints = []
    for wave, picks in enumerate(replies):
        text = protocol.prompt(role, wave, policy, feedback)
        if text.splitlines() != prompts[role if wave == 0 else "second"]:
            raise ValueError(
                "Training data or validation feedback differs from the recorded prompt"
            )
        if verbose:
            print(text)
        if picks is None:
            if verbose:
                print("No reply. No result for this wave.")
            break
        policy, feedback = protocol.advance(policy, wave, picks)
        checkpoints.append(policy)
        if verbose:
            print("Recorded actions:", json.dumps(picks))
            print(*feedback, sep="\n")
    return checkpoints


def policies(verbose=False):
    claude = load("claude_runs.json")
    codex = load("codex_runs.json")
    final, trace = sim.train()
    result = {
        "simulation 8": final,
        "simulation 4": trace[3]["after"],
        "fixed": sim.BASE,
    }
    for label, data in (("Codex", codex), ("Claude", claude)):
        for role in protocol.ROLES:
            name = f"{label} {role}"
            if verbose:
                print("\n", name)
            states = run_role(role, data[role], claude["prompts"], verbose)
            for i, state in enumerate(states, 1):
                result[f"{name} {4*i}"] = state
            if len(states) < 2:
                print(f"{name} 8: missing, excluded")
    return result


def diagnostics(shift, policy):
    tasks = list(sim.sample("test", 400, shift, 24))
    safe = sim.score(tasks, policy)
    fixed = sim.score(tasks, sim.BASE)
    manual = sim.total(sim.score(tasks, None))
    return {
        "scans": manual.scans,
        "manual_cost": manual.loss(),
        "savings_vs_manual": sim.delta(manual, sim.total(safe)),
        "savings_vs_fixed": sim.delta(sim.total(fixed), sim.total(safe)),
        "fixed_interval": sim.interval(fixed, safe),
        "errors_without_conflict_check": sim.total(
            sim.score(tasks, policy, False)
        ).errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--trace", action="store_true", help="Show prompts, actions and validation"
    )
    parser.add_argument(
        "--stress", action="store_true", help="Score frozen rules on test seeds 25–34"
    )
    args = parser.parse_args()
    arms = policies(args.trace)
    groups = {}
    for name, rule in arms.items():
        groups.setdefault(rule, []).append(name)
    print("Identical policies, grouped by preference tuple:")
    for rule, names in groups.items():
        print(rule, " = ".join(names))
    for shift in SCENARIOS:
        rows = protocol.compare(shift, arms)
        print(f"\n{shift} | savings vs eight-round simulation")
        print(
            "policy             reviews errors   cost  savings  audit errors  decision"
        )
        for name, row in rows.items():
            print(
                f"{name:18} {row['reviews']:7} {row['errors']:6} {row['cost']:6} "
                f"{row['savings']:+8} {row['audit_errors']:13}  {row['decision']}"
            )
        print(
            "Codex cost diagnostics:",
            json.dumps(diagnostics(shift, arms["Codex cost 8"])),
        )
        print(
            "Paired 95% savings interval vs simulation 8:", rows["Codex cost 8"]["ci"]
        )
    if args.stress:
        protocol.stress(arms["Codex cost 8"], arms["simulation 8"])


if __name__ == "__main__":
    main()
