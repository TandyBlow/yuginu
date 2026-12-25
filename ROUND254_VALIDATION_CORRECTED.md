# ROUND254 验证修正说明（R25.5 P0）

日期：2026-12-25/26　分支：`experiment/circular-v2-solver`　基线：R25.4 `2e10431`

本文件只处理 R25.4 冻结 50/100/200 卡池中“跨系列引擎验证为 0”的原因、验证逻辑缺陷与修正后的复跑结果。旧文件 `experiments/circular_v2/r254_results/cross_archetype_results.json`、`cross_archetype_pools.json` 未修改；新结果全部写到 `experiments/circular_v2/r255_results/`。

## 1. R25.4 为什么 50/100/200 三个池引擎验证都是 0

冻结结果中的旧统计（`pool_validation_*.json -> legacy_r254`）：

| 卡池 | 候选总数 | 进入验证（engine_verification 非空） | 从未尝试 | 进入验证的 path | solver_ok | statuses | n_compiled 合计 | engine_verified_candidates |
|---|---:|---:|---:|---|---|---|---:|---|
| 50 | 529 | 0 | 529 | 无 | 无 | 无 | 0 | 0 |
| 100 | 1056 | 9 | 1047 | 全部 `A_hyperedge_materials` | 全部 False | 全部 `[]` | 0 | 0 |
| 200 | 3909 | 25 | 3884 | 全部 `A_hyperedge_materials` | 全部 False | 全部 `[]` | 0 | 0 |

三个池合计只有 34 个候选真正进入过验证，且全部是额外卡组素材 hyperedge：

1. **候选入口不对**：旧 `discover_pool.py` 只把 `A_hyperedge_materials`（额外卡组素材合成）送进引擎验证，普通 supply/demand（配对）与 chain（200 条）候选从未进入。pool 50 没有 hyperedge，所以连 0 次尝试都没有。旧结果文件里的 `failure_note` 是 `no engine-verified cross-archetype candidate`，但它不代表“验证失败”，而是“未尝试”。
2. **旧尝试本身构造不合法**：旧验证环境用 `fill = [89631139] * ...` 填满卡组，会有同名卡超过 3 张；额外卡组直接 `deck["extra"] = [t]` 并移除素材，违反 40 张主卡组 / 15 张额外 / 每名 ≤3 张 / 起手 5 张 / 素材与资源必须真实在场等约束。34 次尝试全部得到 `solver_ok=False`、`statuses=[]`、`n_compiled=0`，不能说明候选没有战术。
3. **成功判定谓词错误**：旧代码使用 `if r.get("statuses"): verified.append(...)` —— 只要状态数组非空就算成功。对 R25.4 这 34 条记录，因为 `statuses=[]`，该谓词碰巧仍得到 0；但一旦出现 `["engine_unverified"]`、`["model_infeasible"]`、`["witness_hand_missing"]` 或部分成功状态，就会被误记成成功。
4. **未尝试被混入评估**：旧摘要没有区分未尝试、预算耗尽、验证失败、预期收益缺失；pool 100/200 的 1047/3884 张未尝试不能写成“失败”。

## 2. 修正的验证逻辑（代码）

- 语义与规划：`r255/semantics.py` 从 R25.4 profile 与文本规则归一化动作；`r255/planner.py` 在真实资源状态上逐步展开多步动作；`r255/plan_apply.py` / `plan_moves*.py` 逐分支复制状态、执行 cost / target / search / summon / send / revive / draw 等动作。
- 合法卡组构造：`r255/deckbuild.py` 校验 40 张主卡、15 张额外、每名 ≤3 张、主/额外分区；`r255/plan_state.py` 区分主卡组/额外/手牌/墓地/除外的实际位置。
- 编译与真实引擎：`r255/compile_plan.py` 自动补齐只被实际引用、且符合筛选器的支援卡；`r255/synthesize.py` 用 `r252.engine_exec` 驱动真实 ocgcore 单局回放，检查完整步骤、未结束步骤、core error、目标区域/事件/发动次数等 `checks`；只有真实执行且全部检查通过才是 `engine_verified`。
- 反事实：`r255/counterfactual.py` 在合法变体卡组上移除组件重新回放，移除后失败才记 `counterfactual_confirmed`。
- 状态谓词测试：`r255/synthesize_parts.py` 新增 `legacy_statuses_success()` 与 `verified_evaluation()`；`tests/test_r255_core.py::test_r254_status_predicate_and_corrected_verification` 覆盖空状态、`engine_unverified`、`model_infeasible`、`witness_hand_missing`、部分成功、缺 `target_realized`/`full_sequence`/`checks_all`、未结束步骤、异常对象、真实成功共 11 类输入，并断言旧谓词会把失败状态当成功。`verified_evaluation` 要求全部状态为 `engine_verified` 且目标实现、完整序列、checks 全真、无未结束步骤。
- 预算语义：`pool_validate.py` 将 `not_attempted`（分层采样未抽到）、`budget_exhausted`（时间/引擎预算用完）、`plan_failed`、`engine_failed`、`engine_verified` 分开计数；预算耗尽不计入失败，也不计成已验证。

## 3. 修正后复跑冻结 50/100/200 卡池

数据来源：`r255_results/pool_validation_50.json`、`pool_validation_100.json`、`pool_validation_200.json`、`experiment_c.json`；按来源完整统计见 `r255_results/candidate_processing_by_source.md`。

| 卡池 | 采样 | 去重候选 | 语义支持 | 语义不支持 | 生成计划 | 计划失败 | 引擎尝试 | 引擎执行 | 引擎验证(事件) | 反事实确认 | 引擎失败 | 预算耗尽 | 未尝试 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 50 | 完整覆盖语义支持候选 | 529 | 376 | 153 | 119 | 257 | 80 | 1 | 56 | 25 | 24 | 39 | 0 |
| 100 | 按来源分层各 10 | 1057 | 840 | 217 | 27 | 59 | 27 | 3 | 18 | 15 | 9 | 0 | 754 |
| 200 | 按来源分层各 10 | 3916 | 3409 | 507 | 39 | 61 | 39 | 3 | 30 | 15 | 9 | 0 | 3309 |

补充：

- pool 50 的 376 个语义支持候选全部进入规划（不抽样），80 次为引擎尝试上限；达到上限后仍有 39 个候选的计划未尝试，属于 `budget_exhausted`，不是失败。`semantic_supported=376` 与 `compilable_resource_req=376` 相同，说明当前 exercised 数据中语义支持即具备可编译资源要求；这是当前指标定义导致，不能推断所有池恒等。
- 引擎验证事件数（56/18/30）大于唯一战术数，原因是不同候选关系/source 会生成同一计划，且相同计划会在 50/100/200 池中重复出现。三个池合计 104 个验证事件；按 (池, 卡组, 步骤) 去重为 61 条，再跨池按完整计划签名去重为 52 条。逐来源表见 `candidate_processing_by_source.md`。
- 旧 R25.4 候选数与重生成候选数存在小差异：pool 50 一致（529）；pool 100 冻结 1056、重生成 1057；pool 200 冻结 3909、重生成 3916。图关系数差异对应 `r251/filters.py` 的 setcode 低位兼容匹配修正（例如 target_demand/search/special_summon_grave 关系数变化）：pool100 relations 1142→1143、hyperedges 27 不变；pool200 relations 4816→4824、hyperedges 64 不变、extra_legal 35→36。冻结候选和旧结果未改；`legacy_r254` 仍报告旧的 1056/3909 统计，`candidate_total` 报告当前代码对同一冻结卡池的重生成结果。复跑验证使用重生成候选（因此 100/200 的候选总数为 1057/3916），两者均记录在 JSON 中。
- 负向控制 6/6 满足（`negative_controls.json`）：同属性无需求、cost 送墓不触发 by-effect、错误来源区域（Wolf 需卡组送墓）、无卡组目标时移除组件、HOPT 阻止第二次、单链需要依赖。模式 A 已知答案回放单独记录为 `mode_a_known_replay.json`（Foolish 4 条、一对一 2 条），不计入 B/C/D。

## 4. 修正前后对比结论

- 修正前：34 次非法/仅 hyperedge 尝试，0 verified，且大部分候选未进入流程。
- 修正后：50 池对全部语义支持候选规划并得到 30 条池内唯一验证战术（池内验证事件 56），其中 pool 50 可被完整覆盖；100/200 在分层预算内分别得到 10/21 条池内唯一验证战术（事件 18/30）。所有报告的验证结论均来自合法 40 卡组上的真实 ocgcore 回放与逐项 checks，而非解析推测或未尝试计数。
- 其余依然大量存在的类别（语义不支持 153/217/507、计划失败 257/59/61、引擎失败 24/9/9、未尝试 754/3309）已单列，不作为失败混入。
