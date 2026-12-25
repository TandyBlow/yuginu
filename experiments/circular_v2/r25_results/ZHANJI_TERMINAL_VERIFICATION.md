# ZHANJI_TERMINAL_VERIFICATION

## 玩家假说与卡片核对

| 假说部件 | 卡号/脚本 | 静态确认 |
|---|---|---|
| 彩流体 + GY 融合 → 1 S/T 无效 | 64211118 `e2` send_deck_or_extra_to_grave + 92422871 墓地 `e2` `NegateActivation` scope spell_trap soft | 是；924 需 642 先送墓；642 e1 额外有战斗阶段 monster effect negate（条件能力，单列） |
| 协码 → 1 万能无效 | 39138610 `e2` `NegateActivation` scope omni hard，cost release linked Link，OTP | 是（R6 引擎 599 探针通过） |
| 超阶乘 → 对手回合加速 Xyz 出拉普拉斯 | 87804365 `e1` extra_synchro/extra_xyz + `88021907` Xyz summon | 是（R6 探针通过） |
| 拉普拉斯 → 1 场去除 + 1 削手 | 88021907 `e1` 同一效果 multi send（手/怪/魔陷 3 类，1 unit）+ discard random 1 | 是；3 类目标不重复计阻抗 |
| 径武作为素材 → 1 三色效果无效 | 17946349 `e2` 授予 `granted:e1@effop` `NegateEffect` scope omni soft，Xyz 素材条件，OTP | 是（generated record；R6 探针通过） |
| 小火码墓地 → 驱动龙全场破坏 | 74652966 `e3` extra_link_summon（GRAVE，banish 自身 cost）+ 13203964 raw removal all MZONE | 是；13203964 仅 overlay raw Lua |
| 暗流体 → 1 怪兽效果无效 | 68934651 `e3` `NegateActivation` monster soft，counter_limited，无 OPT | 是（R6 探针通过） |

- 原 YDK：40 主 + 14 额外；候选包含 `64865` 主卡、`13203964` 额外。合法对照副本 `r25_results/decks/zhanji_r25_40_15.ydk` = 原主卡 40 + 候选额外 15（仅多 `13203964`，不超 15；`64865` 不塞回主卡）。原始 YDK 未修改。
- Overlay：`13203964`、`64865` 从 `r6_data/scripts/` 读取；`13203964` 不在 `script.zip` / V2 sqlite。

## S1 静态（`zhanji_static.json`）

18/18 检查为 true，包括：642 e1/e2、924 S/T soft + banish + GRAVE range、391 omni hard + release + once/turn、878 extra xyz/synchro、880 multi send + discard + detach、179 granted negate、746 extra link + banish、132 wipe all + immune/destroy_replace + raw fallback、689 monster soft + counter_limited。

## S2 引擎（`engine_samples_zhanji.json`）

R6 受控 ocgcore 探针全部 checks=true（0.85 s）：`spell_trap_negate_via_grave`（含 `chain_disabled_effect_negate=false` 说明 924 是 activation negate）、`accord` 4 个正例 + unlinked/no-cost + once-per-turn、`superfact`（Laplace 召唤/授予、效果 negate 而非 activation、同一回合不复用）、`accel_link_13203964`、`darkfluid_counter_negate`。

## S3–S4 共存与合法时序（`zhanji_constraints.py`）

基线下：`independent_effect_units=6, independent_uses_upper=6, co_usable=6, temporal=6, opponent_realized=6, resolved=6`。resolved 序列：`setup_send_924 → accel_driver → accord_omni → summon_darkfluid → darkfluid_negate → spell_trap_negate → trap_activate → attach_17946349 → laplace_discard → laplace_granted_negate → laplace_removal → driver_wipe`。

假设（未由引擎整套验证）：642 e2 在 642 被消耗前送 924 入墓；746 消耗 642 并在连接区放置 13203964；391 在驱动龙清场后释放连接区 13203964；3 个对手怪兽使 Laplace 与 wipe 都能结算。模型显示 6 个阻抗可在同一对手回合时序共存，**未发现必须修改规则才能成立的矛盾**，但整套 co-existence 仍是抽象约束，不是引擎全流程确认。

## S5 目标无关自动发现（`discovery_acceptance.json`）

- 5 卡组合 `[36521307,27182739,17946349,87804365,74652966]`：B/C mode `reached=true`（488 nodes），field impedance 6，provider coverage 6/6，constraints `co_usable=6, temporal=6, opponent/resolved=5`（事件假设下 5）；发现终场含 179/391/642/132/24842059/10045474 等，缺 880 场上去除（880 仅入墓），因此是 6 阻抗抽象终场但**不同卡组构成**。
- 单卡圆武 `[36521307]+4 handtraps`：B/C 500 节点耗尽未达 coverage 6（cov 4/6, field imp 5, constraints co 6, opponent 4/4）；A mode field imp 5。诊断为**预算耗尽 + 抽象目标覆盖**，不是规则不可达证明；需要更大预算/更细素材与检索过滤建模。
- `圆武+径武`：cov 5/6，imp 5，budget exhausted；`无 starter` 诊断：0 阻抗、6 nodes 正常停止（无可执行动作）。
- 自动发现没有读取玩家卡号/推荐终场/路线；`freeze_manifest.json` 与 `isolation_audit.json` 通过。

## S6 反事实（`zhanji_constraints.py` / `TERMINAL_COUNTERFACTUAL_REPORT.md`）

`superfact_negated=4`、`gy_target_banished=4`、`17946349_not_material=5`、`74652966_unavailable=5`、`extra_targets_removed=5`（co 6）、`material_used_early=2`（co 3）、`effect_already_used=5`、`zone_occupied=4`。这些是重新求解剩余动作/依赖，不是简单减法。

## 仍未确认

- 没有真实 ocgcore 整套 6 阻抗同回合全流程 replay；只有逐件探针 + 抽象约束。
- R6 探针中 `59859086`（飞溅闪屏法师）协码场景与玩家“协码”终场卡图需在人工验收中再确认；本报告只确认脚本能力。
- 642 e1 战斗阶段 monster negate 是额外条件能力，未纳入玩家 6 件计数，报告中单列。
