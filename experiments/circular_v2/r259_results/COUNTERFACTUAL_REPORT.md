# COUNTERFACTUAL_REPORT — R25.9

## 判据（P3/P9）

- 联合收益：存在同一手牌 H 使 F(AB,H) 出现 A/B 单独均无的 payoff 原子。
- 假协同排除：强组件并集只算 `independent_strong`，不算协同。
- 删组件/删依赖/禁跨主题/保身份去效果/删连接怪兽/改张数重解/多轴对比单轴/共享资源允许与否，均为同一种子、同一引擎、自然手牌采样（每卡组 200 手）。
- 未知样本保留；预算耗尽不称为无解。

## d1_witch_strike

- baseline: {"p_combo": 0.0039, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0309, "p_utility": 0.0, "p_dup_hopt": 0.1429, "n_active_tactics": 1}
- CF delete component: [["d1_witch_route", null]]
- CF disable dependency: []
- CF no cross-theme: {"p_combo": 0.0039, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.013, "p_dup_hopt": 0.1429}
- CF vanilla identity: {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.1227, "p_utility": 0.0, "p_dup_hopt": 0.0, "n_active_tactics": 1}
- CF no link extra: {"p_combo": 0.0039, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0309, "p_utility": 0.0, "p_dup_hopt": 0.1429, "n_active_tactics": 1}
- CF copies sweep: [[0, {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0066, "p_dup_hopt": 0.0724}], [1, {"p_combo": 0.0014, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0066, "p_dup_hopt": 0.1079}], [2, {"p_combo": 0.0027, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0094, "p_dup_hopt": 0.1202}], [3, {"p_combo": 0.0039, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.013, "p_dup_hopt": 0.1429}]]
- CF multi vs single: {"d1_witch_route": {"p_combo": 0.0039, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.013, "p_dup_hopt": 0.1429}}
- CF shared resources: {}
- natural 200: null

## d2_zhanji_maru

- baseline: {"p_combo": 0.5123, "p_one_card": 0.4271, "p_multi_line": 0.0973, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.8758, "n_active_tactics": 5}
- CF delete component: [["t259-ad5d1a36569f", {"p_combo": 0.4637, "p_one_card": 0.125, "p_multi_line": 0.0586, "p_brick": 0.0, "p_dup_hopt": 0.9041}], ["t259-b7893b63de31", {"p_combo": 0.5825, "p_one_card": 0.5771, "p_multi_line": 0.1174, "p_brick": 0.0002, "p_dup_hopt": 0.1429}], ["t259-b33d43fa8685", {"p_combo": 0.4338, "p_one_card": 0.3376, "p_multi_line": 0.0549, "p_brick": 0.0, "p_dup_hopt": 0.9492}], ["t259-512f7c0229dc", {"p_combo": 0.6292, "p_one_card": 0.4271, "p_multi_line": 0.1554, "p_brick": 0.0, "p_dup_hopt": 0.889}], ["t259-7bdcaa7ff2c2", {"p_combo": 0.6292, "p_one_card": 0.4271, "p_multi_line": 0.1554, "p_brick": 0.0, "p_dup_hopt": 0.889}]]
- CF disable dependency: [[["t259-ad5d1a36569f", "t259-512f7c0229dc"], {"p_combo": 0.4969, "p_one_card": 0.4271, "p_multi_line": 0.083, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.8598, "n_active_tactics": 5}, null], [["t259-ad5d1a36569f", "t259-7bdcaa7ff2c2"], {"p_combo": 0.4969, "p_one_card": 0.4271, "p_multi_line": 0.083, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.8598, "n_active_tactics": 5}, null], [["t259-b7893b63de31", "t259-512f7c0229dc"], {"p_combo": 0.4969, "p_one_card": 0.4271, "p_multi_line": 0.083, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.8598, "n_active_tactics": 5}, null]]
- CF no cross-theme: {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}
- CF vanilla identity: {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.7859, "n_active_tactics": 5}
- CF no link extra: {"p_combo": 0.5123, "p_one_card": 0.4271, "p_multi_line": 0.0973, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.8758, "n_active_tactics": 5}
- CF copies sweep: [[0, {"p_combo": 0.4969, "p_one_card": 0.4271, "p_multi_line": 0.083, "p_brick": 0.0, "p_dup_hopt": 0.922}], [1, {"p_combo": 0.5026, "p_one_card": 0.4271, "p_multi_line": 0.0881, "p_brick": 0.0, "p_dup_hopt": 0.8995}], [2, {"p_combo": 0.5077, "p_one_card": 0.4271, "p_multi_line": 0.0929, "p_brick": 0.0, "p_dup_hopt": 0.8791}], [3, {"p_combo": 0.5123, "p_one_card": 0.4271, "p_multi_line": 0.0973, "p_brick": 0.0, "p_dup_hopt": 0.8758}]]
- CF multi vs single: {"t259-ad5d1a36569f": {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}, "t259-b7893b63de31": {"p_combo": 0.3347, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 1.0}, "t259-b33d43fa8685": {"p_combo": 0.3376, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}, "t259-512f7c0229dc": {"p_combo": 0.0898, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0724}}
- CF shared resources: {"['t259-ad5d1a36569f', 't259-b7893b63de31']": {"allowed_same_hand": {"p_combo": 0.3936, "p_multi_line": 0.0325}, "engine_joint_ok": false}, "['t259-ad5d1a36569f', 't259-512f7c0229dc']": {"allowed_same_hand": {"p_combo": 0.3274, "p_multi_line": 0.0072}, "engine_joint_ok": true}, "['t259-ad5d1a36569f', 't259-7bdcaa7ff2c2']": {"allowed_same_hand": {"p_combo": 0.3274, "p_multi_line": 0.0072}, "engine_joint_ok": true}, "['t259-b7893b63de31', 't259-512f7c0229dc']": {"allowed_same_hand": {"p_combo": 0.1539, "p_multi_line": 0.0027}, "engine_joint_ok": true}}
- natural 200: null

## d2_zhanji_maru_alt

- baseline: {"p_combo": 0.5239, "p_one_card": 0.3376, "p_multi_line": 0.0829, "p_brick": 0.0, "p_utility": 0.0, "p_dup_hopt": 0.9443, "n_active_tactics": 3}
- CF delete component: [["t259-ed52ddb34026", {"p_combo": 0.3085, "p_one_card": 0.0, "p_multi_line": 0.0013, "p_brick": 0.0, "p_dup_hopt": 0.9572}], ["t259-b378ada4c920", {"p_combo": 0.3201, "p_one_card": 0.3376, "p_multi_line": 0.0037, "p_brick": 0.0, "p_dup_hopt": 0.1429}], ["t259-4665dc3e24f5", {"p_combo": 0.5496, "p_one_card": 0.3376, "p_multi_line": 0.0898, "p_brick": 0.0, "p_dup_hopt": 0.9824}]]
- CF disable dependency: [[["t259-ed52ddb34026", "t259-b378ada4c920"], {"p_combo": 0.3043, "p_one_card": 0.3376, "p_multi_line": 0.0004, "p_brick": 0.0, "p_utility": 0.0, "p_dup_hopt": 0.9329, "n_active_tactics": 3}, null], [["t259-b378ada4c920", "t259-4665dc3e24f5"], {"p_combo": 0.522, "p_one_card": 0.3376, "p_multi_line": 0.0821, "p_brick": 0.0, "p_utility": 0.0, "p_dup_hopt": 0.9329, "n_active_tactics": 3}, null], [["t259-ed52ddb34026", "t259-4665dc3e24f5"], {"p_combo": 0.522, "p_one_card": 0.3376, "p_multi_line": 0.0821, "p_brick": 0.0, "p_utility": 0.0, "p_dup_hopt": 0.9329, "n_active_tactics": 3}, null]]
- CF no cross-theme: {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}
- CF vanilla identity: {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_utility": 0.0, "p_dup_hopt": 0.8589, "n_active_tactics": 3}
- CF no link extra: {"p_combo": 0.5239, "p_one_card": 0.3376, "p_multi_line": 0.0829, "p_brick": 0.0, "p_utility": 0.0, "p_dup_hopt": 0.9443, "n_active_tactics": 3}
- CF copies sweep: [[0, {"p_combo": 0.522, "p_one_card": 0.3376, "p_multi_line": 0.0821, "p_brick": 0.0, "p_dup_hopt": 0.9689}], [1, {"p_combo": 0.5227, "p_one_card": 0.3376, "p_multi_line": 0.0824, "p_brick": 0.0, "p_dup_hopt": 0.9594}], [2, {"p_combo": 0.5233, "p_one_card": 0.3376, "p_multi_line": 0.0827, "p_brick": 0.0, "p_dup_hopt": 0.9538}], [3, {"p_combo": 0.5239, "p_one_card": 0.3376, "p_multi_line": 0.0829, "p_brick": 0.0, "p_dup_hopt": 0.9443}]]
- CF multi vs single: {"t259-ed52ddb34026": {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}, "t259-b378ada4c920": {"p_combo": 0.3021, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 1.0}, "t259-4665dc3e24f5": {"p_combo": 0.0217, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.1079}}
- CF shared resources: {"['t259-ed52ddb34026', 't259-b378ada4c920']": {"allowed_same_hand": {"p_combo": 0.522, "p_multi_line": 0.0821}, "engine_joint_ok": true}, "['t259-b378ada4c920', 't259-4665dc3e24f5']": {"allowed_same_hand": {"p_combo": 0.3043, "p_multi_line": 0.0004}, "engine_joint_ok": true}, "['t259-ed52ddb34026', 't259-4665dc3e24f5']": {"allowed_same_hand": {"p_combo": 0.3043, "p_multi_line": 0.0004}, "engine_joint_ok": true}}
- natural 200: null

## d3_icebarrier_kagami

- baseline: {"p_combo": 0.4875, "p_one_card": 0.4271, "p_multi_line": 0.0772, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.1429, "n_active_tactics": 6}
- CF delete component: [["t259-ad5d1a36569f", {"p_combo": 0.2584, "p_one_card": 0.125, "p_multi_line": 0.0273, "p_brick": 0.0046, "p_dup_hopt": 0.1429}], ["t259-ffac34ef7e66", {"p_combo": 0.4151, "p_one_card": 0.3376, "p_multi_line": 0.0397, "p_brick": 0.0, "p_dup_hopt": 0.1429}], ["t259-ad4cdec727f8", {"p_combo": 0.4821, "p_one_card": 0.4271, "p_multi_line": 0.0718, "p_brick": 0.0002, "p_dup_hopt": 0.1429}], ["t259-8457040a5068", {"p_combo": 0.5058, "p_one_card": 0.4271, "p_multi_line": 0.1087, "p_brick": 0.0007, "p_dup_hopt": 0.1429}], ["t259-c9d01002d812", {"p_combo": 0.4821, "p_one_card": 0.4271, "p_multi_line": 0.0718, "p_brick": 0.0, "p_dup_hopt": 0.1429}], ["t259-c6ef7b4b167e", {"p_combo": 0.4821, "p_one_card": 0.4271, "p_multi_line": 0.0718, "p_brick": 0.0, "p_dup_hopt": 0.1429}]]
- CF disable dependency: [[["t259-ad5d1a36569f", "t259-ad4cdec727f8"], {"p_combo": 0.4821, "p_one_card": 0.4271, "p_multi_line": 0.0718, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.1429, "n_active_tactics": 6}, null], [["t259-ad5d1a36569f", "t259-c6ef7b4b167e"], {"p_combo": 0.4696, "p_one_card": 0.4271, "p_multi_line": 0.0644, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.1079, "n_active_tactics": 6}, null], [["t259-ad5d1a36569f", "t259-c9d01002d812"], {"p_combo": 0.4821, "p_one_card": 0.4271, "p_multi_line": 0.0718, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.1429, "n_active_tactics": 6}, null]]
- CF no cross-theme: {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}
- CF vanilla identity: {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.013, "p_utility": 0.2372, "p_dup_hopt": 0.0, "n_active_tactics": 6}
- CF no link extra: {"p_combo": 0.4875, "p_one_card": 0.4271, "p_multi_line": 0.0772, "p_brick": 0.0, "p_utility": 0.2372, "p_dup_hopt": 0.1429, "n_active_tactics": 6}
- CF copies sweep: [[0, {"p_combo": 0.4194, "p_one_card": 0.4271, "p_multi_line": 0.0488, "p_brick": 0.0004, "p_dup_hopt": 0.1079}], [1, {"p_combo": 0.4443, "p_one_card": 0.4271, "p_multi_line": 0.0589, "p_brick": 0.0002, "p_dup_hopt": 0.1079}], [2, {"p_combo": 0.467, "p_one_card": 0.4271, "p_multi_line": 0.0683, "p_brick": 0.0001, "p_dup_hopt": 0.1202}], [3, {"p_combo": 0.4875, "p_one_card": 0.4271, "p_multi_line": 0.0772, "p_brick": 0.0, "p_dup_hopt": 0.1429}]]
- CF multi vs single: {"t259-ad5d1a36569f": {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}, "t259-ffac34ef7e66": {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}, "t259-ad4cdec727f8": {"p_combo": 0.0898, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0724}, "t259-8457040a5068": {"p_combo": 0.098, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0724}}
- CF shared resources: {"['t259-ad5d1a36569f', 't259-ad4cdec727f8']": {"allowed_same_hand": {"p_combo": 0.3113, "p_multi_line": 0.0026}, "engine_joint_ok": true}, "['t259-ad5d1a36569f', 't259-c6ef7b4b167e']": {"allowed_same_hand": {"p_combo": 0.3274, "p_multi_line": 0.0072}, "engine_joint_ok": true}, "['t259-ad5d1a36569f', 't259-c9d01002d812']": {"allowed_same_hand": {"p_combo": 0.3113, "p_multi_line": 0.0026}, "engine_joint_ok": true}, "['t259-ad5d1a36569f', 't259-8457040a5068']": {"allowed_same_hand": {"p_combo": 0.3783, "p_multi_line": 0.0217}, "engine_joint_ok": false}}
- natural 200: null

## d4_mixed200_free

- baseline: {"p_combo": 0.098, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0007, "p_utility": 0.0, "p_dup_hopt": 0.0364, "n_active_tactics": 1}
- CF delete component: [["t259-72a12dcd2129", null]]
- CF disable dependency: []
- CF no cross-theme: {"p_combo": 0.098, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0007, "p_dup_hopt": 0.0364}
- CF vanilla identity: {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.003, "p_utility": 0.0, "p_dup_hopt": 0.0, "n_active_tactics": 1}
- CF no link extra: {"p_combo": 0.098, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0007, "p_utility": 0.0, "p_dup_hopt": 0.0364, "n_active_tactics": 1}
- CF copies sweep: [[0, {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0001, "p_dup_hopt": 0.0}], [1, {"p_combo": 0.0355, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0002, "p_dup_hopt": 0.0364}], [2, {"p_combo": 0.0681, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0004, "p_dup_hopt": 0.0364}], [3, {"p_combo": 0.098, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0007, "p_dup_hopt": 0.0364}]]
- CF multi vs single: {"t259-72a12dcd2129": {"p_combo": 0.098, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0007, "p_dup_hopt": 0.0364}}
- CF shared resources: {}
- natural 200: null

## d5_cross_theme

- baseline: {"p_combo": 0.3526, "p_one_card": 0.3376, "p_multi_line": 0.0038, "p_brick": 0.0019, "p_utility": 0.0, "p_dup_hopt": 0.1429, "n_active_tactics": 2}
- CF delete component: [["t259-7663470f2a31", {"p_combo": 0.0217, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.1079}], ["t259-4665dc3e24f5", {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}]]
- CF disable dependency: [[["t259-7663470f2a31", "t259-4665dc3e24f5"], {"p_combo": 0.3347, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.002, "p_utility": 0.0, "p_dup_hopt": 0.1079, "n_active_tactics": 2}, null]]
- CF no cross-theme: {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}
- CF vanilla identity: {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0177, "p_utility": 0.0, "p_dup_hopt": 0.0, "n_active_tactics": 2}
- CF no link extra: {"p_combo": 0.3526, "p_one_card": 0.3376, "p_multi_line": 0.0038, "p_brick": 0.0019, "p_utility": 0.0, "p_dup_hopt": 0.1429, "n_active_tactics": 2}
- CF copies sweep: [[0, {"p_combo": 0.3347, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0004, "p_dup_hopt": 0.0364}], [1, {"p_combo": 0.341, "p_one_card": 0.3376, "p_multi_line": 0.0013, "p_brick": 0.0007, "p_dup_hopt": 0.1079}], [2, {"p_combo": 0.347, "p_one_card": 0.3376, "p_multi_line": 0.0026, "p_brick": 0.0012, "p_dup_hopt": 0.1202}], [3, {"p_combo": 0.3526, "p_one_card": 0.3376, "p_multi_line": 0.0038, "p_brick": 0.0019, "p_dup_hopt": 0.1429}]]
- CF multi vs single: {"t259-7663470f2a31": {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}, "t259-4665dc3e24f5": {"p_combo": 0.0217, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.1079}}
- CF shared resources: {"['t259-7663470f2a31', 't259-4665dc3e24f5']": {"allowed_same_hand": {"p_combo": 0.3526, "p_multi_line": 0.0038}, "engine_joint_ok": true}}
- natural 200: null

## d6_singleton

- baseline: {"p_combo": 0.0128, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0002, "p_utility": 0.2372, "p_dup_hopt": 0.0, "n_active_tactics": 1}
- CF delete component: [["t259-72a12dcd2129", null]]
- CF disable dependency: []
- CF no cross-theme: {"p_combo": 0.0128, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0002, "p_dup_hopt": 0.0}
- CF vanilla identity: {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0004, "p_utility": 0.2372, "p_dup_hopt": 0.0, "n_active_tactics": 1}
- CF no link extra: {"p_combo": 0.0128, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0002, "p_utility": 0.2372, "p_dup_hopt": 0.0, "n_active_tactics": 1}
- CF copies sweep: [[0, {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0001, "p_dup_hopt": 0.0}], [1, {"p_combo": 0.0128, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0002, "p_dup_hopt": 0.0}], [2, null], [3, null]]
- CF multi vs single: {"t259-72a12dcd2129": {"p_combo": 0.0128, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0002, "p_dup_hopt": 0.0}}
- CF shared resources: {}
- natural 200: null

## d7_utility

- baseline: {"p_combo": 0.5873, "p_one_card": 0.5771, "p_multi_line": 0.1149, "p_brick": 0.0066, "p_utility": 0.2372, "p_dup_hopt": 0.1429, "n_active_tactics": 4}
- CF delete component: [["t259-da6975ad5c03", {"p_combo": 0.4302, "p_one_card": 0.3376, "p_multi_line": 0.0298, "p_brick": 0.002, "p_dup_hopt": 0.1429}], ["t259-7663470f2a31", {"p_combo": 0.3993, "p_one_card": 0.3376, "p_multi_line": 0.0281, "p_brick": 0.0012, "p_dup_hopt": 0.1429}], ["t259-8be3b7dd19fc", {"p_combo": 0.5988, "p_one_card": 0.5771, "p_multi_line": 0.1241, "p_brick": 0.0094, "p_dup_hopt": 0.1429}], ["t259-7bdcaa7ff2c2", {"p_combo": 0.6044, "p_one_card": 0.5771, "p_multi_line": 0.1265, "p_brick": 0.013, "p_dup_hopt": 0.1429}]]
- CF disable dependency: [[["t259-7663470f2a31", "t259-7bdcaa7ff2c2"], {"p_combo": 0.5683, "p_one_card": 0.5771, "p_multi_line": 0.1026, "p_brick": 0.0066, "p_utility": 0.2372, "p_dup_hopt": 0.1079, "n_active_tactics": 4}, null], [["t259-da6975ad5c03", "t259-7bdcaa7ff2c2"], {"p_combo": 0.5683, "p_one_card": 0.5771, "p_multi_line": 0.1026, "p_brick": 0.0066, "p_utility": 0.2372, "p_dup_hopt": 0.1079, "n_active_tactics": 4}, null]]
- CF no cross-theme: {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}
- CF vanilla identity: {"p_combo": 0.0, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.04, "p_utility": 0.2372, "p_dup_hopt": 0.0, "n_active_tactics": 4}
- CF no link extra: {"p_combo": 0.5873, "p_one_card": 0.5771, "p_multi_line": 0.1149, "p_brick": 0.0066, "p_utility": 0.2372, "p_dup_hopt": 0.1429, "n_active_tactics": 4}
- CF copies sweep: [[0, {"p_combo": 0.5683, "p_one_card": 0.5771, "p_multi_line": 0.1026, "p_brick": 0.0066, "p_dup_hopt": 0.1079}], [1, {"p_combo": 0.5753, "p_one_card": 0.5771, "p_multi_line": 0.107, "p_brick": 0.0066, "p_dup_hopt": 0.1079}], [2, {"p_combo": 0.5816, "p_one_card": 0.5771, "p_multi_line": 0.1111, "p_brick": 0.0066, "p_dup_hopt": 0.1202}], [3, {"p_combo": 0.5873, "p_one_card": 0.5771, "p_multi_line": 0.1149, "p_brick": 0.0066, "p_dup_hopt": 0.1429}]]
- CF multi vs single: {"t259-da6975ad5c03": {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}, "t259-7663470f2a31": {"p_combo": 0.3374, "p_one_card": 0.3376, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0364}, "t259-8be3b7dd19fc": {"p_combo": 0.098, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0724}, "t259-7bdcaa7ff2c2": {"p_combo": 0.0898, "p_one_card": 0.0, "p_multi_line": 0.0, "p_brick": 0.0, "p_dup_hopt": 0.0724}}
- CF shared resources: {"['t259-8be3b7dd19fc', 't259-7bdcaa7ff2c2']": {"allowed_same_hand": {"p_combo": 0.0681, "p_multi_line": 0.0}, "engine_joint_ok": false}, "['t259-7663470f2a31', 't259-7bdcaa7ff2c2']": {"allowed_same_hand": {"p_combo": 0.3596, "p_multi_line": 0.0077}, "engine_joint_ok": true}, "['t259-da6975ad5c03', 't259-7bdcaa7ff2c2']": {"allowed_same_hand": {"p_combo": 0.3274, "p_multi_line": 0.0072}, "engine_joint_ok": true}, "['t259-7663470f2a31', 't259-8be3b7dd19fc']": {"allowed_same_hand": {"p_combo": 0.362, "p_multi_line": 0.0081}, "engine_joint_ok": false}}
- natural 200: null

## 结果分类

- 有效路线 / 目标战术 / 跨主题联合 / 具体终端 / 无启动但组合可跑 / 有启动但资源冲突 / 被断后存活 / 可用手坑 / 预算耗尽 / 语义不支持 / 引擎失败 / 可证明无解。
- 本轮自然手牌 200 样本用静态可启动性分类，并标注已验证/未验证/资源冲突类；真实引擎只重放代表性路线（key routes），不是 200 手全重放。
- 语义不支持（如 VS 属性宣言 select_matching 未建模、魔女需要对手无效）与引擎失败（如 trigger 未被提供）均保留在 failed 列表，不排除卡牌。
