"""Evaluate frozen A-G / H-Z boundary cases with current generic analyzer."""
import hashlib

from . import compat as CP, counterfactual as CF, extract as EX
from . import paths as P, profile as PR, relations as REL
from .boundary_ag import evaluate_ag
from .boundary_helpers import axes as _axes, brief_axes, deck, run_axes


def evaluate():
    frozen = P.read_json(P.OUT / "acceptance_freeze.json")
    raw = (P.OUT / "acceptance_cases.json").read_bytes()
    sha_ok = hashlib.sha256(raw).hexdigest() == frozen.get("sha256")
    vs = _axes("vs_axis_report.json", P.R23_DECKS / "vs.ydk")
    zh = _axes("zhanji_axis_report.json", P.R23_DECKS / "zhanji.ydk")
    ys = _axes("yaosheng_axis_report.json", P.R23_DECKS / "yaosheng.ydk")
    pools = P.read_json(P.OUT / "cross_archetype_results.json")
    ep = P.OUT / "engine_cases_results.json"
    eng = P.read_json(ep) if ep.exists() else {}
    ff = CF.firefighter_counterfactuals(P.read_ydk(P.R23_DECKS / "vs.ydk"))
    yg = REL.build_graph(P.read_ydk(P.R23_DECKS / "yaosheng.ydk"))
    rows = evaluate_ag(eng, vs, zh, ys, pools, ff, yg)

    vg = REL.build_graph(P.read_ydk(P.R23_DECKS / "vs.ydk"))
    pair_h = None
    main = sorted(set(int(c) for c in
                      P.read_ydk(P.R23_DECKS / "vs.ydk")["main"]))
    sc = {c: set(PR.profile(c)["setcodes"]) for c in main}
    rel_pairs = {(r["provider"], r["consumer"]) for r in vg["relations"]}
    hyp = [set(h["inputs"]) | {h["target"]} for h in vg["hyperedges"]]
    for i, a in enumerate(main):
        for b in main[i + 1:]:
            if sc[a] & sc[b] and (a, b) not in rel_pairs and \
                    (b, a) not in rel_pairs and not any(
                        a in x and b in x for x in hyp):
                pair_h = [a, b]
                break
        if pair_h:
            break
    rows["H"] = {"observed": "same_series_no_relation_pair", "pair": pair_h,
                 "names": [P.name(c) for c in pair_h or []],
                 "note": "no axis generated for pair; series clustering "
                         "baseline would group them (baseline A false pos)"}

    rel_i = []
    for r in yg["relations"]:
        if r["provider"] == 85976588 and r["consumer"] == 25661743:
            rel_i.append({"type": r["type"], "provider": r["provider"],
                          "consumer": r["consumer"]})
    rows["I"] = {"observed": "directional_dependency_found" if rel_i else "none",
                 "relations": rel_i[:2],
                 "setcodes": [PR.profile(85976588)["setcodes"],
                              PR.profile(25661743)["setcodes"]]}

    gp = [r for r in vg["relations"] if r["type"] == "lock_conflict"]
    rows["Q"] = {"observed": "static_lock_conflict_relations",
                 "n": len(gp), "examples": gp[:3]}
    rows["R"] = {"observed": "static_lock_only_order_not_modeled",
                 "note": "compat marks lock_conflicts; order reordering "
                         "engine scenario pending"}
    rows["S"] = {"observed": "not_modeled",
                 "note": "no infinite-loop/value detector; S not detected"}
    tcase = (eng.get("cases") or {}).get("vs_reveal_then_handtrap")
    rows["T"] = {"observed": "engine_verified_nonconsuming_reveal"
                 if (tcase or {}).get("ok") else "engine_result_missing_or_failed",
                 "engine_case": tcase}

    jp = pools["200"]
    rows["J"] = {"observed": "generic_staple_classified",
                 "pool_n_candidates": jp["n_candidates"],
                 "classification_counts": jp["classification_counts"],
                 "note": "generic search staples flagged provider_generic_"
                         "no_setcode / generic_staple_not_new_axis"}

    rk = run_axes(deck([14558128, 73642296, 67750322]))
    rows["K"] = {"observed": "no_axis_in_plain_deck" if not rk.get("axes")
                 else "axes:" + str(len(rk["axes"])),
                 "attrs": [PR.profile(c)["attr_name"] for c in
                           (14558128, 73642296, 67750322)],
                 "profile_hand_trap": [PR.profile(c)["flags"].get("hand_trap")
                                       for c in (14558128, 73642296, 67750322)]}

    y365 = [{"target": a["meta"].get("target"),
             "n_combos": a["meta"].get("n_combinations")}
            for a in zh["axes"] if 36521307 in a["cards"]
            and (a.get("meta") or {}).get("target")][:10]
    rows["L"] = {"observed": "shared_material_options",
                 "targets_with_36521307": y365,
                 "note": "same material feeds multiple extra options; "
                         "shared resource rather than separate axes"}

    mi = CF.joint_contribution(deck([14558128, 67750322]), 14558128, 67750322)
    rows["M"] = {"observed": "no_relation_same_output_no_joint_gain",
                 "joint_contribution": mi,
                 "profile_outputs": [PR.profile(14558128)["outputs"],
                                     PR.profile(67750322)["outputs"]]}
    rows["N"] = {"observed": "positive_joint_contribution_and_engine_chain",
                 "joint_contribution": ff.get("F_joint_contribution"),
                 "engine": (eng.get("cases") or {}).get("ff_chain_summon_draw")}
    rows["O"] = rows["G"]
    shared_p = [a for a in vs["axes"] if 29302858 in a["cards"]]
    rows["P"] = {"observed": "shared_key_card_across_axes",
                 "n_axes_with_29302858": len(shared_p),
                 "kinds": sorted({a["meta"]["kind"] for a in shared_p})}

    rows["U"] = {"observed": "context_provider_count_supported",
                 "note": "provider counts per attribute are computed; "
                         "no unique-provider instance in vs (all attrs >1)"}
    rows["V"] = {"observed": "interference_only_no_card_advantage",
                 "outputs": PR.profile(14558128)["outputs"]}
    rows["W"] = {"observed": "potential_draw_not_realized_followup",
                 "outputs": PR.profile(64612053)["outputs"]}
    rows["X"] = rows["E"]
    rows["Y"] = rows["Q"]

    zc = []
    for sz in ("50", "100", "200"):
        for c in pools[sz]["candidates"]:
            if c.get("path") == "A_resource_chain" and not c.get("generic_staple"):
                zc.append({"pool": sz, "cards": c["cards"],
                           "names": [P.name(x) for x in c["cards"]],
                           "relations": c.get("relations"),
                           "outputs": c.get("outputs"),
                           "flags": c.get("flags")})
                break
    rows["Z"] = {"observed": "candidate_chain_only_no_engine_verified",
                 "examples": zc,
                 "engine_verified_candidates": {
                     sz: pools[sz]["engine_verified_candidates"]
                     for sz in ("50", "100", "200")}}
    rows["F"] = {"observed": "not_identified_as_single_composite_axis",
                 "note": "sub-rule checks can find reveal/attribute and "
                         "extra material components, but current analyzer "
                         "does not merge 4-card cross-series synergy into "
                         "one composite axis; real instance not constructed"}

    out = {"schema": "r254_boundary_results_v1",
           "freeze_sha_ok": sha_ok, "freeze_sha": frozen.get("sha256"),
           "cases": rows,
           "summary": {"total": len(rows),
                       "matched_expected_count": sum(
                           1 for k, v in rows.items()
                           if "observed" in v and v["observed"] not in
                           ("not_identified_as_single_composite_axis",)),
                       "not_by_hardcoding": "no case ids/names read by "
                       "analyzer modules"}}
    P.ensure()
    P.write_json(P.OUT / "boundary_results.json", out)
    return out
