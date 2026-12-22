"""Build structured tactic library and run dependency ablations."""
import glob
import json
import os

from . import core
from .semantics import SemanticSource
from .tactics import extract_tactic
from .tactics_deps import analyze_dependencies


def _spec_for_dir(name):
    if name == "nine":
        return core.nine_spec(36521307), "nine", 36521307
    if name.startswith("elf_s"):
        return core.starter_spec(core.ELF_CAND, 13597785), core.ELF_CAND, 13597785
    if name.startswith("elf_"):
        starter = int(name.split("_")[1])
        return core.starter_spec(core.ELF_CAND, starter), core.ELF_CAND, starter
    if name.startswith("math_"):
        starter = int(name.split("_")[1])
        return core.starter_spec(core.MATH_CAND, starter), core.MATH_CAND, starter
    return None, None, None


def build_library():
    lib = []
    sources = {}
    for summary_path in sorted(glob.glob(str(
            core.R8_DIR / "r8_independent" / "*" / "summary.json"))):
        dname = os.path.basename(os.path.dirname(summary_path))
        spec, deck, starter = _spec_for_dir(dname)
        if spec is None:
            continue
        key = (str(spec.get("name")), tuple(spec.get("extra", ())))
        if key not in sources:
            src = SemanticSource("hybrid")
            facts = src.load_all(core.semantic_scope(spec))
            sources[key] = (src, facts)
        src, facts = sources[key]
        for p in sorted(glob.glob(str(
                core.R8_DIR / "r8_independent" / dname / "targets" / "*.json"))):
            row = json.loads(open(p, encoding="utf-8").read())
            if row.get("outcome") != "engine_verified":
                continue
            plan = (row.get("plan") or {}).get("steps") or []
            exec_res = {"final": (row.get("exec") or {}).get("final") or {}}
            tac = extract_tactic(row.get("goal") or {}, spec, plan,
                                 exec_res, facts)
            tac["source_dir"] = dname
            tac["target_id"] = row.get("id")
            lib.append(tac)
    return lib, sources


def run_tactics(out_sub="r8_tactics"):
    lib, sources = build_library()
    routes_path = core.R8_DIR / "r8_routes" / "routes.json"
    deps = []
    if routes_path.exists():
        routes = json.loads(routes_path.read_text(encoding="utf-8"))["routes"]
        for r in routes:
            if not r.get("engine_verified"):
                continue
            if r["name"] not in ("elf_full", "elf_22850702",
                                 "math_88021907", "math_set_fact"):
                continue
            spec = (core.nine_spec(r["starter"]) if r["deck"] == "nine"
                    else core.starter_spec(r["deck"], r["starter"]))
            key = (str(spec.get("name")), tuple(spec.get("extra", ())))
            if key not in sources:
                src = SemanticSource("hybrid")
                facts = src.load_all(core.semantic_scope(spec))
                sources[key] = (src, facts)
            src, facts = sources[key]
            tac = extract_tactic(r["goal"], spec, r["plan"],
                                 {"final": r.get("final") or {}}, facts)
            analysis = analyze_dependencies(
                spec, r["goal"], src, facts, tac,
                max_expansions=700, time_limit=6.0)
            deps.append({"route": r["name"], "tactic": tac,
                         "dependency_analysis": analysis})
    out = {"schema": "r8_tactic_library_v1",
           "tactic_count": len(lib), "tactics": lib,
           "dependency_analyses": deps}
    path = core.R8_DIR / out_sub / "tactic_library.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    for src, _facts in sources.values():
        src.close()
    return path


def main():
    print(json.dumps({"tactics": str(run_tactics())}))


if __name__ == "__main__":
    main()
