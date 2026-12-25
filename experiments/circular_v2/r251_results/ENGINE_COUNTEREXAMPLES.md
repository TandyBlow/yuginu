# 真实引擎验证与反例（P0-X）

数据：`zhanji_r251.json` 的 `z6_engine_laplace` / `z7_r25_plan_engine`，复现入口 `r251/engine_lab.py:replay()`（R6 `Driver` + 真实 ocgcore DLL，`make_controlled_spec`）。

## 1. R25 六阻抗抽象计划：首个非法动作（Z7）

输入：R25 接受用例同手牌 `[36521307, 27182739, 17946349, 87804365, 74652966]`，对手 5 张通常怪兽，先后执行计划前两步：

1. `normal_summon 17946349`（径武）→ 引擎接受（`place:0/4/0`，chain 通过）。
2. `set_trap 87804365`（超阶乘）→ 引擎接受（`SELECT_PLACE place:0/8/0`，进 SZONE）。
3. 计划第 3 步 `extra_xyz_summon 87804365 → 88021907` → **非法**。此时引擎 `SELECT_IDLECMD` 实际提供：
   `['spsummon:c60303245:64:5', 'spsummon:c30342076:64:7', 'spsummon:c24842059:64:8', 'activate:c36521307:2:0:d584340912', 'activate:c27182739:2:1:d0', 'to_ep', 'shuffle_hand']`
   既无 `activate:c87804365`（超阶乘当回合盖放不能发动，且墓地没有斩机怪兽作为对象），也无 `spsummon:c88021907`（场攻只有 1 只 Lv4，不满足 Xyz 3 只 Lv4）。

**首个规则错误**：第 3 步把“陷阱已盖放”当作“已可发动并从墓地/额外拉出拉普拉斯”。根因是旧模型既没检查 `trap_ready(needs_prior_turn=True)`、也没检查 GY 斩机目标与额外 Mathmech Xyz/Synchro 的素材合法性。修正（通用，不针对本卡）：`bindings.precheck` 强制 `trap_ready`；`procedural.handler_for` 依据 `SynchroSummon/XyzSummon` 提示 + GRAVE filter 做通用“墓地素材额外召唤”，按 `materials.check` 校验组合；`rule_summons` 对 Xyz/Synchro/Link 素材做真实程序匹配。

## 2. 修正后的可行路线（真实引擎）

`engine_lab.LAPLACE_SCRIPT` 在真实引擎跑通（`ok=True`，33 个 prompt，最后字段）：

- 终态场上：`88021907 拉普拉斯`（overlays=`[36521307, 27182739, 17946349]`）+ `16360142 减武`；墓地空；手牌 `[87804365, 14025912]`。
- 引擎在 Xyz 召唤后主动给出 `SELECT_EFFECTYN yes:c88021907`（拉普拉斯诱发效果可发动），下一 prompt `SELECT_CARD` 提供 3 个超量素材之一作为 detach 选择。
- 路线步骤：圆武 e1（cost 从卡组送减武入墓）→ 西格玛 e1（手牌自跳）→ 通常召唤径武 → 径武 e1（从墓地特殊召唤 Lv4 电子界减武）→ 用圆武+西格玛+径武 Xyz 召唤拉普拉斯（引擎 `SELECT_CARD` 给出 4 种合法 3 素材组合）。

这说明：修正模型给出的多步动作顺序与素材选择在真实引擎中被接受；但仅验证到“1 个阻抗终端（拉普拉斯）+ 触发可发动”，**未**在引擎中拼出 6 阻抗终态。

## 3. CEGAR 记录（本轮实际做的部分）

| 轮次 | 反例 | 缺失约束 | 通用修复 | 结果 |
|---|---|---|---|---|
| 1 | 超阶乘在当回合盖放后直接 Xyz | `trap_ready` 时点 + GY 目标 + 额外素材匹配 | `bindings`/`procedural`/`materials` 通用约束（无卡号特判） | 引擎不再提供非法动作；改用合法路线通过 |
| 1 | 独角兔(Lv+通常召唤) 假阳性 | `IsSummonType(normal)` + ATK≤1000 | `materials._ok` 对 IsSummonType 检查 entry.normal | 引擎差分 9/9 无假阳性 |
| 1 | 24842059/30342076 假阴性 | `IsLevelBelow(4)` 语义 | `filter_invoke` ≤/≥ 修正 | 引擎差分 9/9 无假阴性 |

未完成：独立 held-out 反例批次的重放、多轮 CEGAR 自动迭代框架、对手回合动作/时点/连锁的引擎验证（见 W5 缺口）。失败分类字段目前仅按人工记录的 4 类（计划非法/素材非法/过滤假阳假阴/时点）整理，没有自动分类器。
