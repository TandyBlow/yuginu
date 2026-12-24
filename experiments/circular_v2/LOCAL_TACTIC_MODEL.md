# R22 局部战术模型、因果切片与功能等价

## 1. 表示 t=(P,C,O,R,B,A)

- 代码：`r22/extract.py`、`extract_ops.py`、`flow_sim.py`、`flow_build.py`、`resources.py`、`material_rules.py`、`preconditions.py`、`op_model.py`。
- **P 前置**：不消耗的条件/资源要求，如场上/墓地/额外要求、区域限制、卡牌文本前置、额外怪兽不在 EMZ 等。
- **C 消耗**：实际被消耗的卡/素材（具体卡号、deck_card、generic_card 通用素材、effect_use/HOPT、normal_summon 通召权）。通用素材带 `patterns`，可有 `material_rule` 与 `unmodeled` 标记。
- **O 产出**：卡牌到目标区域/位置、overlay 素材、伤害、LP 变化、资源状态。
- **R 限制**：自肃/不能特召/通召限制/攻击限制/只能一只攻击等，来源与原引擎代码/文本片段保留。
- **B 绑定**：对象变量 `v*/o*` 与匹配卡号，动态输出绑定（`*_generic`）和 overlay↔mzone 绑定；结合 `plan_apply.py` 在规划中替换为实际素材。
- **A 动作**：原样 op 序列（activate/select/place/position/spsummon/chain 等标签、prompt、code、desc、location、seq），不做抽象改写；`executor.py` 按 ops 逐项恢复。

每条战术还记录来源种子/轨迹/模式/win 标记、窗口边界、支持计数、`root_safe`、`verification`、去重签名。签名哈希包含 ops/P/C/O/R/effect_uses，避免把不同绑定或限制的错误合并。

## 2. 边界发现与因果切片

- 稳定边界：`chain_after==0` 且事件/提示稳定点；从边界向前/向后取 1/2/3 个 block 窗口、根到边界、终止窗口、循环窗口。`discover.py` 对每个轨迹重放 → `extract_trace`。
- 因果资源模拟 `flow_sim.py`：对每个事件/操作追踪消耗与产出 token，按卡号/绑定/区域匹配；pending deck 引用、跨步移动、overlay 素材、对象同一性；只有真实被消费的 token 进入 C，仅被要求未消耗的进入 P；纯事件先后不作为因果边。
- `flow_build.py` 组合成 P/C/O/R/B：素材选择具体消耗（`material_groups/material_covered`）与通用素材要求分开，避免同一素材被重复计数；未覆盖素材要求标 `unmodeled`，规划 `_quick_ok` 拒绝。
- 文本前置 `preconditions.py`：只对效果第一段（`desc.split("②")[0]`）提取自身场面条件，避免把 ② 的条件误加到 ①；支持“额外怪兽在场/不存在 EMZ 怪兽”等通用条件。

## 3. 功能等价与反事实替换

代码 `equivalence.py`：对本卡组所有局部战术的通用素材要求生成卡牌满足向量，同向量聚类；再按 provisions/flags 区分 context_equivalent / extra_cost_or_benefit / conditional_or_extra_effect；另输出单向替代（向量严格超集）、仅素材额外怪兽、具体卡号要求（不可替代）。

结果（`equivalence_*.json`）：
- 斩机：8 个非平凡等价类，33 卡；9 个通用消耗要求反事实测试，匹配卡全部接受、非匹配卡全部拒绝（9/9）。
- 耀圣：9 类，30 卡；6 个测试 6/6。
- 英雄：9 类，35 卡；8 个测试 8/8。
- material_only：斩机 2、耀圣 7、英雄 5；concrete 不可替代卡列表各 80 项以内保留。
- 真实引擎替换证据：`zhanji_composed_win.json` 中规划实际按资源匹配选素材，原 ocgcore 54 ops 回放 verified=true；说明替换不是只停留在向量层。
- 限制：等价类只相对“已观测通用要求集合”定义，不是全卡池完整规则等价；未观测上下文保留未知。

## 4. 胜负轨迹、失败抽取与去重

- DB 统计：斩机 476 战术/76 源轨迹（4 胜源，72 败源），原始 2532，去重率 0.812；耀圣 285/78（1 胜，77 败），原始 1721，去重率 0.834；英雄 173/80（1 胜，79 败），原始 888，去重率 0.805。
- 多源复用战术：斩机 472、耀圣约 98% 单/多源比、英雄约 92%+；`support` 保留每个来源种子/轨迹/win。
- 失败轨迹不是直接删除：全部进入 DB 并带 `n_win_sources/n_fail_sources`，供 `evaluate` 的 win_only/failure_only/balanced/cross 方法及 A/B/C/D 诊断使用。

## 5. 事后验收（对斩机/耀圣人类已知关系）

冷启动我发现不读取人类已知关系；事后对照：
- 发现覆盖：圆武/减武/径武/并行超限龙/达朗贝尔作为通召/检索/素材桥；电子界自肃与攻击限制被 R 记录；防火龙暗流体攻击力随墓地额外怪兽种类变化被探索战斗观察学习（`attack_profile` 的 `battle_atk_by_grave_types`），非硬编码卡号。
- 未稳定覆盖：完整“通召检索→展开→阻抗/斩杀”需要把多窗口按正确提示顺序串起，规划器常卡在素材/条件匹配与提示顺序；正式 holdout 0 胜，说明局部关系发现 ≠ 可执行制胜策略。
- 意外关系：失败轨迹中的战术在种子 14003 组合中成为必需步骤（见 `failed_trajectory_abcd.json`），支持失败经验可复用的假设（仅限该开发场景）。
