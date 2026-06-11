"""
Solution comparator for Degú Simple Code.

Demonstrates the FULL signature: "same result, with less code". Takes two
solutions to the same task, runs them with the same test cases, verifies they
produce the same result (with an explicit equality oracle), and only if they
tie on correctness prints the metric table side by side.

The order is not accidental: correctness comes FIRST. Without it, the metric
table is smoke, because short but incorrect code is worth nothing. That's why,
if the solutions don't produce the same result, we don't even measure simplicity.

It's the engine reused in evaluation (Phase 5) and in the comparative demo
(Phase 8).
"""

import importlib.util

from medidor import measure


def _load(path, function):
    # Imports a function from a .py file by its path, without installing it.
    spec = importlib.util.spec_from_file_location(path, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, function)


def compare(reference, candidate, cases, equals=None):
    """Compares two solutions to the same task.

    reference / candidate: dict with "file", "function" and "label".
    cases: list of argument tuples with which BOTH functions are called.
    equals: oracle that decides whether two outputs count as the same result.
            Defaults to exact equality (==). For numeric tasks with rounding,
            pass your own comparator (for example, using math.isclose).

    Returns a dict with the correctness verdict and, if there was a tie, the
    metrics of each solution.
    """
    equals = equals or (lambda a, b: a == b)
    f_ref = _load(reference["file"], reference["function"])
    f_can = _load(candidate["file"], candidate["function"])

    # Correctness first: do they match on all test cases?
    differ = [i for i, args in enumerate(cases)
              if not equals(f_ref(*args), f_can(*args))]

    verdict = {
        "same_result": not differ,
        "cases_tested": len(cases),
        "differing_cases": differ,
    }
    # We only measure the signature if there's a tie on correctness. Otherwise, there's nothing to compare.
    if not differ:
        verdict["metrics"] = {
            reference["label"]: measure(reference["file"]),
            candidate["label"]: measure(candidate["file"]),
        }
    return verdict


def print_table(verdict, ref, can):
    # Prints the result as text, ready for the demo. If there was no correctness
    # tie, it says so and shows no metrics (that would be misleading).
    if not verdict["same_result"]:
        print(f"✗ They do NOT produce the same result in {len(verdict['differing_cases'])} "
              f"of {verdict['cases_tested']} cases: {verdict['differing_cases']}")
        print("  The signature is not measured: simple but incorrect code doesn't count.")
        return

    print(f"✓ Same result in all {verdict['cases_tested']} cases. Now the signature:\n")
    m = verdict["metrics"]
    a, b = m[ref], m[can]
    rows = [
        ("Effective lines",         a["effective_lines"],               b["effective_lines"]),
        ("Complexity (max)",        a["cyclomatic_complexity"]["max"],  b["cyclomatic_complexity"]["max"]),
        ("Nesting",                 a["nesting_depth"],                 b["nesting_depth"]),
        ("External dependencies",   a["external_dependencies"],         b["external_dependencies"]),
        ("Why comments",            a["comments"]["why"],               b["comments"]["why"]),
        ("Duplication",             a["duplication"],                   b["duplication"]),
    ]
    width = max(len(f[0]) for f in rows)
    print(f"  {'Metric'.ljust(width)}  {ref:>12}  {can:>12}")
    print(f"  {'-' * width}  {'-' * 12}  {'-' * 12}")
    for name, va, vb in rows:
        print(f"  {name.ljust(width)}  {str(va):>12}  {str(vb):>12}")
