# PROTECTION_AND_LOCK_REPORT

## 保护/抗性：提取与反事实

`semantic_audit.py` 从 V2/raw 脚本提取，不把“无效”字样或“全抗”当统一强度。保护类型包括：`target`（不能成为效果对象）、`battle_target`（不能成为攻击对象）、`indestructible_battle`、`indestructible_effect`、`immune_effect`（不受效果影响，按 source 过滤）、`leave_replacement`、`destroy_replacement`、`cannot_negate` 等。

| 卡 | 保护 caps | 反事实：效果破坏 | 取对象除外 | 不取对象送墓 | 战斗破坏 | 解放/代价 | 自身效果 |
|---|---|---|---|---|---|---|---|
| 16643334 辉光龙 光子爆龙 | e2 `indestructible_effect`（Xyz召唤且己方 ATK≥2000 怪；while_on_field）；e3 `target` | 阻断 | 阻断 | 不阻断 | 不阻断 | 不阻断 | 不阻断 |
| 11738489 电子界到临者@火灵天星 | e2 `immune_effect`（不受其他卡效果影响，while_on_field） | 阻断 | 阻断 | 阻断 | **不阻断**（可战斗破坏） | **不阻断**（可作为解放/素材） | 自身效果可用 |
| 13203964 完美电子多元驱动蛇·神龙 | raw `immune_effect + destroy_replacement` | 阻断/可替代 | 阻断 | 阻断 | 不阻断 | 不阻断 | 不阻断 |
| 24092792 狂奏 | e2 `battle_target`（仅战阶/攻击对象保护） | 不阻断 | 不阻断（非战斗目标保护） | 不阻断 | 不阻断 | 不阻断 | 不阻断 |
| 6165656 CNo.88 灾厄狮子 | e2 `target` | 不阻断 | 阻断 | 不阻断 | 不阻断 | 不阻断 | 不阻断 |
| 84815190 鲜花 / 50954680 水晶翼 / 48995978 No.88 | 无 protection caps（鲜花/水晶翼是无效康；No.88 无抗性） | — | — | — | — | — | — |
| 15381421 辉光龙 赛弗特龙 | 无保护；是检索/回收卡（e1 search_deck，e2 return_to_hand，墓地除外回收） | — | — | — | — | — | — |

结论：**全抗 ≠ 不能离场/不能被处理**。到临者可被战斗破坏、被解放/做素材、被非效果方式处理；保护 source 过滤、是否需 Xyz 召唤、是否仅战斗目标都要分别记录。`_protect_block` 是结构化反事实表，不是人工分值。

## 封锁与削手：分开记录

| 卡 | 封锁/lock caps | 削手/discard | 其他 |
|---|---|---|---|
| 59581480 狄娜 | 无阻抗/lock；e1 `hand_self_summon` | e3 `discard` random count=1，`temporary_banish`，结束阶段返回 | V2 未把 e3 误判为 field removal（已修） |
| 13597785 卢西娜 | e1 hand self-summon；e2 search_deck | 无 | e3 quick `to_hand` 弹对手 ≤6 星怪 |
| 85976588 福尔图娜 | e1 hand self-summon；e2 place_from_deck 魔陷 | 无 | e3 quick `to_hand` 目标 either ONFIELD |
| 56651978 蕾吉娜 | e1 hand self-summon（cost 送耀圣手/场去墓） | 无 | e2/e3 `summon_deck`；e4 `return_to_hand` |
| 17946349 径武 | e1 `lock trigger`（self lock）+ granted negate | 无 | 作为 Xyz 素材时生成 `granted:e1@effop` 三色 effect negate |

- 封锁不折算固定阻抗：`Blocked(S,L)=Actions(S without L)-Actions(S with L)` 需按具体可执行动作集合计算；例如 `56651978` 自跳消耗手/场耀圣、`17946349` 的素材授予条件、`74652966` 的墓地除外自肃都必须作为资源/前置依赖。
- 随机/选择/对手选择/临时除外/送墓/破坏分开；`59581480` 是“随机临时除外 1 手”而非场上去除，也不是“削多少等于几次阻抗”。
- 保护与阻抗解耦：有阻抗的卡可以同时有保护；保护不产生阻抗单位，也不自动阻止被解放/战斗破坏。
