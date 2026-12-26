"""Audit helper checks: duplicates, pyflakes, line counts."""
import ast
import pathlib
from collections import defaultdict

from experiments.circular_v2.r25101 import paths as P


def module_dir():
    return P.R25101.parent / "r2510"


def duplicate_defs(root=None):
    root = pathlib.Path(root or module_dir())
    out = []
    for p in sorted(root.glob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        seen = defaultdict(list)
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                seen[n.name].append(n.lineno)
        for nm, lines in seen.items():
            if len(lines) > 1:
                out.append({"file": p.name, "name": nm, "lines": lines})
    return out


def pyflakes_findings(root=None):
    root = pathlib.Path(root or module_dir())
    try:
        from pyflakes.api import check
        from pyflakes.reporter import Reporter
    except Exception as exc:
        return {"available": False, "error": repr(exc)}

    class _Rep(Reporter):
        def __init__(self):
            self.items = []

        def unexpectedError(self, filename, msg):
            self.items.append((filename, 0, "E", msg))

        def syntaxError(self, filename, msg, lineno, offset, text):
            self.items.append((filename, lineno or 0, "E", msg))

        def flake(self, message):
            self.items.append((message.filename, message.lineno, message.__class__.__name__,
                               str(message)))

    rep = _Rep()
    for p in sorted(root.glob("*.py")):
        with open(p, encoding="utf-8") as f:
            check(f.read(), str(p), rep)
    bad = [{"file": pathlib.Path(f).name, "line": ln, "cls": cl, "msg": msg}
           for f, ln, cl, msg in rep.items
           if cl in ("UndefinedName", "UndefinedLocal", "RedefinedWhileUnused",
                     "SyntaxError", "ImportStarUsed", "ImportStarNotPermitted")
           or "undefined name" in msg.lower() or "duplicate" in msg.lower()]
    all_items = [{"file": pathlib.Path(f).name, "line": ln, "cls": cl, "msg": msg}
                 for f, ln, cl, msg in rep.items]
    return {"available": True, "n_all": len(all_items), "findings": bad,
            "all": all_items}


def line_counts(root=None):
    root = pathlib.Path(root or module_dir())
    rows = []
    for p in sorted(root.glob("*.py")):
        n = sum(1 for _ in p.open(encoding="utf-8"))
        rows.append({"file": p.name, "lines": n, "over_200": n > 200})
    return rows
