"""
Degú Simple Code signature metric tool: elegant simplicity in numbers.

Takes a .py file and returns a JSON with the six metrics that make "simple,
commented and secure" measurable. The same tool is reused three times in the
project: to filter the dataset, to evaluate the model, and for the comparative
demo against other agents.

Complexity is computed by radon (the de facto standard); the rest comes from
Python's native AST. We don't reinvent what already exists and is proven.

Usage:
    python medidor.py <file.py>
"""

import ast
import io
import json
import sys
import tokenize
from collections import Counter

from radon.complexity import cc_visit  # cyclomatic complexity per function
from radon.raw import analyze          # count of actual lines of code


def effective_lines(code):
    # SLOC: source lines of code, excluding blanks and comments. It's the honest
    # measure of "how much code there is to read", not the file's total line count.
    return analyze(code).sloc


def cyclomatic_complexity(code):
    # Each function has its own complexity (number of independent paths).
    # We report the average and the maximum: fewer paths = easier to audit.
    blocks = cc_visit(code)
    if not blocks:
        return {"average": 0, "max": 0}
    values = [b.complexity for b in blocks]
    return {"average": round(sum(values) / len(values), 2), "max": max(values)}


def nesting_depth(tree):
    # How deeply control blocks nest. A pyramid of ifs raises this number; the
    # signature aims to keep it low (prefer early returns, etc.).
    NESTING_BLOCKS = (
        ast.If, ast.For, ast.While, ast.With,
        ast.Try, ast.AsyncFor, ast.AsyncWith,
    )

    def walk(node, level):
        deepest = level
        for child in ast.iter_child_nodes(node):
            # We only add a level when entering a control block, not for any node.
            step = 1 if isinstance(child, NESTING_BLOCKS) else 0
            deepest = max(deepest, walk(child, level + step))
        return deepest

    return walk(tree, 0)


def external_dependencies(tree):
    # We count unique third-party modules (excluding the stdlib). Fewer libraries
    # = less attack surface and less to maintain.
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module.split(".")[0])
    return len(modules - sys.stdlib_module_names)


def comments_info(code, sloc):
    # The AST discards comments, so we extract them with tokenize.
    # We distinguish the comment that explains the WHY (a decision) from the one
    # that just repeats what the code already says. The detection is a keyword
    # heuristic, not a judge: use it as a signal, not as absolute truth.
    WHY_HINTS = (
        "porque", "para ", "evita", "ya que", "así ", "asi ", "debido",
        "razón", "razon", "por qué", "por que",
        "because", "to avoid", "so that", "reason", "why",
    )
    total = 0
    why = 0
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.COMMENT:
                total += 1
                if any(hint in tok.string.lower() for hint in WHY_HINTS):
                    why += 1
    except tokenize.TokenError:
        pass  # file with incomplete tokens: we return what was counted so far
    return {
        "total": total,
        "why": why,
        "why_over_sloc": round(why / sloc, 3) if sloc else 0,
    }


def duplication(code):
    # Simple proxy for copy-paste: proportion of repeated logical lines.
    # It's not a sophisticated clone detector, but it flags obvious duplication.
    trivial = {"else:", "try:", "pass", "return", "continue", "break", "}", "{"}
    lines = [l.strip() for l in code.splitlines()]
    # We ignore short or trivial lines that repeat naturally.
    significant = [l for l in lines if len(l) > 3 and l not in trivial]
    if not significant:
        return 0.0
    counts = Counter(significant)
    # "extras" = surplus occurrences (the first appearance of each line is original).
    extras = sum(n - 1 for n in counts.values() if n > 1)
    return round(extras / len(significant), 3)


def measure(path):
    code = open(path, encoding="utf-8").read()
    tree = ast.parse(code)
    sloc = effective_lines(code)
    return {
        "file": path,
        "effective_lines": sloc,
        "cyclomatic_complexity": cyclomatic_complexity(code),
        "nesting_depth": nesting_depth(tree),
        "external_dependencies": external_dependencies(tree),
        "comments": comments_info(code, sloc),
        "duplication": duplication(code),
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python medidor.py <file.py>", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(measure(sys.argv[1]), indent=2, ensure_ascii=False))
