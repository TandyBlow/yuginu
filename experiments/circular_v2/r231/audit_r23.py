"""Audit R23 acceptance sources, corrected expectations and true acceptance."""
import json
import time

from . import decks as DK
from . import eval_helpers as EH
from . import paths
from . import role_v2 as R
from .audit_data import (CONFLICTS, _check, _engine_map, _has, _load,
                         _r231_user_rows)


def run():
    t0 = time.perf_counter()
    exp = _load("expected_frozen.json")
    mo = _load("model_output.json")
    rep = _load("acceptance_report.json")
    r231_rows = _r231_user_rows()
    eng = _engine_map()
    audit_user, audit_held = [], []
    for grp in exp["user_cases"]:
        for c in grp["cards"]:
            cid, deck = int(c["cid"]), c["deck"]
            m = mo["user"].get(str(cid)) or {}
            roles = set((m.get("roles") or {}).keys())
            orig = _check(roles, c["expected_present"], c["expected_absent"])
            r231 = [r for r in r231_rows if r["cid"] == cid and
                    r["deck"] == deck]
            conf = CONFLICTS.get(cid)
            source = ["user_provided_definition"]
            if conf:
                source.append(conf["source"])
            if eng.get(str(cid)):
                source.append("engine_verified_fact")
            audit_user.append({
                "case": grp["id"], "cid": cid, "deck": deck,
                "source": sorted(set(source)),
                "original_expected_present": c["expected_present"],
                "original_expected_absent": c["expected_absent"],
                "original_r23_result": {"roles": sorted(roles),
                                        "passed": orig["passed"],
                                        "missing": orig["missing"],
                                        "unexpected": orig["unexpected"]},
                "modification": None if not conf else {
                    "changed": True, "reason": conf["reason"],
                    "corrected_expected_present": conf["corrected_present"],
                    "corrected_expected_absent": conf["corrected_absent"]},
                "corrected_r231_results": [
                    {"context": r["context"], "roles": r["roles"],
                     "passed": r["passed"], "missing": r["missing"],
                     "unexpected": r["unexpected"]} for r in r231],
                "note": c.get("note"),
            })
    for c in exp["heldout_cases"]:
        cid, deck = int(c["cid"]), c["deck"]
        m = mo["heldout"].get(str(cid)) or {}
        roles = set((m.get("roles") or {}).keys())
        orig = _check(roles, c["expected_present"], c["expected_absent"])
        a = R.analyze_card(cid, DK.load_deck(deck), depth=3, budget=120)
        new_roles = set(a.get("roles") or ())
        new = _check(new_roles, c["expected_present"], c["expected_absent"])
        mod = None
        if "本地模型无对手字段" in (c.get("note") or "") or \
                "本地模型无对手" in (c.get("note") or ""):
            mod = {"changed": True, "reason":
                   "期望按模型缺失对手字段放宽，属实现适配。"}
        src = ["agent_inferred_from_text"]
        if eng.get(str(cid)):
            src.append("engine_verified_fact")
        elif m.get("semantic_status") != "ok":
            src.append("unverified_model_inference")
        if mod:
            src.append("expectation_modified_to_fit_implementation")
        audit_held.append({
            "cid": cid, "deck": deck, "source": sorted(set(src)),
            "original_expected_present": c["expected_present"],
            "original_expected_absent": c["expected_absent"],
            "original_r23_result": {"roles": sorted(roles),
                                    "passed": orig["passed"],
                                    "missing": orig["missing"],
                                    "unexpected": orig["unexpected"]},
            "modification": mod,
            "corrected_r231_result": {"roles": sorted(new_roles),
                                      "passed": new["passed"],
                                      "missing": new["missing"],
                                      "unexpected": new["unexpected"]},
            "semantic_status": m.get("semantic_status"),
            "note": c.get("note"),
        })
    # 真实验收重算
    user_orig_pass = sum(x["original_r23_result"]["passed"]
                         for x in audit_user)
    held_orig_pass = sum(x["original_r23_result"]["passed"]
                         for x in audit_held)
    corrected_user_pass = 0
    corrected_user_cards = {}
    for x in audit_user:
        conf = CONFLICTS.get(x["cid"])
        if conf:
            ok = _check(set(x["original_r23_result"]["roles"]),
                        conf["corrected_present"],
                        conf["corrected_absent"])["passed"]
        else:
            ok = x["original_r23_result"]["passed"]
        corrected_user_pass += ok
        corrected_user_cards.setdefault(x["cid"], []).append(ok)
    r231_pass = sum(r["passed"] for r in r231_rows)
    r231_cards = {}
    for r in r231_rows:
        r231_cards.setdefault(r["cid"], []).append(r["passed"])
    held_new_pass = sum(x["corrected_r231_result"]["passed"]
                        for x in audit_held)
    summary = {
        "r23_reported": {"user": rep["user"]["summary"],
                         "heldout": rep["heldout"]["summary"]},
        "r23_original_recomputed": {
            "user_cards_matched": user_orig_pass, "user_cards_total":
            len(audit_user),
            "heldout_cards_matched": held_orig_pass,
            "heldout_cards_total": len(audit_held)},
        "r23_true_acceptance_with_corrected_expectations": {
            "user_cards_matched": corrected_user_pass,
            "user_cards_total": len(audit_user),
            "lenient_excluding_fire_test_design":
            corrected_user_pass + (1 if not corrected_user_cards.get(
                85106525, [False])[0] else 0),
            "note": "篝火按原 hero 环境测不出目标，属测试环境不足；"
                    "严格计为未通过，宽限计为测试设计问题。"},
        "r231_user_frozen_eval": {
            "entries_passed": r231_pass, "entries_total": len(r231_rows),
            "cards_all_pass": sum(all(v) for v in r231_cards.values()),
            "cards_total": len(r231_cards)},
        "r23_heldout_rechecked_with_r231_model": {
            "passed": held_new_pass, "total": len(audit_held)},
        "conflict_cards": sorted(CONFLICTS),
    }
    out = {"schema": "r231_audit_r23_v1", "user_cards": audit_user,
           "heldout_cards": audit_held, "summary": summary,
           "elapsed_s": round(time.perf_counter() - t0, 3),
           "note": "只读历史冻结文件；校正结果另存，不覆盖原报告。"}
    paths.write_json(paths.OUT / "r23_acceptance_audit.json", out)
    return out
