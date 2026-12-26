"""P0 audit: re-check R25.10.1 route comparisons and code-level assumptions."""
import json

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import paths as P


def _load(name, out_dir):
    import pathlib
    p = pathlib.Path(out_dir) / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def old_facts():
    wei = _load("verified_routes.json", P.R2510_OUT) or []
    wei_route = next((r for r in wei
                      if r.get("route_id") == "r2510-2ff7ebb1cbe0"),
                     wei[0] if wei else {})
    lurrie = _load("lurrie_route.json", P.R25101_OUT) or {}
    opt = _load("optimize_r2510-2ff7ebb1cbe0.json", P.R25101_OUT) or {}
    audit = _load("heuristic_audit.json", P.R25101_OUT) or {}
    inter = _load("interference_compare.json", P.R25101_OUT) or {}
    return {"wei": wei_route, "lurrie": lurrie, "opt": opt,
            "heuristic_audit": audit, "interference_compare": inter}


def build_answers(f):
    w, l = f["wei"], f["lurrie"]
    opt = f["opt"]
    ha = f["heuristic_audit"]
    exps = opt.get("experiments") or {}
    wf, lf = w.get("final_zones") or {}, l.get("final_zones") or {}
    return {
        "Q1_same_hand_deck_extra": {
            "wei_opening": w.get("opening_requirements"),
            "lurrie_opening": l.get("opening_requirements"),
            "wei_deck_req": w.get("deck_req"),
            "lurrie_deck_req": l.get("deck_req"),
            "wei_extra_req": w.get("extra_req"),
            "lurrie_extra_req": l.get("extra_req"),
            "same_hand": False,
            "same_deck_target": True,
            "same_extra_target": True,
            "note": "Wei route requires 2 opening slots (咏圣 + typed Fiend/Light "
                    "discard/return slot); Lurrie route requires 1 opening slot. "
                    "Same fixed component requirements otherwise; opening hands "
                    "are not identical."},
        "Q2_deleted_unconsumed_opening": {
            "wei_route_extra_opening_slot_role": "discard_effect/return cost",
            "lurrie_route_extra_opening_slot": None,
            "note": "R25.10.1 route record only stores one route's opening; it "
                    "did not compare both routes under the same concrete 5-card "
                    "hand, so unconsumed opening cards were not present in the "
                    "comparison. R25.10.2 compares same-hand runs."},
        "Q3_grave_coffin_destination": {
            "wei_grave_coffin": int((wf.get("grave") or {}).get("2463794", 0)),
            "lurrie_grave_coffin": int((lf.get("grave") or {}).get("2463794", 0)),
            "determined_by": [
                "铸魂棺 Link summon and own e1 release (both routes)",
                "锻冶师 e3 cost target choice in Lurrie route: model chose "
                "2463794 first via _pick_from_zone cid ordering",
            ],
        },
        "Q4_blacksmith_return_choices": {
            "legal_filter": "other Fiend/Light monster in grave",
            "lurrie_grave_at_e3": ["97651498 (路里)", "2463794 (镇魂棺)"],
            "model_choice": "2463794 (cid ordering)",
            "alternative_exists": True,
            "note": "Returning 路里 keeps 镇魂棺 in grave; real engine replay "
                    "of this alternative was confirmed in R25.10.1 follow-up."},
        "Q5_grand_coffin_fusion_materials": {
            "effect_material_zones": ["GRAVE"],
            "target_material_rule": "大气吸收者 requires 2 same-attribute "
                                    "Fiend monsters in grave",
            "note": "Multiple legal pairs exist among grave Fiend/Light "
                    "monsters; model combo_cap picks first combinations."},
        "Q6_change_materials_order": {
            "old_optimizer_can_change_order": False,
            "new_r25102_reaches": True,
            "new_evidence": "r25102 solver searches material/order choices; "
                            "see ROUTE_COMPARISON.md and TERMINAL_CAPABILITY_REPORT.md",
        },
        "Q7_grave_count_as_benefit": {
            "route_model_HIGHER_AXES": ["hand_remaining", "field_count",
                                        "grave_count"],
            "yes": True,
            "note": "route_model.py treats grave_count as a higher-is-better "
                    "axis without checking whether grave cards have usable "
                    "effects/materials."},
        "Q8_grave_coffin_value": {
            "grave_actions_on_coffin": "no grave activation in V2 actions; "
                                       "e2 can equip itself from grave but "
                                       "model's equip op is unmodeled",
            "model_realized_value": "none in T0 beyond grave presence as "
                                    "Light Fiend material",
            "text_level_value": "e2 can equip from field/grave to non-Link "
                                "Fiend/Light you control (+600 atk); as a "
                                "Light Fiend in grave it can be returned by "
                                "天国之乱 / 大圣棺 fusion material; next-turn "
                                "use requires opponent window/legal target",
        },
        "Q9_saved_normal_and_hand": {
            "wei_normal_used": w.get("normal_used"),
            "lurrie_normal_used": l.get("normal_used"),
            "same_hand_result": "see ROUTE_COMPARISON.md P3 same-hand runs",
        },
        "Q10_mixed_realized_and_unrealized": {
            "yes": True,
            "capability_predicates_example": (l.get("capability_predicates") or [])[:12],
            "note": "route_model.route_predicates mixes board predicates "
                    "(field/hand/grave), historical action predicates "
                    "(effect:*, summoned:*, searched:*, discarded:*) and "
                    "extra_req into one set; dominates() compares set superset."},
        "Q11_same_signature_different_identity": {
            "formal_state_key": "cid -> count per zone; different cid not merged",
            "route_model_predicates": "cid-specific board/action predicates, "
                                      "but multiplicity/copies collapse in a set",
            "merge_risk": "same cid copies collapse; different cid same "
                          "signature not merged in state_key, but route-level "
                          "capability sets ignore counts",
        },
        "Q12_interference_probes_resolved": {
            "old_implementation": "interference_tools._replay injects a trap "
                                  "and keeps replaying original steps",
            "re_solves_from_post_state": False,
            "new_r25102": "interrupt.py snapshots real engine state then calls "
                          "solve_hand(initial_state=...) without refilling",
        },
        "Q13_optimizer_scope": {
            "single_entity_replacement": True,
            "implementation": "dep.replacement_plan -> single {old: cand} "
                              "mapping; route_match.replay reuses fixed suffix",
            "can_change_surrounding_actions": False,
        },
        "Q14_zero_target_experiments": {
            "counts": {k: v.get("verified_count") for k, v in exps.items()},
            "reasons": {
                "A": "field:2463794 cannot be produced by single replacement "
                     "with fixed suffix; original Wei route leaves coffin in grave",
                "B": "summoned:28803166 predicate is never emitted because "
                     "红泪 is summoned via summon_deck target, not *_summon op",
                "I": "deck_component_cards lower than original impossible with "
                     "fixed suffix replacing one searched card",
                "J": "extra_component_distinct lower than original impossible "
                     "with fixed suffix",
                "K": "requires retaining all original predicates plus new; "
                     "replacement changes searched/discarded identity predicates",
            },
        },
        "Q15_engine_vs_abstract": {
            "old_wei_engine_ok": (w.get("engine_verify") or {}).get("ok"),
            "old_lurrie_engine_ok": (l.get("engine_verify") or {}).get("ok"),
            "known_zone_gap": "abstract zones do not include extra deck; "
                              "extra-deck returns (e.g. 锻冶师 e3 returning "
                              "Link coffin) are absent from model zones",
            "new_exact_check": "R25.10.2 engine_hand.verify_route compares "
                               "hand/mzone/szone/grave/removed counts exactly",
        },
        "heuristic_audit": {
            "counts": ha.get("counts"),
            "formal_caps": ha.get("formal_caps"),
            "formal_removed": ha.get("formal_removed"),
            "new_r25102_changes": [
                "hand opts disable generic/symbolic slots and external actions",
                "all candidate/cost caps raised to 10**9 unless explicitly set",
                "trigger clause matching restricted to trigger-marker lines",
                "fusion material zones parsed per clause (grave material fix)",
                "state keys keep concrete cid identity and copy counts",
            ],
        },
    }


def run():
    P.utf8_stdio()
    P.ensure()
    f = old_facts()
    ans = build_answers(f)
    meta = P.write_json("p0_audit.json", {"answers": ans,
                                          "sources": sorted(f.keys())})
    md = render_md(ans)
    P.write_text("R25101_CORRECTIONS.md", md)
    return {"ok": True, "json": meta, "keys": sorted(ans.keys())}


def render_md(a):
    lines = ["# R25.10.1 数学结论复核（R25102 P0）", "",
             "旧冻结结果保持不变；以下结论来自旧结果 JSON 与 `scorer/`/experiment 代码复核，"
             "以及 R25.10.2 新求解器的可复现实验。", ""]
    for k in sorted(a.keys()):
        if not k.startswith("Q"):
            continue
        lines.append("## " + k)
        lines.append("```json")
        lines.append(json.dumps(a[k], ensure_ascii=False, indent=1))
        lines.append("```")
        lines.append("")
    ha = a.get("heuristic_audit") or {}
    lines += ["## 审计遗留：人工能力等级、隐式赋分、固定候选优先级、不安全剪枝", "",
              "- 旧启发式审计计数: `%s`" % json.dumps(ha.get("counts"), ensure_ascii=False),
              "- 旧 formal 已移除/绕过项: `%s`" % json.dumps(ha.get("formal_removed"), ensure_ascii=False),
              "- R25.10.2 改动: " + "；".join(ha.get("new_r25102_changes") or []),
              "", "## 新发现的历史 bug（已修复）", "",
              "- `formal_triggers.event_matches` 用整张卡文本判断触发条件，"
              "布幽②被同卡①的「不会被效果破坏」误拦；已限制到含触发标记的句段。",
              "- `semantics_fix._fusion_effect_info` 将「墓地的...作为融合素材」识别为"
              "手卡/场上；已按句子识别，天国之乱①现在能从墓地素材融合，咏圣②仍为手卡/场上。",
              "- `r2510` 候选/费用上限原先固定，已由 opts 注入，默认保持 R25.10.1 行为。",
              ""]
    return "\n".join(lines)


def main(argv=None):
    print(run())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
