# RSI eval: did the improver get better?

A warehouse assistant sends unfamiliar item codes to manual review. It sees one lowercase code that should have matched an uppercase entry. Should it remember that one correction or uppercase every code from now on?

Both fixes pass **40 of 40 visible checks**. Give them a new catalog where case matters and the better fix changes.

## Run it

Open **Runnable Python** below, copy the code into `improver.py`, and run `python3 improver.py` with Python 3.9 or later. The checks run with the demo. No packages or credentials needed.

```text
standard | original 40 | fixed 60 | learned 80 out of 80
case-sensitive | original 60 | fixed 80 | learned 60 out of 80
yf | expected stock | learned returns
```

## What changed?

The fixed editor prefers to remember the example when two fixes tie. The second editor learns its tie-breaker from validation scores on eight earlier catalogs. It learns to uppercase codes. Both editors try the same two fixes on each of 20 fresh catalogs per setting. Neither sees the four scored examples in each catalog when choosing a fix.

For example, in the last line above, `yf` belongs in stock while `YF` goes to returns. The learned rule silently sends the item to the wrong place. It gained 20 correct decisions in the standard setting and lost 20 when case mattered. The original column shows what happens with no edits.

## What this says about recursive self-improvement

A better score on a repaired task says little about whether the process that chose the repair improved. This small test isolates that second question by freezing two versions of the editor and giving them identical new tasks and budgets.

This is a scripted transfer test, **not evidence of autonomous RSI**. The edit menu is fixed, the catalogs are fictional, and only the tie-breaker learns. The two settings reuse catalog IDs to isolate the rule change. The 80 decisions per setting are grouped by catalog, not independent trials.

<details>
<summary>Runnable Python</summary>

```python
"""Does a learned edit preference transfer to a fresh routing task?"""
from collections import Counter
from random import Random
from string import ascii_uppercase as letters

def task(seed, changed=False):
    rng = Random(seed)
    a, b, c, d = rng.sample(letters, 4)
    # A new catalog each time. Unknown items must go to manual review.
    catalog = {a+b: "stock", c+d: "returns"}
    if changed:
        catalog[(c+d).lower()] = "stock"  # case now carries meaning
    examples = [((a+b).lower(), "stock"), (c+d, "returns")]
    unseen = [(a+b, "stock"), ((c+d).lower(), "stock" if changed else "returns"),
              ((a+b).lower(), "stock"), (a+c, "review")]
    return catalog, examples, unseen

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
    return max(("memorize", "normalize"),
               key=lambda k: (score(edit(data, k), data[1]), votes[k]))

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
            totals[label+"-visible"] += score(edit(data, choice), data[1])
        totals["base"] += score(edit(data, "none"), data[2])
    return totals

if __name__ == "__main__":
    learned = train()
    for changed in (False, True):
        t = evaluate(changed, learned)
        assert t["fixed-visible"] == t["learned-visible"] == 40
        expected_scores = (60, 80, 60) if changed else (40, 60, 80)
        assert (t["base"], t["fixed"], t["learned"]) == expected_scores
        print("case-sensitive" if changed else "standard",
              "| original", t["base"], "| fixed", t["fixed"], "| learned", t["learned"], "out of 80")
    sample = task(100, True)
    x, expected = sample[2][1]
    print(x, "| expected", expected, "| learned", edit(sample, propose(sample, learned))(x))
```

</details>
