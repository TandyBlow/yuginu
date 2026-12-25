# R25.1 中文使用手册

## 目录

- 新模块：`experiments/circular_v2/r251/`（46 个 `.py`，全部 ≤200 行，见 `freeze_manifest_r251.json`）
- 结果：`experiments/circular_v2/r251_results/`（JSON + 中文报告）
- 测试：`experiments/circular_v2/tests/test_r251_core.py`（9 项新增，全套 337 项）

## 一键复现

在 worktree 根目录 `D:\others\yuginu\build\circular-v2-solver` 下：

```bash
# 全量实验（约 100–170 秒，含真实引擎差分与 8 个留出卡组正向搜索）
python -m experiments.circular_v2.r251.run_all

# 全部回归测试
python -m pytest experiments/circular_v2/tests -q --disable-warnings

# 仅 R251 核心测试
python -m pytest experiments/circular_v2/tests/test_r251_core.py -q
```

## 各模块职责

| 模块 | 职责 |
|---|---|
| `cards.py` / `paths.py` | 卡元数据访问（封装 `r22.card_meta`）、setcode 16-bit lane、路径常量 |
| `filter_*.py` / `filters.py` / `negated.py` | V2 AST 过滤条件提取、否定存在、setcode/阈值语义 |
| `procedures.py` / `procedure_v2.py` / `materials.py` | 融合/同调/超量/连接/仪式程序解析与素材合法性校验 |
| `action_reqs.py` / `action_provs.py` / `action_compile.py` / `action_fields.py` | 编译 P/R/C/E/L/T 五类约束与产出 |
| `self_cost.py` / `compile_util.py` / `or_groups.py` / `proc_hints.py` | 自 cost、去重、OR 组、程序提示辅助 |
| `bindings.py` / `costs.py` / `apply.py` / `procedural.py` | 约束绑定、cost 支付、状态迁移、通用多段程序效果 |
| `rule_summons.py` | 通常召唤/盖放/规则额外召唤与素材结算 |
| `state.py` / `caps_state.py` | 状态表示与能力画像（阻抗/削手/保护等） |
| `forward.py` | 前向搜索与启发式（只用于排序，不作合法性依据） |
| `status.py` | 8 布尔状态、M1/M2/M3 模式、旧/新 reached 判定与反例 |
| `hypergraph.py` / `hypergraph_sets.py` / `oracle.py` / `scenarios.py` | AND-OR 反向推导与独立前向暴力 oracle（27 场景） |
| `probability.py` | 精确 5 张起手超几何 DP |
| `branch_audit.py` | V2 全池分支审计与四类标签 |
| `engine_lab.py` | 真实 ocgcore 回放（R6 Driver + r6 continuation） |
| `exp_*.py` / `run_all.py` | 各实验与隔离审计/冻结清单 |

## 关键事实约定

- 严格模式 `optimistic=False`：unmodeled 条件判不满足；`optimistic=True` 仅供调试，不作接受依据。
- 8 个布尔输出字段：`goal_met, capabilities_identified, abstract_plan_found, legal_order_found, engine_verified, response_window_realized, budget_exhausted, search_complete`。预算耗尽不等同不可达。
- `reached` 旧公式 `ce["co_usable"] >= min(target_units, ce["independent_effect_units"])` 保留在 `status.reached_old` 仅供反例对照；新判定 `status.reached_new` 要求两者均 ≥ target。
- 通用模块不含卡号/卡名特判；验收脚本可含测试手牌与回放脚本（见 `isolation_audit_r251.json`）。
- 真实引擎仅在验收实验中使用；通用模块不读 `zhanji_constraints.py`、`r13_results`、`r25_results`。

## 已知限制

- 多段程序效果仅通用识别两类（墓地素材额外召唤、墓地连接召唤），非逐卡覆盖。
- 条件/过滤中 `IsSummonType`、`GetSequence`、连接区/箭头、多数 `*HasEffect` 等仍为 unmodeled。
- 真实卡的多层反向求解器未实现；真实卡上的 6 阻抗终态、魔女的一击少卡路线、联合不可达实例未证。
