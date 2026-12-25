# 斩机自动资源依赖与反向发现（Z1–Z7）

数据：`zhanji_r251.json`、`engine_lab.py`。`zhanji_constraints.py` 的手写 12 动作只作验收参考，通用求解器未 import 它（isolation_audit 检查通过）。

## Z1 自动资源需求提取 vs R25 手写

- 对合法 40+15 斩机卡组（40 张、含额外）编译：40 张卡产出 64 个 action，39 张卡至少 1 个 action；cap 计数：`recovery 25 / lock 11 / negate 7 / protection 6 / removal 2 / discard 1 / erase 1`；18 张卡带 unmodeled 条目。
- R25 手写假设单元（`zhanji_static.json:hypothesis_units`：4 个 negate + 2 个 removal/wipe + 1 个 discard，共 7 项）自动对账：**6/7 匹配**：
  - 匹配：92422871 S/T 发动无效(soft)、39138610 omni 发动无效(hard)、17946349 素材赋予 omni 无效(soft，修正 `_caps` 支持 `granted:e1@effop` 归属后)、68934651 怪兽效果发动无效(soft)、88021907 拉普拉斯多段送墓(1 unit)、88021907 随机削手(单独 1 unit)。
  - 自动遗漏：13203964 驱动蛇（1 removal/wipe）——该卡不在 V2 SQLite 中（仅 overlay raw Lua），`C.effects()` 为空，自动 action 缺失。
  - R25 手写声明 6 impedance + 1 discard；自动 cap 统计与之方向一致，但“独立单元/同时可用”仍需状态级约束（见 Z4–Z6）。
- 自动提取相对手写的补充：`P` 中的 `trap_ready/field_slot/count_limit`、`C` 中的 `detach`/自解放、`R` 的否定存在、`E` 的 `dropped_resources` 交叉校验（例如修正了 36521307 e1 误带的 `summon_deck` 资源）均来自统一编译管线，而非逐卡手写。

## Z2–Z4 反向/共享（现状）

- 单目标与联合目标的**抽象**反向规划已由 `hypergraph` 在 27 个虚拟场景验证（含共享资源、联合不可达、少初始卡多卡组目标）；真实斩机卡上的完整反向展开未实现（见 BACKWARD_PLANNING_REPORT.md）。
- 正向替代结果（`forward.search`，五卡手 `[36521307,27182739,17946349,87804365,74652966]`，budget_nodes=80）：探索 80 态，frontier 601，预算耗尽；15 个终端 `impedance=1`（拉普拉斯：`removal=1,discard=1`），25 个 `impedance=0`；最佳终态场 `[60303245, 88021907, 74652966]`；未找到 6 阻抗。状态 8 布尔：`goal_met=False, capabilities_identified=True, abstract_plan_found=True, legal_order_found=True, engine_verified=False, response_window_realized=False, budget_exhausted=True, search_complete=False`。
- 共享/冲突在 R25 手写变体上已有反例（超阶乘被无效→4、GY 目标被除外→4、径武未作素材→5、炽魂不可用→5、额外目标被移除→5、素材提前使用→2、效果已使用→5、区域被占→4）；自动模型对其中“素材合法性/区域/次数/时点”的部分已能表达，但尚未做同等 8 变体的自动重跑。

## Z6 连续决斗状态（真实引擎）

- 已证：从手牌 `[36521307,27182739,17946349,87804365,14025912]` 在**同一连续决斗状态**内按顺序完成：圆武自跳（cost 送减武入墓）→ 西格玛自跳 → 通常召唤径武 → 径武 e1 特召减武 → Xyz 召唤拉普拉斯（素材 3 张）→ 拉普拉斯诱发效果被引擎询问是否发动（`yes:c88021907`）并可选出 detach 素材。最终场上拉普拉斯带 3 个超量素材 + 减武。
- 未证：6 个阻抗在同一状态同时存在、同一对手回合全部实际结算（response window 真实结算）、超阶乘加速同调分支等。`response_window_realized=False`。

## Z7 失败诊断（已证）

R25 抽象六阻抗路线的前两步真实引擎合法，第 3 步非法；首个错误与通用修复见 `ENGINE_COUNTEREXAMPLES.md`。修正后同一输入不再产生该非法动作，且替代路线在引擎中通过。
