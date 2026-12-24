"""Audit the six R19 constraint-validation FP inputs by reconstruction."""
import copy
import json
import time
from collections import Counter

from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import paths as P19
from ..r19 import validate_r18_core as C
from . import paths
from . import plan_extract
from . import plan_runner


def reconstruct_fp(row, tactic, case, spec, corpus):
    cl = (tactic.get("clauses") or [tactic])[0]
    hm = {int(k): int(v) for k, v in (cl.get("hand_min") or {}).items()}
    need = Counter(int(c) for c, n in hm.items() for _ in range(n))
    req_pos, extra_pos = [], []
    for i, code in enumerate(spec["deck"][:6]):
        if need.get(int(code), 0) > 0:
            need[int(code)] -= 1
            req_pos.append(i)
        else:
            extra_pos.append(i)
    target_hand = sorted(int(x) for x in row["hand"])
    for kind, positions, count in (("pos", extra_pos, 2),
                                   ("neg", req_pos, 2)):
        for k, pos in enumerate(positions[:count]):
            j = 6 + ((17 * 13 + k * 7 + pos * 3) %
                     (len(spec["deck"]) - 6))
            s2 = copy.deepcopy(spec)
            s2["deck"][pos], s2["deck"][j] = s2["deck"][j], s2["deck"][pos]
            if sorted(int(x) for x in s2["deck"][:6]) == target_hand:
                return {"kind": kind, "k": k, "pos": pos, "swap_with": j,
                        "spec": s2}
    return None


def run():
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    rows = P19.read_json(P19.OUT / "constraint_validation.json")["rounds"][0]["rows"]
    fps = [r for r in rows if r["class"].startswith("FP")]
    tactics = {t["tactic_id"]: t for t in P19.read_json(
        P19.OUT / "tactics_db_refined.json")["tactics"] if t.get("ok")}
    cases = {c["case_id"]: c for c in C.load_cases()}
    out = []
    for row in fps:
        tac = tactics[row["tactic_id"]]
        case = cases[tac["case_id"]]
        spec, meta, _prefix = C.prepare(case, corpus)
        rec = reconstruct_fp(row, tac, case, spec, corpus)
        if rec is None:
            out.append({"tactic_id": row["tactic_id"],
                        "case_id": row["case_id"], "error": "not_found"})
            continue
        s2 = rec.pop("spec")
        root = prefix_to_turn(s2, player=1, corpus=corpus).get("prefix") or []
        plan = plan_extract.build_plan(tac, corpus=corpus)
        tiers = {}
        for tier in ("T1", "T2", "T3"):
            r = plan_runner.run_plan(s2, plan, viewer=1, root_prefix=root,
                                     tier=tier, corpus=corpus, max_nodes=1200)
            tiers[tier] = {"status": r.get("status"), "ok": bool(r.get("ok")),
                           "verified": bool((r.get("verified") or {}).get("ok")),
                           "route_len": r.get("route_len"),
                           "elapsed_sec": r.get("elapsed_sec")}
        sr = run_search(s2, prefix=root, player=1, algo="H1", budget=400,
                        time_limit=5.0, information_mode="public_info",
                        verify=True, corpus=corpus)
        rep = sr.get("independent_replay") or {}
        sr_win = bool(sr.get("found") and rep.get("ok") and
                      (rep.get("win") or {}).get("status") == "WIN_SELF")
        out.append({
            "tactic_id": row["tactic_id"], "case_id": row["case_id"],
            "source": row["source"], "r19_reason": row.get("reason"),
            "reconstruction": rec, "hand": row["hand"],
            "plan_tiers": tiers,
            "search_400": {"status": sr.get("status"), "win": sr_win,
                           "expansions": (sr.get("stats") or {}).get(
                               "decision_expansions"),
                           "elapsed_sec": (sr.get("stats") or {}).get(
                               "elapsed_sec")},
            "r19_class_wrong": bool(tiers["T1"]["ok"] or sr_win),
            "audit_class": ("A_route_replay_failure_winning_hand"
                            if tiers["T1"]["ok"] else
                            ("D_search_win" if sr_win else "G_unresolved"))})
    summary = {
        "n_fp": len(out),
        "reconstructed": sum(1 for r in out if "error" not in r),
        "plan_T1_win": sum(1 for r in out
                           if r.get("plan_tiers", {}).get("T1", {}).get("ok")),
        "search_400_win": sum(1 for r in out
                              if r.get("search_400", {}).get("win")),
        "constraint_true_winning_hands": sum(
            1 for r in out if r.get("r19_class_wrong")),
        "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "validation_fp_audit.json",
                     {"summary": summary, "cases": out})
    return {"summary": summary, "cases": out}


if __name__ == "__main__":
    print(json.dumps(run()["summary"], ensure_ascii=False, indent=1))
