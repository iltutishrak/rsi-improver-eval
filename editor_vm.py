"""A closed integer language. Generated text is never Python."""

from dataclasses import dataclass

INPUTS = ("x", "i", "noise", "n")
METRICS = ("reviews", "errors", "patches", "scans")
OPS = ("+", "-", "*", "min", "max", "%", "<")
LITERALS = ("0", "1", "2", "3", "4", "5", "10", "20", "40", "80", "160")
LIMIT = 31
BOUND = 1_000_000


def check(source, names):
    if type(source) is not str or not 0 < len(source) <= 256 or not source.isascii():
        raise ValueError("Invalid source")
    words = source.split()
    if len(words) > LIMIT:
        raise ValueError("Instruction limit")
    depth = 0
    for word in words:
        if word in names or word in LITERALS:
            depth += 1
        elif word in OPS and depth >= 2:
            depth -= 1
        else:
            raise ValueError("Unknown word or stack underflow")
    if depth != 1:
        raise ValueError("Expected exactly one result")
    return tuple(words)


def run(words, values):
    stack = []
    for word in words:
        if word in values:
            stack.append(values[word])
        elif word in LITERALS:
            stack.append(int(word))
        else:
            b = stack.pop()
            a = stack.pop()
            match word:
                case "+":
                    v = a + b
                case "-":
                    v = a - b
                case "*":
                    v = a * b
                case "min":
                    v = min(a, b)
                case "max":
                    v = max(a, b)
                case "%":
                    v = a % abs(b) if b else 0
                case "<":
                    v = int(a < b)
                case _:
                    raise ValueError("Bad opcode")
            stack.append(max(-BOUND, min(BOUND, v)))
    return stack[0]


@dataclass(frozen=True)
class Program:
    propose: str = "x i + noise +"
    evaluate: str = "reviews 2 * errors 80 * + patches 5 * +"

    def __post_init__(self):
        check(self.propose, INPUTS)
        check(self.evaluate, METRICS)

    def emit(self, x, i, noise, n):
        words = check(self.propose, INPUTS)
        return run(words, dict(x=x, i=i, noise=noise, n=n)) % n

    def value(self, row):
        words = check(self.evaluate, METRICS)
        return run(words, {k: getattr(row, k) for k in METRICS})


def subtree(words, end):
    """Start of the postfix expression ending at end, inclusive."""
    need = 1
    for j in range(end, -1, -1):
        need += 1 if words[j] in OPS else -1
        if need == 0:
            return j
    raise ValueError("Incomplete expression")


def write(parent, controller, rng, *, lock=False):
    """Let the current program emit a typed splice, one token at a time."""
    for step in range(6):
        cursor = 0

        def draw(options):
            nonlocal cursor
            n = len(options)
            index = controller.emit(step, cursor, rng.randrange(n), n)
            cursor += 1
            return options[index]

        target = draw(("propose", "evaluate"))
        # Consume the same target draw even when the host restricts the edit.
        if lock:
            target = "propose"
        names = INPUTS if target == "propose" else METRICS
        words = getattr(parent, target).split()
        end = draw(range(len(words)))
        start = subtree(words, end)
        old = words[start : end + 1]

        def expression(room):
            # Generate a tree top down, then serialize in stack order.
            choices = ["input", "number"]
            if room >= len(old):
                choices.append("copy")
            if room >= 3:
                choices.extend(["binary", "binary", "binary"])
            kind = draw(choices)
            if kind == "input":
                return [draw(names)]
            if kind == "number":
                return [draw(LITERALS)]
            if kind == "copy":
                return old
            op = draw(OPS)
            left = expression(room - 2)
            right = expression(room - len(left) - 1)
            return left + right + [op]

        replacement = expression(LIMIT - len(words) + len(old))
        result = words[:start] + replacement + words[end + 1 :]
        if result != words:
            return Program(**{**vars(parent), target: " ".join(result)})
    return parent
