# R25.10.1 数学结论复核（R25102 P0）

旧冻结结果保持不变；以下结论来自旧结果 JSON 与 `scorer/`/experiment 代码复核，以及 R25.10.2 新求解器的可复现实验。

## Q10_mixed_realized_and_unrealized
```json
{
 "yes": true,
 "capability_predicates_example": [
  "discarded:97651498",
  "effect:19000848:e2",
  "effect:2463794:e1",
  "effect:28143384:e1",
  "effect:28803166:e1",
  "effect:49867899:e1",
  "effect:60764609:e3",
  "effect:97651498:e1",
  "effect:98567237:e1",
  "extra_req:2463794",
  "extra_req:28143384",
  "extra_req:49867899"
 ],
 "note": "route_model.route_predicates mixes board predicates (field/hand/grave), historical action predicates (effect:*, summoned:*, searched:*, discarded:*) and extra_req into one set; dominates() compares set superset."
}
```

## Q11_same_signature_different_identity
```json
{
 "formal_state_key": "cid -> count per zone; different cid not merged",
 "route_model_predicates": "cid-specific board/action predicates, but multiplicity/copies collapse in a set",
 "merge_risk": "same cid copies collapse; different cid same signature not merged in state_key, but route-level capability sets ignore counts"
}
```

## Q12_interference_probes_resolved
```json
{
 "old_implementation": "interference_tools._replay injects a trap and keeps replaying original steps",
 "re_solves_from_post_state": false,
 "new_r25102": "interrupt.py snapshots real engine state then calls solve_hand(initial_state=...) without refilling"
}
```

## Q13_optimizer_scope
```json
{
 "single_entity_replacement": true,
 "implementation": "dep.replacement_plan -> single {old: cand} mapping; route_match.replay reuses fixed suffix",
 "can_change_surrounding_actions": false
}
```

## Q14_zero_target_experiments
```json
{
 "counts": {
  "A": 0,
  "B": 0,
  "C": 88,
  "D": 88,
  "E": 88,
  "F": 4,
  "G": 2,
  "H": 2,
  "I": 0,
  "J": 0,
  "K": 0
 },
 "reasons": {
  "A": "field:2463794 cannot be produced by single replacement with fixed suffix; original Wei route leaves coffin in grave",
  "B": "summoned:28803166 predicate is never emitted because 红泪 is summoned via summon_deck target, not *_summon op",
  "I": "deck_component_cards lower than original impossible with fixed suffix replacing one searched card",
  "J": "extra_component_distinct lower than original impossible with fixed suffix",
  "K": "requires retaining all original predicates plus new; replacement changes searched/discarded identity predicates"
 }
}
```

## Q15_engine_vs_abstract
```json
{
 "old_wei_engine_ok": true,
 "old_lurrie_engine_ok": true,
 "known_zone_gap": "abstract zones do not include extra deck; extra-deck returns (e.g. 锻冶师 e3 returning Link coffin) are absent from model zones",
 "new_exact_check": "R25.10.2 engine_hand.verify_route compares hand/mzone/szone/grave/removed counts exactly"
}
```

## Q1_same_hand_deck_extra
```json
{
 "wei_opening": [
  {
   "slot": 0,
   "card": 98567237,
   "filter": {},
   "filter_desc": "任意卡",
   "role": "target",
   "reason": "目标卡「刻魔的咏圣」",
   "spent": false
  },
  {
   "slot": 1,
   "card": null,
   "filter": {
    "race_groups": [
     {
      "names": [
       "RACE_FIEND"
      ],
      "bits": 8
     }
    ],
    "attr_groups": [
     {
      "names": [
       "ATTRIBUTE_LIGHT"
      ],
      "bits": 16
     }
    ],
    "not_codes": [
     60764609
    ],
    "abilities": [
     "IsAbleToDeckOrExtraAsCost"
    ]
   },
   "filter_desc": "恶魔族 光属性 非60764609",
   "role": "discard_effect",
   "reason": "刻魔的咏圣 后续丢弃代价（任意卡）",
   "spent": true
  }
 ],
 "lurrie_opening": [
  {
   "slot": 0,
   "card": 98567237,
   "filter": {},
   "filter_desc": "任意卡",
   "role": "target",
   "reason": "目标卡「刻魔的咏圣」",
   "spent": false
  }
 ],
 "wei_deck_req": {
  "96576187": 1,
  "28803166": 1,
  "60764609": 1,
  "19000848": 1,
  "71593652": 1
 },
 "lurrie_deck_req": {
  "97651498": 1,
  "28803166": 1,
  "60764609": 1,
  "19000848": 1,
  "71593652": 1
 },
 "wei_extra_req": {
  "2463794": 1,
  "49867899": 1,
  "28143384": 1
 },
 "lurrie_extra_req": {
  "2463794": 1,
  "49867899": 1,
  "28143384": 1
 },
 "same_hand": false,
 "same_deck_target": true,
 "same_extra_target": true,
 "note": "Wei route requires 2 opening slots (咏圣 + typed Fiend/Light discard/return slot); Lurrie route requires 1 opening slot. Same fixed component requirements otherwise; opening hands are not identical."
}
```

## Q2_deleted_unconsumed_opening
```json
{
 "wei_route_extra_opening_slot_role": "discard_effect/return cost",
 "lurrie_route_extra_opening_slot": null,
 "note": "R25.10.1 route record only stores one route's opening; it did not compare both routes under the same concrete 5-card hand, so unconsumed opening cards were not present in the comparison. R25.10.2 compares same-hand runs."
}
```

## Q3_grave_coffin_destination
```json
{
 "wei_grave_coffin": 1,
 "lurrie_grave_coffin": 0,
 "determined_by": [
  "铸魂棺 Link summon and own e1 release (both routes)",
  "锻冶师 e3 cost target choice in Lurrie route: model chose 2463794 first via _pick_from_zone cid ordering"
 ]
}
```

## Q4_blacksmith_return_choices
```json
{
 "legal_filter": "other Fiend/Light monster in grave",
 "lurrie_grave_at_e3": [
  "97651498 (路里)",
  "2463794 (镇魂棺)"
 ],
 "model_choice": "2463794 (cid ordering)",
 "alternative_exists": true,
 "note": "Returning 路里 keeps 镇魂棺 in grave; real engine replay of this alternative was confirmed in R25.10.1 follow-up."
}
```

## Q5_grand_coffin_fusion_materials
```json
{
 "effect_material_zones": [
  "GRAVE"
 ],
 "target_material_rule": "大气吸收者 requires 2 same-attribute Fiend monsters in grave",
 "note": "Multiple legal pairs exist among grave Fiend/Light monsters; model combo_cap picks first combinations."
}
```

## Q6_change_materials_order
```json
{
 "old_optimizer_can_change_order": false,
 "new_r25102_reaches": true,
 "new_evidence": "r25102 solver searches material/order choices; see ROUTE_COMPARISON.md and TERMINAL_CAPABILITY_REPORT.md"
}
```

## Q7_grave_count_as_benefit
```json
{
 "route_model_HIGHER_AXES": [
  "hand_remaining",
  "field_count",
  "grave_count"
 ],
 "yes": true,
 "note": "route_model.py treats grave_count as a higher-is-better axis without checking whether grave cards have usable effects/materials."
}
```

## Q8_grave_coffin_value
```json
{
 "grave_actions_on_coffin": "no grave activation in V2 actions; e2 can equip itself from grave but model's equip op is unmodeled",
 "model_realized_value": "none in T0 beyond grave presence as Light Fiend material",
 "text_level_value": "e2 can equip from field/grave to non-Link Fiend/Light you control (+600 atk); as a Light Fiend in grave it can be returned by 天国之乱 / 大圣棺 fusion material; next-turn use requires opponent window/legal target"
}
```

## Q9_saved_normal_and_hand
```json
{
 "wei_normal_used": true,
 "lurrie_normal_used": false,
 "same_hand_result": "see ROUTE_COMPARISON.md P3 same-hand runs"
}
```

## 审计遗留：人工能力等级、隐式赋分、固定候选优先级、不安全剪枝

- 旧启发式审计计数: `{"2_rule_value": 6, "1_human_card_value": 38, "4_search_budget": 15, "5_order_only": 4}`
- 旧 formal 已移除/绕过项: `{"useful_score": "formal_patch sets to 0 and bypasses candidate_targets", "candidate_signature_dedup": "bypassed: enumerate_targets keeps all", "target_search_dump_summon_caps": "set to 10**9 in formal_opts", "fusion_combo_extra_link_caps": "set to 10**9 in formal_opts", "apply_moves_16_caps": "formal_apply.apply_moves_full has no cap", "pick_from_zone_gy_pref": "formal_patch installs cid-order picker", "state_score_beam_order": "formal_search uses fair round-robin and resource-lexicographic ordering only"}`
- R25.10.2 改动: hand opts disable generic/symbolic slots and external actions；all candidate/cost caps raised to 10**9 unless explicitly set；trigger clause matching restricted to trigger-marker lines；fusion material zones parsed per clause (grave material fix)；state keys keep concrete cid identity and copy counts

## 新发现的历史 bug（已修复）

- `formal_triggers.event_matches` 用整张卡文本判断触发条件，布幽②被同卡①的「不会被效果破坏」误拦；已限制到含触发标记的句段。
- `semantics_fix._fusion_effect_info` 将「墓地的...作为融合素材」识别为手卡/场上；已按句子识别，天国之乱①现在能从墓地素材融合，咏圣②仍为手卡/场上。
- `r2510` 候选/费用上限原先固定，已由 opts 注入，默认保持 R25.10.1 行为。
