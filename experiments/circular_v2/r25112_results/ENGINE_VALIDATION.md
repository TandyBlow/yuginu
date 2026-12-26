# R25.11.2 真实引擎验证报告

本文件对应 P1 探针、P0 单卡验证、路线库逐手验证、filler A/B 对照与身份审计。所有结论均来自本地 `ocgcore` 回放或本地 `cards.cdb` / Lua 脚本审计，证据文件都在本目录。

## 1. 身份审计（Q1）

- `identity_audit.json` 的 `all_ok` 为 `true`。
- `82135803 刻魔 震怒之日` 与 `11464648 刻魔 赫赫君王` 是两张不同的融合怪兽：
  - `82135803` 在 Lua 中使用 `CATEGORY_DISABLE`、`GetEquipGroup`、`IsLinkAbove(1)`，没有 `EFFECT_IMMUNE_EFFECT`。
  - `11464648` 使用 `EFFECT_IMMUNE_EFFECT`、`CATEGORY_TOGRAVE`、`IsFusionSetCard(0x1b0)`，没有 `CATEGORY_DISABLE`。
  - `79559912 DDD 怒涛大王 决策凯撒` 是恶魔族 6 阶 ×2。
- `r25112/constants.py` 的固定额外池同时包含 `82135803` 与 `11464648`；`capabilities.py` 将
  `desirae_*` 与 `rextremende_*` 分别判定，不再混名。

## 2. P1 真实引擎探针结果

以下探针全部通过（`summary` 中的预期字段已逐项核对）。每个 JSON 同时保留了实际选择标签、执行轨迹和后续 `snapshot2()` 状态。

### 2.1 凯撒（`79559912`，`probe_caesar.json`）

路线：`r25102-98257fb5ab17`（hand `1000`）叠出两素材凯撒；对手连续发动 3 次 `Reborn`（`32864`）之类包含特召的效果。

- 前两次：凯撒的无效效果被提供（offered `[true, true]`），均成功无效对手效果，超量素材数按 `[2, 1, 0, 0]` 变化。
- 第三次：不再被提供（offered 第三项 `false`，negated 第三项 `false`），对手效果正常结算。
- 结论：两素材凯撒是 **两次独立无效**，不是“无条件三色康”或“三次无效”；素材耗尽后不再有可用效果。
- 非适用效果：对手发动 `Dark Hole`（`53129443`）时，凯撒的无效效果没有被提供（`dark_hole_caesar_offered=false`），凯撒被破坏（`caesar_destroyed_by_dark_hole=true`）。即不是任意效果都能无效。

### 2.2 震怒之日（`82135803`，`probe_desirae.json` / `probe_desirae_grave.json`）

- **大圣棺连接值 2（`sequence_link2`）**：震怒之日无效效果被提供（`sequence_offered=true`）；目标选择是合并选择 `select:c14558127@p1:4:0,c23434538@p1:4:1`（`sequence_combined_two_offered=true`）；两张对手表侧怪兽均变为无效状态（`sequence_opp_disabled=[true, true]`）；震怒之日自身不受影响；同一回合第二次发动不被提供（`sequence_second_offered=false`）。因此一次发动可以同时擦两张表侧卡（由一只连接值 2 的装备连接怪兽提供）。
- **镇魂棺连接值 1（`requiem_link1`）**：效果被提供，但只出现单目标选择 `select:c14558127@p1:4:0`，另一张对手怪兽未被无效（`requiem_opp_disabled=[true, false]`），因此连接值 1 只能无效 1 张。
- **无装备（`no_equip`）**：不提供发动（`no_equip_offered=false`）。
- **装备被 MST 去除（`equip_removed_by_mst`）**：去除装备后不再提供发动（`offered_after_equip_removed=false`）。
- **墓地②效果（`probe_desirae_grave.json`）**：
  - 墓地资源不足（用 `Enemy Controller` 送墓后墓地里只有魔法卡、连接素材/大圣棺未满足）：`insufficient_offered=false`，未发动。
  - 资源足够（震怒之日被解放/送墓后大圣棺作为光属性恶魔族进入墓地）：`sufficient_offered=true`，成功发动并处理，连接怪兽回到额外卡组，对手场上对象消失，己方魔法陷阱区为空（`sufficient_self_szone_after=[]`、`sufficient_opp_mzone_after=[]`）。
  - 结论：②不是无条件发动；需要墓地存在可用刻魔连接怪兽（含素材条件），且发动次数/资源按引擎实际判断。

### 2.3 赫赫君王（`11464648`，`probe_rex.json`）

路线：`r25102-34c776a66c08`（hand `1000`，`rextremende_immune` / `protect_effect`）。

- **取对象抗性（装备大圣棺时）**：对手发动 `Effect Veiler`（`97268402`）时，效果本身被提供给对手（因为场上有锻冶师可作为合法目标，`equipped_veiler_offered=true`），但目标列表只有 `select:c60764609@p0:4:1`，不包含赫赫君王（`equipped_targets_rex=false`）。
- **装备被 MST 去除后**：`Effect Veiler` 的目标列表包含赫赫君王（`removed_targets_rex=true`）。
- **不取对象抗性（装备时）**：`Dark Hole` 破坏全场时，装备大圣棺的赫赫君王存活（`dark_hole_equipped_rex_alive=true`）；装备去除后同一 `Dark Hole` 杀死赫赫君王（`dark_hole_no_equip_rex_alive=false`）。
- **送墓回收**：赫赫君王送墓后的③效果被提供，目标选择 `select:c49867899@p0:16:1`，可将大圣棺回收（`recycle_trigger_offered=true`、`recycle_target` 存在）。
- **刻魔卡仍然可以影响赫赫君王**：用 `Twin Twisters`（`43898403`）丢弃刻魔 怜歌（`26434972`），再发动怜歌墓地融合，使用赫赫君王 + 装备的大圣棺作为融合素材，成功召唤新的赫赫君王（`fiendsmith_uses_rex=true`）。说明抗性是“不受非刻魔卡影响/对非刻魔效果的保护”，不是不能成为刻魔融合/刻魔效果的对象或素材。
- **融合召唤①的堆墓与丢弃**：`mill_discard` 路线中，赫赫君王①丢手牌 `60764609` 入墓、从牌组把 `28803166` 送墓（`discard_ok=true`、`mill_ok=true`），赫赫君王留场（`rex_on_field=true`）。
- **不是干扰终场**：赫赫君王是抗性/保护终场，`capabilities.py` 不把它计入 `disruption_any`；震怒之日/凯撒的无效与赫赫君王抗性分开统计。

### 2.4 落泪之日（`46640168`，`probe_lacrima.json`）

- 落泪之日①：`revive_field=true`（选苏生）与 `to_hand=true`（选回手）两条 `or_op` 均可执行。
- ②静态攻击力下降：对手 `CHAI` 3000 → 2400，`atk_delta=-600`。
- ③墓地效果：送墓后提供发动，`burn_delta=-1200`（LP `[8000,8000]` → `[8000,6800]`），`recycle_target=select:c2463794@p0:16:1` 回收镇魂棺，处理后 `lacrima_in_grave_after=true`。
- 结论：①的苏生/回手、②的 -600 光环、③的烧血+回收均由真实引擎复验；这些能力不被当作单独有效终场，而是资源/延长线能力。

## 3. P0 单卡起点验证

测试文件：`p0_single_starts.json`。输入是单张主卡 + 4 张中性 filler 的 5 张起手；`single_starts.py` 使用固定 40 张测试牌组：四张组件各 3 张（向量 `(3,3,3,3)`）+ 28 张中性 filler，额外卡组为 loose 池（每张 2 份）。`with_normal_allowed` 与 `without_normal_summon` 分别求解并验证目标路线。

严格模式（`strict`）结果：

| 单卡起手 | 通常召唤允许 | 通常召唤禁止 |
|---|---|---|
| 锻冶师 A（`[1,0,0,0]`） | `caesar_2mat`、`desirae_equip_seq`、`desirae_negate_two`、`rextremende_immune`、`expand`、`two_lvl6_fiends` 均为 true | 同一组目标全部为 true（`DEPTH_BOUNDED`） |
| 咏圣 B（`[0,1,0,0]`） | 同一组目标全部为 true | 同一组目标全部为 true（`DEPTH_BOUNDED`） |
| 路里 C（`[0,0,1,0]`） | `caesar_2mat`、`desirae_equip_seq`、`desirae_negate_two`、`expand`、`two_lvl6_fiends` 为 true；`rextremende_immune=false` | `EXHAUSTED_COMPLETE`，所有目标 false |
| 红泪 D（`[0,0,0,1]`） | 同路里：凯撒两素材、震怒之日装备路线为 true；赫赫君王免疫 false | `EXHAUSTED_COMPLETE`，所有目标 false |

`cost_only` 模式基本相同；唯一差异是 `B_yongsheng|cost_only` 的 `with_normal_allowed` 中 `rextremende_immune` 为 false（状态 `BUDGET_EXHAUSTED`），而 `without_normal_summon` 中为 true。这是该缓存求解的状态/预算差异，不作为“咏圣不能做赫赫君王”的结论；严格模式及引擎路线已证明咏圣可做赫赫君王。

## 4. 路线库引擎复验统计

`engine_verified_routes.json` 保存了每个 `(mode, variant, filler, hand)` 下每个 cap 的路线和结果；`engine_verification_summary.json` 汇总如下（A 与 B 完全一致）：

| 配置 | hands | caps_ok / caps_total | hands_with_ok |
|---|---:|---:|---:|
| strict / base / A 或 B | 106 | 2784 / 2977 | 105 |
| strict / loose / A 或 B | 106 | 2630 / 2977 | 105 |
| cost_only / base / A 或 B | 106 | 2751 / 2943 | 105 |
| cost_only / loose / A 或 B | 106 | 2587 / 2943 | 105 |

关键 cap 的复验覆盖（`strict|loose|main|A`）：

- `effective_terminal_any`：105 ok / 0 fail。
- `caesar_2mat`：105 ok；`desirae_equip_seq`：102 ok / 3 fail（hand `0122`、`0131`、`1013`）；`rextremende_immune`：35 ok（strict） / 24 ok（cost_only）。
- `two_lvl6_fiends`、`enter_requiem`、`caesar_two_negates`：105 ok。
- 其他失败主要是非终场辅助 cap：`protect_target` 90 fail（strict loose）、`seq_grave_fusion_used` 83 fail、`desirae_equipped_any`/`desirae_negate_any` 50 fail、`next_turn_resource`/`grave_usable_resource` 18 fail、`expand`/`has_zone_action`/`normal_unused` 各 9 fail、`rextremende_summon_mill_used` 5 fail。多数失败记录中路线已执行且 `checks_all=true`，但最终区域与虚拟模型 `zones_match_model=false`，因此未计入 `ok`。
- 空手牌 `0000` 是没有组件卡的唯一合法手牌；它在四个配置中都没有可复验的有效终场，`hands_with_ok=105/106` 是预期结果，不是丢失路线。

## 5. filler A/B 对照

`filler_consistency.json`：

- strict base：A 与 B 的 `P_model`、`P_verified`、`P_dead` 最大绝对差均为 `0.0`；`n_groups` 均为 `12403`。
- strict loose：最大差 `0.0`，`n_groups=12403`。
- cost_only base/loose：最大差 `0.0`，`n_groups=13898`。
- 状态分布也完全一致：strict 为 `EXHAUSTED_COMPLETE=1, DEPTH_BOUNDED=10, BUDGET_EXHAUSTED=95`；cost_only 为 `1, 4, 101`。
- 因此两组中性 filler 的选择不改变任何冻结模型/复验结果；这满足 P2 对 filler 中性化的两项检查。

## 6. 复现命令

```bash
# 身份审计
python -m experiments.circular_v2.r25112.identity

# 单卡起点
python -m experiments.circular_v2.r25112.single_starts

# P1 探针
python -m experiments.circular_v2.r25112.probe_caesar
python -m experiments.circular_v2.r25112.probe_desirae
python -m experiments.circular_v2.r25112.probe_desirae_grave
python -m experiments.circular_v2.r25112.probe_rex
python -m experiments.circular_v2.r25112.probe_lacrima

# 全量 106 手 × 4 配置路线复验（filler A/B 各一次）
python -m experiments.circular_v2.r25112.verify --filler A --workers 6
python -m experiments.circular_v2.r25112.verify --filler B --workers 6

# filler 一致性
python -m experiments.circular_v2.r25112.filler_check
```
