"""Search isolation audit and freeze manifest for R25.9."""
import hashlib
import re
import time
from pathlib import Path

from . import paths as P

SOLVER_CORE = [
    "poolindex.py", "universe.py", "universe_enablers.py",
    "extra_planner.py", "extra_materials.py", "tactic_discover.py",
    "discover_target.py", "tactic_model.py", "tactic_model_util.py",
    "composition_rel.py", "composition_effect.py",
    "composition_relations.py", "composition.py", "counterfactual_set.py",
    "counterfactual_extra.py", "joint.py", "joint_cf.py", "recipes.py",
    "recipes_req.py", "recipes_fill.py", "recipes_counts.py", "handeval.py",
    "build_core.py", "build_discover.py", "build_select.py", "deck_verify.py",
    "poolpatch.py", "semcache.py", "engine_choose.py", "engine_pending.py",
    "engine_play.py", "engine_checks.py",
]
SUSPICIOUS = ["r258_results", "r257", "r256_results", "r254_results",
              "r25_results", "r23/decks", "acceptance/", "exp_a_known",
              "counterfactual_report", "KNOWN_CARD", "witch_strike"]
CARD_RE = re.compile(r"\b(\d{5,})\b")


def _sha(path):
    p = Path(path)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def scan_core():
    rows = []
    for name in SOLVER_CORE:
        p = P.R259 / name
        txt = p.read_text(encoding="utf-8") if p.exists() else ""
        hits = sorted({s for s in SUSPICIOUS if s in txt})
        cids = sorted({m for m in CARD_RE.findall(txt)
                       if 1000 <= int(m) <= 20000000})
        rows.append({"file": name, "exists": p.exists(),
                     "suspicious_tokens": hits, "hardcoded_cids": cids})
    return rows


def runtime_pool_isolation():
    from experiments.circular_v2.r255 import support_index as SI
    from . import mixed_pools as MP, poolindex as PI, poolpatch as PP
    doc = MP.load_pool("mixed_50")
    idx = PI.PoolIndex("mixed_50", doc["main_cids"], doc["extra_cids"])
    PP.patch_support(idx)
    all_cards = set(idx.cids)
    probe = 89631139
    out = SI.first_support({"codes": [probe]}, limit=1, zone="DECK")
    out2 = SI.first_support({"type_groups": [{"mask": 1,
                                             "names": ["TYPE_MONSTER"],
                                             "all": False}]},
                            limit=3, zone="DECK")
    out3 = SI.first_support({"type_groups": [{"mask": 1,
                                             "names": ["TYPE_MONSTER"],
                                             "all": False}]},
                            limit=3, zone="DECK")
    return {
        "probe_nonpool_card": probe,
        "probe_in_pool": probe in all_cards,
        "patched_returned_nonpool": [c for c in out if c not in all_cards],
        "patched_query": out,
        "patched_result": out2,
        "all_in_pool": all(c in all_cards for c in out2),
        "deterministic": out2 == out3,
        "patched_flag": bool(getattr(SI.first_support, "_r259_pool", False)),
    }


def solver_reads_history_check():
    """Check that solver core never opens historical result files."""
    findings = []
    for name in SOLVER_CORE:
        p = P.R259 / name
        txt = p.read_text(encoding="utf-8") if p.exists() else ""
        for ln, line in enumerate(txt.splitlines(), 1):
            if "read_json" in line or "open(" in line or "read_text" in line:
                if any(tok in line for tok in
                       ("r25", "r254", "r256", "r257", "r258", "r23",
                        "cases", "acceptance")):
                    findings.append({"file": name, "line": ln, "text": line.strip()})
    return findings


def freeze_manifest(seed=259):
    P.ensure(P.FREEZE)
    pools = {}
    for name in ("mixed_50", "mixed_100", "mixed_200", "mixed_500",
                 "mixed_1000", "heldout", "all"):
        p = P.POOLS / ("%s.json" % name)
        if p.exists():
            pools[name] = {"sha256_file": _sha(p),
                           "sha256_field": P.read_json(p).get("sha256")}
    caches = {}
    for name in ("mixed_50", "mixed_100", "mixed_200", "mixed_500",
                 "mixed_1000", "heldout", "all"):
        p = P.CACHE / ("sem_%s.json" % name)
        if p.exists():
            caches[name] = {"sha256": _sha(p), "bytes": p.stat().st_size}
    mods = {}
    for p in sorted(P.R259.glob("*.py")):
        mods[p.name] = {"sha256": _sha(p), "bytes": p.stat().st_size}
    man = {"schema": "r259_freeze_v1", "seed": int(seed),
           "created": time.strftime("%Y-%m-%d %H:%M:%S"),
           "pools": pools, "sem_caches": caches, "modules": mods,
           "freeze_notes": [
               "mixed_50..1000 and heldout generated once with seed=259 and "
               "kept frozen; heldout excluded hero/speedroid decks",
               "experiment E freeze file recorded before its discovery run",
               "all engine results record seed=7 for ocgcore shuffles"]}
    P.write_json(P.FREEZE / "manifest.json", man)
    return man


def run_all(seed=259):
    P.ensure(P.FREEZE)
    out = {
        "core_scan": scan_core(),
        "runtime_pool_isolation": runtime_pool_isolation(),
        "solver_history_reads": solver_reads_history_check(),
        "manifest": freeze_manifest(seed=seed),
    }
    flags = [r for r in out["core_scan"]
             if r["suspicious_tokens"] or r["hardcoded_cids"]]
    out["summary"] = {
        "n_core_files": len(out["core_scan"]),
        "flagged_core_files": flags,
        "runtime_pool_isolation_ok": (
            not out["runtime_pool_isolation"]["patched_returned_nonpool"] and
            out["runtime_pool_isolation"]["all_in_pool"] and
            out["runtime_pool_isolation"]["deterministic"]),
        "solver_history_read_count": len(out["solver_history_reads"]),
    }
    P.write_json(P.OUT / "experiments" / "isolation_audit.json", out)
    print("AUDIT flags=%d runtime_ok=%s history_reads=%d" % (
        len(flags), out["summary"]["runtime_pool_isolation_ok"],
        out["summary"]["solver_history_read_count"]), flush=True)
    return out["summary"]
