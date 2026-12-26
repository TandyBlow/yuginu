# 事件与触发模型（P4）

- 统一字段：`event_type, affected_entities, previous_locations, current_locations, reason, reason_effect, reason_player, controller, owner, source_entity, turn, phase, chain_id, sequence, timing`。
- 区分效果丢弃/代价丢弃、手卡→墓地/卡组→墓地、破坏/素材、检索后丢弃、强制/可选、同时触发排序、HOPT、离场后的区域校验。
- 测试：`tests/test_r25101_events.py`（8 项）覆盖事件字段、路里强制触发、迪夫可选、克露丝强制、35699 误触发回归、卡组检索事件、可选时点错失。
- 已知语义缺口：连锁/发动无效的完整结算、对手事件、部分 V2 未建模条件（见 heuristic_audit 与端点报告）；正式路线一律以真实引擎重放兜底。
