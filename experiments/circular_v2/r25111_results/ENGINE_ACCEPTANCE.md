# 引擎验收（R25.11.1）

- 基线（修复前）: 103/114 引擎复验成功，90.57s；11 条失败。
- 修复后（sp_once + option_intent + extra-return + equip/detach）:
  - 样本: 8 个代表向量 × 20 自然起手，共 160 jobs，114 条进入引擎复验。
  - 成功: 114/114；用时 36.08s；失败 0。
- 失败根因: 46640168 e1 的 revive/to_hand 分支与 SetSPSummonOnce；修复后复验通过；详细见 TERMINAL_ENGINE_PROBES.md / R2511_CORRECTIONS.md。
- 逐牌组结果（after）:
  - low_slot_high_expand vec=[0, 2, 3, 3, 3, 3, 0] expand_freq=0.95 model_U=0.9 engine=19/19
  - high_coverage vec=[2, 3, 3, 2, 3, 3, 3] expand_freq=0.95 model_U=0.9354 engine=19/19
  - high_terminal_L vec=[2, 1, 0, 1, 2, 1, 1] expand_freq=0.8 model_U=0.6393 engine=16/16
  - normal_preserve vec=[0, 0, 0, 0, 2, 3, 0] expand_freq=0.5 model_U=0.5066 engine=10/10
  - anti_grave_bounce vec=[3, 3, 3, 3, 3, 0, 0] expand_freq=0.9 model_U=0.9193 engine=18/18
  - negative_control_zero vec=[0, 0, 0, 0, 0, 0, 0] expand_freq=0.0 model_U=0 engine=0/0
  - random_a vec=[1, 3, 2, 2, 1, 0, 1] expand_freq=1.0 model_U=0.7418 engine=20/20
  - random_b vec=[1, 2, 2, 1, 2, 0, 0] expand_freq=0.6 model_U=0.694 engine=12/12

- 限制: 这是自然手牌抽样路线复验，不是 300 手/卡组验收；否定对照仅做零文化检查；未测 H8 全扰动矩阵。

