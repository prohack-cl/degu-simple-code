"""
Phase 1 demo: the full signature on a real mining task.

Task: summarize the drill holes whose ore grade reaches a cutoff grade
(count, average and maximum). Two solutions solve it: a tangled one (another
agent's style) and the simple Degú Simple Code one. We verify they produce the same
result and show how much less code Degu uses to achieve it.
"""

import math

from comparar import compare, print_table

# The two solutions to compare.
REFERENCE = {"file": "ejemplos/enredado.py", "function": "procesar",        "label": "Other agent"}
CANDIDATE = {"file": "ejemplos/simple.py",   "function": "resumir_sondajes", "label": "Degú Simple Code"}

# Test cases: each tuple is the arguments (drill_holes, cutoff_grade).
DRILL_HOLES = [
    {"ley": 0.8, "profundidad": 120},
    {"ley": 0.3},
    {"ley": None},          # null grade: must not count
    {"profundidad": 50},    # no grade: must not count
    {"ley": 1.5, "profundidad": 200},
    {"ley": 0.6, "profundidad": 80},
]
CASES = [
    (DRILL_HOLES, 0.6),
    (DRILL_HOLES, 1.0),
    ([], 0.5),              # no data: must not break
]


def equals(a, b):
    # Explicit oracle: same count and maximum, and average equal to 2 decimal
    # places (the useful precision for an ore grade). Defining this is part of
    # the work: "same result" is not assumed, it's specified.
    return (a["cantidad"] == b["cantidad"]
            and math.isclose(a["maximo"], b["maximo"])
            and math.isclose(round(a["promedio"], 2), round(b["promedio"], 2)))


if __name__ == "__main__":
    verdict = compare(REFERENCE, CANDIDATE, CASES, equals)
    print_table(verdict, REFERENCE["label"], CANDIDATE["label"])
