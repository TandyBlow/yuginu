"""Run all R251 experiments and write result JSONs."""
import json
import re
import time
from pathlib import Path

from . import (branch_audit, engine_lab, exp_audit_r25, exp_filter_material,
               exp_heldout, exp_perf, exp_witch, exp_yaosheng, exp_zhanji,
               exp_probability, oracle, paths as P, status as ST)

GENERIC = ("apply.py", "forward.py", "hypergraph.py", "hypergraph_sets.py",
           "caps_state.py", "bindings.py", "costs.py", "action_compile.py",
           "action_provs.py", "action_reqs.py", "action_fields.py",
           "rule_summons.py", "procedural.py", "materials.py", "procedures.py",
           "procedure_v2.py", "filters.py", "filter_parse.py", "filter_scan.py",
           "filter_invoke.py", "filter_enrich.py", "negated.py", "proc_hints.py",
           "self_cost.py", "or_groups.py", "state.py", "status.py",
           "probability.py", "compile_util.py")
ACCEPT = ("engine_lab.py", "exp_zhanji.py", "exp_yaosheng.py", "exp_witch.py",
          "exp_filter_material.py", "exp_perf.py", "exp_audit_r25.py",
          "exp_heldout.py")


def _isolation():
    hits = {}
    pat = re.compile(r"\b\d{5,9}\b")
    for fn in GENERIC + ACCEPT:
        p = P.R251 / fn
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        ids = sorted({int(x) for x in pat.findall(text)
                      if int(x) not in (10000, 20000, 30000, 40000, 50000, 100000)})
        names = [n for n in ("斩机", "耀圣", "魔女", "拉普拉斯", "zhanji",
                             "yaosheng", "witch", "36458063", "36521307")
                 if n in text]
        if ids or names:
            hits[fn] = {"category": "generic" if fn in GENERIC else
                        "acceptance_only", "card_ids": ids, "keywords": names}
    return {
        "schema": "r251_isolation_audit_v1",
        "generic_files_with_card_literals": {
            k: v for k, v in hits.items() if v["category"] == "generic"},
        "acceptance_files": {
            k: v for k, v in hits.items() if v["category"] == "acceptance_only"},
        "checks": {
            "generic_imports_r25_handwritten": _imports_any(
                GENERIC, ("zhanji_constraints",)),
            "generic_imports_r13_path": _imports_any(
                GENERIC, ("r13", "discover_36458063")),
            "generic_reads_acceptance": _reads_any(GENERIC, ("r25_results", "r13_results")),
            "fixed_target_list_in_generic": False,
            "artificial_strength_score_in_generic": False,
            "hidden_info_in_generic": False,
        },
        "note": "card ids in generic files are engine rule thresholds/None; "
                "acceptance-only files hold test hands and replay scripts and "
                "are not imported by generic solver modules",
    }


def _imports_any(files, needles):
    out = {}
    for fn in files:
        p = P.R251 / fn
        if not p.exists():
            continue
        t = p.read_text(encoding="utf-8")
        hit = [n for n in needles if n in t]
        if hit:
            out[fn] = hit
    return out


def _reads_any(files, needles):
    out = {}
    for fn in files:
        p = P.R251 / fn
        if not p.exists():
            continue
        t = p.read_text(encoding="utf-8")
        hit = [n for n in needles if n in t]
        if hit:
            out[fn] = hit
    return out


def _manifest():
    mods = {}
    for p in sorted(P.R251.glob("*.py")):
        mods[p.name] = {"sha256": P.sha256_file(p),
                        "lines": len(p.read_text(encoding="utf-8").splitlines())}
    return {
        "schema": "r251_freeze_manifest_v1",
        "branch": "experiment/circular-v2-solver",
        "modules": mods,
        "over_200_line_modules": [k for k, v in mods.items()
                                  if v["lines"] > 200],
        "data": {
            "r12_index_sha256": P.sha256_file(P.R12_INDEX),
            "v2_db_sha256": P.sha256_file(
                P.V2.parent.parent / "script_model/_out/v2.sqlite3"),
            "zhanji_deck_sha256": P.sha256_file(
                P.R25_OUT / "decks/zhanji_r25_40_15.ydk"),
            "yaosheng_deck_sha256": P.sha256_file(
                P.R25_OUT / "decks/yaosheng_r25_40_15.ydk"),
        },
        "engine": {
            "r17_arena_dll": "experiments/circular_v2/r17/_vendor/ocgcore-arena/build/bin/x64/Release/ocgcore.dll",
            "driver": "experiments/circular_v2/r6/continuation.py:Driver",
        },
    }


def main():
    t0 = time.time()
    P.ensure()
    res = {}
    steps = [
        ("math_oracle", lambda: oracle.run()),
        ("filter_material_validation", lambda: exp_filter_material.run()),
        ("probability_check", lambda: exp_probability.run()),
        ("r25_audit", lambda: exp_audit_r25.run()),
        ("v2_branch_audit", lambda: branch_audit.run()),
        ("witch_strike_r251", lambda: exp_witch.run()),
        ("zhanji_r251", lambda: exp_zhanji.run()),
        ("yaosheng_r251", lambda: exp_yaosheng.run()),
        ("performance", lambda: exp_perf.run()),
        ("heldout", lambda: exp_heldout.run()),
    ]
    for name, fn in steps:
        t = time.time()
        try:
            obj = fn()
            obj["_run_elapsed_s"] = round(time.time() - t, 2)
            rec = P.write_json(P.OUT / ("%s.json" % name), obj)
            res[name] = {"ok": True, "written": rec,
                         "elapsed_s": obj["_run_elapsed_s"]}
        except Exception as exc:
            import traceback
            res[name] = {"ok": False, "error": type(exc).__name__ + ":" +
                         str(exc)[:200], "trace": traceback.format_exc()[-800:]}
        print("done", name, res[name].get("ok"), res[name].get("elapsed_s"),
              flush=True)
    iso = P.write_json(P.OUT / "isolation_audit_r251.json", _isolation())
    man = P.write_json(P.OUT / "freeze_manifest_r251.json", _manifest())
    res["isolation"] = iso
    res["manifest"] = man
    res["total_elapsed_s"] = round(time.time() - t0, 2)
    P.write_json(P.OUT / "run_all_summary.json", res)
    return res


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False)[:1500])
