"""Run formal experiments A-E and re-export methods/controls/audit runners."""
import time

from . import eval_sem as ES, paths as P, pipeline as PL, pools as PO
from .exp_common import _brief, _save
from .exp_methods import run_audit, run_degrade, run_iteration, run_methods


def run_experiments(pool_ref="small", name_prefix="exp",
                    max_evals=140):
    out = {}
    t0 = time.time()
    out["A"] = _brief(PL.build(pool_ref, mode="target", target=88021907,
                               granted=17946349,
                               seed=256, max_evals=max_evals,
                               name="%s_A_target_laplace" % name_prefix))
    out["B"] = _brief(PL.build(pool_ref, mode="theme", theme="mathmech",
                               seed=256, max_evals=max_evals,
                               name="%s_B_theme_mathmech" % name_prefix))
    out["C"] = _brief(PL.build(pool_ref, mode="free", seed=256,
                               max_evals=max_evals,
                               name="%s_C_free" % name_prefix))
    out["elapsed_ABC_s"] = round(time.time() - t0, 2)
    _save("%s_ABC" % name_prefix, out)
    return out


def run_D(pool_ref="small", name_prefix="exp", prefix=None):
    name_prefix = prefix or name_prefix
    out = {}
    for tag, cl, ban in (("cap3", 3, False), ("cap2", 2, False),
                         ("cap1", 1, False),
                         ("banlist2026_1", 3, True)):
        rec = PL.build(pool_ref, mode="free", copy_limit=cl,
                       use_banlist=ban, seed=256, max_evals=110,
                       name="%s_D_%s" % (name_prefix, tag))
        b = _brief(rec)
        if rec.get("ok"):
            m = rec["metrics"]
            b["copy_limit"] = cl
            b["banlist"] = ban
            b["compare"] = {
                "startup": m["A"]["prob_any_startup"],
                "any_tactic": m["A"]["prob_any_tactic"],
                "n_active_tactics": m["n_active_tactics"],
                "opening_duplicate_rate":
                    m["C"]["duplicates"]["prob_any_duplicate_name"],
                "expected_duplicate_pairs":
                    m["C"]["duplicates"]["expected_duplicate_pairs"],
                "normal_summon_tactics": m["C"]["normal_summon_tactics"],
                "multi_ns_starter_prob":
                    m["C"]["normal_summon"]
                    ["prob_multiple_distinct_ns_starters"],
                "routes": m["B"]["expected_routes"],
                "multi_route_prob": m["B"]["prob_multi_route"],
                "handtrap_prob": m["D"]["prob_at_least_one"],
                "compromise_no_full":
                    m["C"]["prob_no_full_but_compromise"],
                "usable_card_ratio":
                    m["C"]["expected_tactic_cards_used"] / 5.0,
                "extra_reachability":
                    m["F"]["expected_distinct_extra_used"],
                "distinct_main": m["distinct_main"],
                "runtime_s": rec["elapsed_s"],
                "n_evaluated": rec["n_evaluated"],
            }
        out[tag] = b
    _save("%s_D_copy_limits" % name_prefix, out)
    return out


def run_E(pool_ref="small", name_prefix="exp", prefix=None):
    name_prefix = prefix or name_prefix
    out = {}
    p = PO.load_pool(pool_ref)
    wm = [int(c) for c in p["main_cids"]]
    if 36458063 not in wm:
        wm.append(36458063)
    wp = dict(p)
    wp["name"] = "witch_attempt"
    wp["main_cids"] = sorted(set(wm))
    wp["main_count"] = len(wp["main_cids"])
    wp["sha256_main"] = P.canonical_sha(wp["main_cids"])
    P.write_json(P.POOL_DIR / "witch_attempt.json", wp)
    from experiments.circular_v2.r255 import semantics as SM
    semw = ES.card_sem(36458063)
    acts = SM.card_actions(36458063)
    out["witch_semantics"] = {
        "cid": 36458063, "sem": semw,
        "actions": [{k: a.get(k) for k in
                     ("eid", "kind", "tkind", "conditions", "external",
                      "text")} for a in acts],
        "note": "requires opponent negating a summon/effect; r255 semantics "
                "has external_trigger/opp_monster_effect_on_field only",
    }
    from . import discover_main as DM
    disc = DM.discover(wp, starts=[36458063], max_plans=4, max_verify=4,
                       time_limit=20)
    out["witch_discovery"] = {
        "n_plans_checked": disc["n_plans_checked"],
        "n_candidates": disc["n_candidates"],
        "verified": [{"id": t["id"], "steps": t["steps"],
                      "H": t["H"], "D": t["D"]} for t in disc["verified"]],
        "failed": disc["failed"][:4],
        "start_log": disc["start_log"],
    }
    out["witch_supported"] = bool(disc["verified"])
    ctrl = PL.build(pool_ref, mode="card", around_card=14025912, seed=256,
                    max_evals=110, name="%s_E_control_equation" % name_prefix)
    out["control"] = _brief(ctrl)
    out["control_card"] = {"cid": 14025912, "name": "斩机方程式",
                           "why": "solver-covered; activation needs Mathmech "
                                  "in grave (special condition), low "
                                  "standalone value"}
    _save("%s_E_around_card" % name_prefix, out)
    return out
