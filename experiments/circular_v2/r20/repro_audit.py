"""P0 audit: re-verify R19 frozen artifacts, definitions and V_i(k)."""
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict

from ..r19 import paths as P19
from . import paths
from .repro_audit_checks import (audit_budget, audit_extraction,
                                 audit_hands_and_seeds, audit_v_table,
                                 audit_validation)


def _load(name):
    return P19.read_json(P19.OUT / name)


def audit_manifest():
    man = _load("acceptance_frozen_manifest.json")
    rows = []
    for f in man.get("files") or []:
        p = paths.ROOT / f["path"]
        exists = p.exists()
        cur = paths.sha_file(p) if exists else None
        rows.append({"path": f["path"], "exists": exists,
                     "expected": f["sha256"], "actual": cur,
                     "ok": exists and cur == f["sha256"]})
    return {"manifest": {k: v for k, v in man.items() if k != "files"},
            "files": rows, "all_ok": all(r["ok"] for r in rows),
            "missing": [r["path"] for r in rows if not r["exists"]]}


def audit_counts(db, answers):
    ok = [t for t in db["tactics"] if t.get("ok")]
    route_digests = [t.get("source_route_digest") for t in ok]
    sigs = defaultdict(list)
    for t in ok:
        sigs[t.get("constraint_signature")].append(
            {"tactic_id": t["tactic_id"], "case_id": t.get("case_id"),
             "group": t.get("deck_group")})
    dup_sig = [v for v in sigs.values() if len(v) > 1]
    verified = sum(1 for a in answers.values() if a.get("verified"))
    return {
        "r18_answers": len(answers), "r18_verified": verified,
        "tactics_ok": len(ok), "unique_route_digests": len(set(route_digests)),
        "duplicate_route_digests": [k for k, n in
                                    Counter(route_digests).items() if n > 1],
        "constraint_clusters": len(sigs),
        "duplicate_signature_groups": dup_sig,
        "duplicate_signature_extra_entries": sum(len(v) - 1 for v in dup_sig),
    }


def cluster_id_determinism(db):
    ok = [t for t in db["tactics"] if t.get("ok")]
    if not ok:
        return {}
    sig = ok[0]["constraint_signature"]
    stored = ok[0].get("cluster_id")
    code = ("import builtins;print(abs(hash(%r)) %% 100000000)" % sig)
    vals = []
    for seed in ("0", "1", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        try:
            out = subprocess.check_output([sys.executable, "-c", code],
                                          env=env, text=True).strip()
        except Exception as exc:
            out = f"error:{exc}"
        vals.append({"PYTHONHASHSEED": seed, "value": out})
    return {"stored_cluster_id": stored, "recomputed_values": vals,
            "deterministic": len({v["value"] for v in vals}) == 1,
            "uses_builtin_hash": True}


def run():
    acc = _load("acceptance.json")
    q = P19.read_json(P19.R18_OUT / "testset_queries.json")
    answers = P19.read_json(P19.R18_OUT / "testset_answers.json")["answers"]
    db = _load("tactics_db_refined.json")
    subset_docs = {}
    for p in sorted(P19.OUT.glob("subsets_*.json")):
        d = P19.read_json(p)
        subset_docs[d["case_id"]] = d
    out = {
        "manifest": audit_manifest(),
        "counts": audit_counts(db, answers),
        "cluster_id_determinism": cluster_id_determinism(db),
        "v_table_audit": audit_v_table(),
        "validation_audit": audit_validation(db, subset_docs),
        "hands_and_seeds": audit_hands_and_seeds(acc, q),
        "budget": audit_budget(acc),
        "extraction_audit": audit_extraction(db),
    }
    paths.write_json(paths.OUT / "r19_repro_audit.json", out)
    return out


if __name__ == "__main__":
    r = run()
    print(json.dumps({
        "manifest_ok": r["manifest"]["all_ok"],
        "counts": r["counts"],
        "extraction_affected": r["extraction_audit"]["affected_count"],
        "hand_mismatch_count": r["hands_and_seeds"]["hand_mismatch_count"],
        "budget": r["budget"]}, ensure_ascii=False, indent=1))
