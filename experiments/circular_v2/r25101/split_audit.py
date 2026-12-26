"""Static and import-order audit of the split 65-module R25.10 package."""
import ast
import json
import pathlib
import subprocess
import sys
from collections import defaultdict

from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101.split_audit_tools import (
    duplicate_defs, line_counts, pyflakes_findings)


def module_dir():
    return P.R25101.parent / "r2510"


def import_graph(root=None):
    root = pathlib.Path(root or module_dir())
    mods = {p.stem: p for p in root.glob("*.py")}
    edges = {m: set() for m in mods}
    for m, p in mods.items():
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom):
                if n.level == 0 and n.module and \
                        n.module.startswith("experiments.circular_v2.r2510"):
                    parts = n.module.split(".")
                    if len(parts) > 4:
                        edges[m].add(parts[4])
                    else:
                        edges[m].update(a.name for a in n.names if a.name in mods)
                elif n.level >= 1:
                    if n.module:
                        top = n.module.split(".")[0]
                        if top in mods:
                            edges[m].add(top)
                    else:
                        edges[m].update(a.name for a in n.names if a.name in mods)
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.startswith("experiments.circular_v2.r2510."):
                        x = a.name.split(".")[4]
                        if x in mods:
                            edges[m].add(x)
    return {k: sorted(v) for k, v in edges.items()}


def find_cycles(edges):
    state, stack, cycles = {}, [], []

    def dfs(u):
        state[u] = 1
        stack.append(u)
        for v in edges.get(u, ()):
            if state.get(v, 0) == 0:
                dfs(v)
            elif state.get(v) == 1:
                i = stack.index(v)
                cycles.append(stack[i:] + [v])
        stack.pop()
        state[u] = 2

    for u in edges:
        if state.get(u, 0) == 0:
            dfs(u)
    return cycles


def import_order_check(root=None, timeout=30):
    root = pathlib.Path(root or module_dir())
    mods = sorted(p.stem for p in root.glob("*.py") if p.stem != "__init__")
    rows = []
    for m in mods:
        mod = "experiments.circular_v2.r2510." + m
        try:
            r = subprocess.run(
                [sys.executable, "-c",
                 "import importlib; importlib.import_module(%r)" % mod],
                capture_output=True, text=True, timeout=timeout,
                cwd=str(P.ROOT))
            ok = r.returncode == 0
            err = (r.stderr or "").strip().splitlines()[-1] if not ok else None
        except Exception as exc:
            ok, err = False, type(exc).__name__ + ":" + str(exc)
        rows.append({"module": m, "ok": ok, "error": err})
    return {"checked": len(rows), "failed": [x for x in rows if not x["ok"]],
            "rows": rows}


def frozen_source_drift(freeze_path=None):
    fp = pathlib.Path(freeze_path or (P.R2510_OUT / "freeze.json"))
    if not fp.exists():
        return {"available": False}
    doc = json.loads(fp.read_text(encoding="utf-8"))
    drift = []
    for name, meta in (doc.get("source_files") or {}).items():
        p = module_dir() / name
        if not p.exists():
            drift.append({"file": name, "state": "missing"})
            continue
        sha = P.sha_file(p)
        if sha != meta.get("sha256"):
            drift.append({"file": name, "state": "changed",
                          "frozen": meta.get("sha256"), "live": sha})
    return {"available": True, "n_files": len(doc.get("source_files") or {}),
            "drift": drift, "freeze_hash": doc.get("freeze_hash")}


def run_all(root=None):
    edges = import_graph(root)
    ind = defaultdict(int)
    for u, vs in edges.items():
        for v in vs:
            ind[v] += 1
    return {
        "n_modules": len(edges),
        "edges": edges,
        "cycles": find_cycles(edges),
        "unreferenced": sorted(m for m in edges if ind.get(m, 0) == 0),
        "import_order": import_order_check(root),
        "duplicate_defs": duplicate_defs(root),
        "pyflakes": pyflakes_findings(root),
        "line_counts": line_counts(root),
        "frozen_drift": frozen_source_drift(),
    }


def main(argv=None):
    P.utf8_stdio()
    res = run_all()
    P.write_json("split_audit.json", res)
    print("modules=%d cycles=%s" % (res["n_modules"], res["cycles"]))
    print("import failures:", res["import_order"]["failed"])
    print("duplicate defs:", res["duplicate_defs"])
    print("pyflakes findings:", len(res["pyflakes"].get("findings") or []))
    print("over200:", [x["file"] for x in res["line_counts"] if x["over_200"]])
    print("frozen drift:", res["frozen_drift"].get("drift"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
