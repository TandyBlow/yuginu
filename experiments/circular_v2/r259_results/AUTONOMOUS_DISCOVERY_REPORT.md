# AUTONOMOUS_DISCOVERY_REPORT — R25.9

## A. 已知连携冷启动重新发现（仅给池与目标牌，不读历史答案）

| case | target | verified | expected matches | rediscovered | s |
|---|---|---|---|---|---|
| foolish_gy | 81439173 (愚蠢的埋葬) | 4 | 4 | True | 2.4 |
| rescue_ace | 37617348 (救援ACE队 消防栓) | 7 | 7 | True | 2.3 |
| icebarrier | 70703416 (冰结界的霜精) | 7 | 4 | True | 7.6 |
| zhanji | 36521307 (斩机 圆武) | 5 | 5 | True | 8.6 |
| yaosheng_jushen | 12375297 (耀圣诗之狱神精) | 3 | 1 | True | 7.5 |
| vs_attribute | 14558127 (灰流丽) | 6 | 0 | False | 7.8 |
| witch_strike | 36458063 (魔女的一击) | 0 | 0 | False | 2.9 |

命中示例：
- foolish_gy: t259-720fef259535 steps=[['activate', 81439173, 'e1'], ['trigger', 30328508, 'e2'], ['trigger', 4939890, 'e2']] hand=[81439173]
- foolish_gy: t259-844887b94d31 steps=[['activate', 81439173, 'e1'], ['trigger', 4939890, 'e2']] hand=[81439173]
- rescue_ace: t259-0410f14c5eff steps=[['trigger', 38339996, 'e2']] hand=[38339996]
- rescue_ace: t259-e4db5b7099b2 steps=[['trigger', 38339996, 'e2'], ['trigger', 64612053, 'e1'], ['trigger', 64612053, 'e3']] hand=[38339996, 64612053]
- icebarrier: t259-0e48e918078c steps=[['normal_summon', 70703416, None], ['activate', 70703416, 'e3'], ['trigger', 9396662, 'e2'], ['activate', 44308317, 'e2']] hand=[70703416]
- icebarrier: t259-45831f82113d steps=[['normal_summon', 70703416, None], ['activate', 70703416, 'e3'], ['trigger', 9396662, 'e2'], ['activate', 32991027, 'e1']] hand=[70703416]
- zhanji: t259-6ebd9ab00a40 steps=[['activate', 36521307, 'e1']] hand=[36521307]
- zhanji: t259-4e3cf177d65c steps=[['activate', 57160136, 'e1'], ['activate', 36521307, 'e1'], ['activate', 27182739, 'e1'], ['trigger', 36521307, 'e2']] hand=[57160136, 16360142]
- yaosheng_jushen: t259-1fd80ce5ae48 steps=[['activate', 81439173, 'e1'], ['activate', 9742784, 'e2']] hand=[81439173, 59581480]

魔女的一击（预载初态探针，单独报告）：
- activation_negated: engine=True checks={'chain_negated_event': True, 'witch_offered': True, 'witch_activated': True, 'opp_hand_destroyed': True, 'no_opp_hand_before': True}
- doomcaliber_gift: engine=True checks={'chain_negated_event': True, 'witch_offered': True, 'witch_activated': True, 'opp_hand_destroyed': True, 'no_opp_hand_before': True}

## B. 混合卡池 50/100/200/500/1000（无目标发现）

| pool | size | tactics | failed | pass_rate | starters | extra | opp | pairs | s |
|---|---|---|---|---|---|---|---|---|---|
| mixed_50 | 50 | 0 | 3 | 0.00 | 0 | 0 | 0 | 0 | 13.3 |
| mixed_100 | 100 | 8 | 4 | 0.67 | 3 | 0 | 0 | 28 | 17.7 |
| mixed_200 | 200 | 1 | 27 | 0.04 | 1 | 0 | 0 | 0 | 35.2 |
| mixed_500 | 500 | 9 | 23 | 0.28 | 4 | 0 | 0 | 36 | 57.7 |
| mixed_1000 | 1000 | 2 | 30 | 0.06 | 2 | 0 | 0 | 1 | 34.5 |

## C. 固定目标发现

| target | pool | verified | partners | s |
|---|---|---|---|---|
| 36458063 (魔女的一击) | all | 0 | [] | 68.2 |
| 36521307 (斩机 圆武) | all | 2 | [42429678, 66102515] | 28.8 |
| 9396662 (冰结界的镜魔师) | all | 0 | [] | 9.0 |
| 38339996 (救援ACE队 脉冲灭火员) | all | 3 | [37617348] | 8.6 |
| 14531242 (红色独眼巨人) | heldout | 0 | [] | 23.9 |
- witch_strike 预载探针: {"activation_negated": {"engine_verification": true, "checks": {"chain_negated_event": true, "witch_offered": true, "witch_activated": true, "opp_hand_destroyed": true, "no_opp_hand_before": true}}, "doomcaliber_gift": {"engine_verification": true, "checks": {"chain_negated_event": true, "witch_offered": true, "witch_activated": true, "opp_hand_destroyed": true, "no_opp_hand_before": true}}}

## D. 多轴联合真实引擎验证

- verified composed pairs: [{"a": "t259-196558706a43", "b": "t259-7663470f2a31", "kind": "same_hand", "order": [0, 1], "hand": [27780618, 98567237], "kinds": ["B_cost_use", "C_event", "G_lock_ok"], "evidence": "S5", "counterfactual": {"confirmed": true, "twin": 549481, "replaced": 98567237, "cf_ok": false, "cf_mismatch": "plan_step_not_offered", "cf_checks": {"c1": true, "c2": true, "c3": false, "c4": true, "c5": true, "c6": true, "c7": true, "c8": false, "c9": true}}, "checks_all_true": true, "checks_n": 9}, {"a": "t259-5e66958731f3", "b": "t259-7663470f2a31", "kind": "same_hand", "order": [0, 1], "hand": [27780618, 98567237], "kinds": ["B_cost_use", "C_event", "G_lock_ok"], "evidence": "S5", "counterfactual": {"confirmed": true, "twin": 549481, "replaced": 98567237, "cf_ok": false, "cf_mismatch": "plan_step_not_offered", "cf_checks": {"c1": true, "c2": true, "c3": true, "c4": false, "c5": true, "c6": true, "c7": true, "c8": true, "c9": true, "c10": false, "c11": true}}, "checks_all_true": true, "checks_n": 11}, {"a": "t259-7663470f2a31", "b": "t259-dd3e8285119a", "kind": "same_hand", "order": [0, 1], "hand": [27780618, 98567237], "kinds": ["B_cost_use", "C_event", "G_lock_ok"], "evidence": "S5", "counterfa
- triples found: []
- foolish A→B→A loop: {"n_verified": 4, "loops": [{"id": "t259-720fef259535", "evidence": "S4", "steps": [["activate", 81439173, "e1"], ["trigger", 30328508, "e2"], ["trigger", 4939890, "e2"]], "outcomes": [["send_to_grave", 30328508], ["send_to_grave", 4939890], ["search", 30328508]], "engine_ok": true, "pattern": "A(81439173)->B(30328508)->A(searches 30328508 back)"}, {"id": "t259-b34be22c9e01", "evidence": "S4", "steps": [["activate", 81439173, "e1"], ["trigger", 4939890, "e2"], ["normal_summon", 30328508, null]], "outcomes": [["send_to_grave", 4939890], ["search", 30328508], ["normal_summon", 30328508]], "engin
- shared material extra: {"ok": true, "targets": [{"target": 85692042, "kind": "xyz", "material_sets": 45, "attempts": 5, "ok": 5, "fail": 0}], "n_attempts": 5, "verified": [{"target": 85692042, "target_name": "块斩机 算子达朗贝尔", "materials": [17946349, 27182739], "hand": [17946349, 27182739], "steps": [["normal_summon", null, null], ["activate", null, null], ["xyz_summon", 85692042, [17946349, 27182739]]], "engine_ok": true, "checks": {"target_field": true}}, {"target": 85692042, "target_name": "块斩机 算子达朗贝尔", "materials": [16360142, 3723262], "hand": [3723262, 16360142], "steps": [["normal_summon", null, null], ["activate", null, null], ["xyz_summon", 85692042, [16360142, 3723262]]], "engine_ok": true, "checks": {"target_field": true}}, {"target": 85692042, "target_name": "块斩机 算子达朗贝尔", "materials": [16360142, 27182739], "hand": [16360142, 27182739], "steps": [["normal_summon", null, null], ["activate", null, null], ["xyz_summon", 85692042, [16360142, 27182739]]], "engine_ok": true, "checks": {"target_field": true}},
- relay probe: {"engine_verification": true, "checks": {"a_negated": true, "a_card_sent_to_grave": true, "b_activated": true, "b_summoned": true, "b_sent_cost": true}, "trace_n": 24, "events_brief": [{"kind": "move", "code": 32807846, "from": {"player": 0, "location": 2, "sequence": 0, "position": 10}, "to": {"player": 0, "location": 8, "sequence": 0, "position": 5}, "reason": 0}, {"kind": "chain_activate", "code": 32807846, "controller": 0, "desc_code": 0}, {"kind": "pos_change", "code": 41420027}, {"kind": "chain_activate", "code": 41420027, "controller": 1, "desc_code": 0}, {"kind": "pay_lp", "player": 1,

## E. 冻结留出池未知组合

- n_verified=6 novelty={"unclassified_unknown": 6}
- 冻结信息: {"pool": "heldout", "pool_file_sha256": "2e610eec232ead3539a4484bdad9e6ebbb178f02123838cbbc1098628e50ab7f", "pool_sha256_field": "5d06233aa2f45da8407519e7c7b74bfd807b263bee7c4c120b10a36d5cda7c49", "seed": 259, "budget": {"max_starts": 16, "max_plans": 6, "max_verify": 12, "time_limit": 60.0, "extra_max_verify": 4}, "frozen_before_discovery": true}
- 说明: 新颖性只按项目内历史清单分类；不声称社区首创。
- t259-95a20996c70e 幻影英雄 仿生人 [['normal_summon', 27780618, None], ['trigger', 27780618, 'e1'], ['trigger', 50720316, 'e2']] novelty=unclassified_unknown
- t259-5e66958731f3 幻影英雄 仿生人 [['normal_summon', 27780618, None], ['trigger', 27780618, 'e1'], ['trigger', 50720316, 'e2'], ['activate', 14124483, 'e1']] novelty=unclassified_unknown
- t259-60ba72aa53e5 幻影英雄 仿生人 [['normal_summon', 27780618, None], ['trigger', 27780618, 'e1']] novelty=unclassified_unknown
- t259-7d2f8ae608e1 幻影英雄 仿生人 [['normal_summon', 27780618, None], ['trigger', 27780618, 'e2']] novelty=unclassified_unknown
- t259-e538af7efd7e 幻影英雄 仿生人 [['normal_summon', 27780618, None], ['trigger', 27780618, 'e1'], ['trigger', 50720316, 'e2'], ['activate', 18094166, 'e1']] novelty=unclassified_unknown
- t259-99f21c20d70f 幻影英雄 独善人 [['activate', 18094166, 'e1'], ['trigger', 50720316, 'e2']] novelty=unclassified_unknown
