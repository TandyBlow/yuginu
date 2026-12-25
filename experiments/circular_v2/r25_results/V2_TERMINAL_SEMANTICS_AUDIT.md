# V2_TERMINAL_SEMANTICS_AUDIT

## 提取器结构

`v2_astx.py` 以 V2 AST handler 为单位收集 calls/consts/filter/branchy/helper 统计；`v2_negate.py / v2_removal.py / v2_discard.py / v2_misc.py / v2_win.py` 分类，`v2_extract.py` 处理顶层与 generated 记录（`e1@effop` 等）、去重、范围与 raw fallback；`v2_raw.py / v2_raw_more.py` 仅在无 V2 或需补全时使用。

## 全池扫描结果（`v2_scan_summary.json`）

- 卡片 13,227（V2 13,224 + raw fallback 3；overlay `13203964/64865/5559570` 在 V2 缺失或 raw 路径）；耗时 15.249 s；867.4 cards/s。
- 有 caps 10,127 / 13,227；含阻抗 3,146；negate 644；removal 2,268；erase 213；grave_banish 93；discard 300；lock 1,744；protection 1,769；recovery 5,547；direct_win 18；burn 754。
- 未识别 V2 卡 3,100；helper_traced 卡 2,527（25.27%）；branch_ambiguity 卡 9,512（93.93%）。
  - 注意：`branch_ambiguity_ratio` 统计含任意 `IfStep/Cond` 分支，过粗，不代表 94% 语义不可解；后续要按“未解决分支”细分。
- raw fallback 3 张 caps 数见 summary；典型：`13203964`（驱动龙）在 overlay 有 raw Lua 但不在 V2 DB。

## 本次修正的通用提取缺陷

1. `EFFECT_SPSUMMON_PROC`（`record.codes/special_codes`）→ `hand_self_summon`：修复耀圣下级 `13597785 / 59581480 / 85976588` 在手中可以自身特召却被判“无动作”。
2. `EFFECT_TYPE_ACTIVATE` 作为 S/T 发动/效果 scope 证据：`79606837` 虹光从 `monster` 修正为 `omni`（与 R6 真实引擎无效 Raigeki 一致）。
3. `SelectMatchingCard` 同时出现 self/opponent 范围时 `side=either` 优先：修复 `85976588` e3 目标 `ONFIELD` 的弹回。
4. 只以对手手牌为目标的 `Remove/SendtoHand/RandomSelect` 不再额外生成 field removal：修复 `59581480` e3 只记 discard（random, temporary_banish），不重复记 removal。
5. `MoveToField` 从 deck/hand 放魔陷 → recovery `place_from_deck`（`59581480` e2、`85976588` e2）。
6. `SendtoHand`：deck → `search_deck`；自身 → `return_to_hand`；对手手牌临时除外/返回 → discard，不误报 recovery。
7. 同一 effect_id 已识别 `hand_self_summon` 时，不再把同效果误作 `summon_deck`（如 `36521307` 圆武 e1）。
8. `64211118` e2 的 `send_deck_or_extra_to_grave` 接入发现动作时只选择有墓地效果的卡为目标，避免把 key trap 送墓。

## 提取质量与未解问题

- 13,227 张中 3,100 张 V2 完整/部分记录未产出 R25 终场 caps（多为无终场干扰的检索/辅助/装备/永续等，但不能假定全部无关；需人工抽检与更细分类）。
- helper tracing 25.27% 卡片覆盖；分支标记过粗；`generated` 记录 `clone_of` 可能跳过或误归属。
- `direct_win` 18 张仅静态识别；除 No.88/CNo.88 外未逐张引擎验证。`burn` 754 张不能自动当特殊胜利。
- 发现器（`discover_*.py`）的“卡组检索/卡组特召/额外召唤”目标过滤与素材规则未完全建模：这是**抽象计划假设**，不是 V2 AST 提取错误；报告中一律标记 `abstract_unverified` / `generic_extra_deck_materials_unmodeled`。
- 原始 DB、`script.zip`、MDPro3 目录和原始 YDK 未修改。

## 证据分层

- `V0_v2_ast`：AST 静态抽取；
- `V0_raw_lua`：raw fallback（如 13203964）；
- `V1_index`/`manual`：人工核对；
- `V2_engine_offer`–`V5_engine_reuse`：R6 ocgcore 受控探针（`engine_samples_*.json`）；
- 引擎逐项通过只证明该卡/该效果探针，不证明整套 6 阻抗终场同时成立。
