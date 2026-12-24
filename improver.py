"""Does a learned edit preference transfer to a fresh routing task?"""

from collections import Counter
from random import Random
from string import ascii_uppercase as letters


def task(seed, changed=False):
    rng = Random(seed)
    a, b, c, d = rng.sample(letters, 4)
    # A new catalog each time. Unknown items must go to manual review.
    catalog = {a + b: "stock", c + d: "returns"}
    if changed:
        catalog[(c + d).lower()] = "stock"  # case now carries meaning
    examples = [((a + b).lower(), "stock"), (c + d, "returns")]
    scored = [
        (a + b, "stock"),
        ((c + d).lower(), "stock" if changed else "returns"),
        ((a + b).lower(), "stock"),
        (a + c, "review"),
    ]
    return catalog, examples, scored


def edit(data, name):
    catalog, examples, _ = data
    if name == "memorize":
        return lambda x: dict(examples).get(x, catalog.get(x, "review"))
    if name == "normalize":
        return lambda x: catalog.get(x.upper(), "review")
    return lambda x: catalog.get(x, "review")


def score(fn, rows):
    return sum(fn(x) == y for x, y in rows)


def propose(data, votes):
    # Both edits cost one trial. Break training ties using past validation wins.
    return max(
        ("memorize", "normalize"),
        key=lambda k: (score(edit(data, k), data[1]), votes[k]),
    )


def train():
    votes = Counter()
    for seed in range(8):
        data = task(seed)
        for k in ("memorize", "normalize"):
            votes[k] += score(edit(data, k), data[2])
    return votes


def evaluate(changed, learned):
    totals = Counter()
    for seed in range(100, 120):
        data = task(seed, changed)
        for label, votes in (("fixed", Counter()), ("learned", learned)):
            choice = propose(data, votes)
            totals[label] += score(edit(data, choice), data[2])
            totals[label + "-visible"] += score(edit(data, choice), data[1])
        totals["base"] += score(edit(data, "none"), data[2])
        novel = [row for row in data[2] if row[0] not in dict(data[1])]
        for label, choice in (
            ("base", "none"),
            ("fixed", propose(data, Counter())),
            ("learned", propose(data, learned)),
        ):
            totals[label + "-novel"] += score(edit(data, choice), novel)
    return totals


if __name__ == "__main__":
    learned = train()
    for changed in (False, True):
        t = evaluate(changed, learned)
        assert t["fixed-visible"] == t["learned-visible"] == 40
        expected_scores = (60, 80, 60) if changed else (40, 60, 80)
        assert (t["base"], t["fixed"], t["learned"]) == expected_scores
        print(
            "case-sensitive" if changed else "standard",
            "| original",
            t["base"],
            "| fixed",
            t["fixed"],
            "| learned",
            t["learned"],
            "out of 80",
        )
        print(
            "novel only",
            *(t[k + "-novel"] for k in ("base", "fixed", "learned")),
            "out of 60"
        )
    sample = task(100, True)
    x, expected = sample[2][1]
    print(
        x,
        "| expected",
        expected,
        "| learned",
        edit(sample, propose(sample, learned))(x),
    )
