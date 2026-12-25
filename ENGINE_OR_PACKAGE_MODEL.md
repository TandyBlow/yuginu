# R25.4 引擎/程序模型说明

## 1. 代码与数据位置

- 新代码：`experiments/circular_v2/r254/`（全部 `.py` ≤ 200 行，拆分见下）
- 实验结果：`experiments/circular_v2/r254_results/`
- 修改的既有代码：
  - `experiments/circular_v2/r23/effect_parse_parse.py`：补 `_rx_hint`，修复灰流丽/屋敷童/骷髅大王 effects 解析 NameError。
  - `experiments/circular_v2/r23/effect_parse_api.py`：异画 cid 回退到主卡语义缓存。
  - `experiments/circular_v2/r251/cards.py`：异画 cid 的 identity/raw Lua 回退。
  - `experiments/circular_v2/r252/executor.py`：`apply_xyz` 允许同名不同实体，单实体不可复用。
  - `experiments/circular_v2/r253/filters.py`：改为复用通用锁解析器并保留 filter 工具函数。
  - `experiments/circular_v2/r253/locks.py`：新通用额外卡组类型锁解析器。
  - `experiments/circular_v2/r253/compile.py`：编译锁记录补充 allowed_types/allowed_setcards/raw。

## 2. 从 YDK 到资源图（无字段/无系列输入）

1. `paths.read_ydk` 只读 `main/extra/side` 的 cid 列表，卡名只用于中文展示。
2. `profile.profile(cid)`（`@lru_cache`）读取：
   - r23 `effect_parse_api.card_semantics(cid)` 的通用语义（demands/supplies/locks/effects）
   - r251 `actions.card_actions(cid)` 的通用动作分类
   - cdb 的 type/race/attribute/level/setcode 元数据
   输出 `needs/supplies/output_rows/conditions/effects/flags`。
   - needs 类型含 reveal、pay_cost、require、target、require_target、consume、slot、state。
   - outputs 分 realized/conditional，并保留 eid、conditions、source。
3. `relations.build_graph(deck)` 产出：
   - 节点：每张卡的 cid、数量、中文名、identity、outputs、flags。
   - 有向关系：search、special_summon_{deck,extra,grave,hand,removed}、revive、send_to_grave、recycle、place_field、reveal_condition、pay_cost、target_demand、demand_identity、lock_conflict 等。
   - 超边：
     - `reveal_multi_attribute`：多属性/多张手牌展示条件（如 螺禅 e4 需要 FIRE+DARK 手牌），保留 per_attr 与 min_count。
     - `extra_material`：额外怪兽素材合法性由 r251 `materials.check` 给出组合列表、level/count/procedure，**不把三体素材拆成三条独立召唤边**。
   - 锁：`locks.parse_locks` 只解析 `EFFECT_CANNOT_SPECIAL_SUMMON` 所在 effect 块的 `SetTarget` 函数体，支持 race/type/setcode 的 EXTRA/ANY 范围。
   - 统计 `stats`；`shared_targets` 记录多个 provider 指向同一目标的资源竞争。

## 3. 轴候选模型

`model.axis_record` 固定字段：`id, cards, tactics, external_inputs, outputs, locks, roles, subaxes, meta`。
`axes.discover_axes` 分四类候选：

| kind | 触发方式 | 关键约束 |
|---|---|---|
| `conditional_chain` | 有限宽 supply 关系 + provider 条件输出 + consumer 具输出/自跳 | provider 在卡组主卡组，按 (provider,eid,type) 聚合，去重 |
| `search_entry_chain` | realized search 窄过滤 → 自跳/调度/检索目标 | 目标必须能进场/继续 |
| `attribute_reveal_network` | 主卡组 reveal 需求按属性聚合 + 同属性 provider 池 | 每个 consumer 生成 subaxis；provider 为可替代池 |
| `extra_material_hyperedge` | 合法 extra_material 超边且 target 与至少一个素材共享系列 | 不共享系列/无系列 → `generic_material_hyperedge` 归入 `material_candidates`，不计入轴 |
| `solver_xyz_tactic` | 对额外卡组每个 Xyz 目标运行 r252 反向求解 + r253 编译/验证 | 状态 engine_verified / solver_candidate |

允许：同卡多轴（同一 cid 出现在多个轴）、重叠、嵌套；`extract.extract_axis_components` 把每轴分为 essential/substitutable/optional。

## 4. 真实引擎验证路径

- `engine_cases_common.py` 使用 R6 `make_controlled_spec` + `Driver` 搭双人受控局面，逐 prompt 记录选择与区域事件。
- `engine_cases_ff.py` / `engine_cases_vs.py` 共 14 个场景，覆盖：
  - 消防员连锁、无卡组目标、通召触发、战斗机在卡组手牌墓地场上的位置差异、两张战斗机一张在手；
  - VS 螺禅展示不消耗、展示后可继续手坑、手牌展示后属性丢失、同卡满足两次不同展示、FIRE+DARK 多属性展示破坏同列怪兽、灰琉丽/增殖的G 替换显示 FIRE 判断。
- `tactics.py` 对任意 YDK 的额外 Xyz 目标调用 r252 求解、r253 编译、r252 verify（G1/G2/G3 检查）得到 tactic 记录；solver 结果回灌到 `axes.discover_axes(solver=...)`。

## 5. 反事实与概率

- `counterfactual.py`：
  - `deck_capability_score(F(G))`：每卡 realized tags + 条件 row 中 supply filter 能被同卡组其它卡满足的 tags；输出 `{score, by_card}`。
  - `joint_contribution`: `I(A,B;G)=F(AB)-F(A)-F(B)+F(empty)`。
  - `firefighter_counterfactuals`: A 移除 / B 禁用效果保身份 / C 保效果改属性 / D 同资源类替换 / E 宿主展示汇总 / F 联合贡献 + 对照。
- `multiprob.py`：
  - F5：对 `x1∈0..3, x2∈0..3` 16 个向量做 5 张手牌精确超几何分布，分别统计 P(handtrap present)、P(legal deck target)、P(FIRE resource)、P(handtrap usable given held)、P(duplicate) 等。
  - `pair_probabilities`: 用 r253 的类压缩与多重集枚举，精确算 P(A)、P(B)、P(A∨B)、P(A∧B selectable)、P(A∧B joint same route)。

## 6. 主机（host）与反例边界

- `hosts.py` 将组成分 `[灭火员×3 + 战斗机×1]` 替换进 16 副宿主：原 VS、一组合成40张通常怪、r23 九副、MDPro3 五副；同时记录通用手坑面与 FIRE 支援面。
- `boundary.py` 读取冻结的 `acceptance_cases.json` 与 `acceptance_freeze.json`，用当前通用模块计算 A–G、H–Z 观测结果；算法模块不读取 case id/卡名/预期标签。

## 7. 无硬编码边界

通用分析模块（`profile*`, `relations*`, `axes*`, `compat*`, `discover_pool*`, `pool_candidates*`, `tactics`, `counterfactual`, `multiprob`）不出现消防员/斩机/耀圣专用规则、卡号、中文卡名分支；仅使用通用字段过滤、属性/种族/等级、Lua 语义与通用资源类型。`engine_cases_*`、`hosts`、`extract` 中出现的具体卡号属于测试/报告/压缩分析脚本的固定输入（例如验证场景的卡组、指定预算表），不参与通用轴识别算法。
