# R25.4 跨系列自动发现

## 1. 候选池（冻结）

生成器：`experiments/circular_v2/r254/pool_builder.py`，seed=254。
数据：`experiments/circular_v2/r254_results/cross_archetype_pools.json`（master size 200，三个前缀 50/100/200，含来源与 sha256）。

| 池大小 | 真实卡组资源 | 资源类型查询(setcode 效果怪) | 随机干扰 | sha256 |
|---|---|---|---|---|
| 50 | 30 | 15 | 5 | 见 pools json |
| 100 | 57 | 27 | 16 | 见 pools json |
| 200 | 120 | 50 | 30 | 见 pools json |

来源：
- r23 卡组、r253 预算卡组、`D:/software/MDPro3/Deck` 的只读卡表；
- cards.cdb 中 `(type & 0x21)==0x21` 的效果怪兽 + r251 indexed 卡；
- 不使用已知答案/目标卡 id 选池。

## 2. 算法

`pool_candidates.py` 三条路径：
- Path A 供给/需求关系：`_rel_candidates` 取跨系列关系且两端都有输出；标记 generic provider / filter 不窄 / 身份或 cost 依赖。
- Path A 链式：`_chain_candidates` 在受限关系类型（search/special_summon/send_to_grave/recycle/place_field 等）上做两步 p→x→z，要求 z 有输出；标记 generic member / identity。
- Path A 超边：`_hyper_candidates` 取合法 extra_material 超边中存在至少两系列素材（或素材系列化但额外目标泛用）。
- Path B 能力反向：`_path_b` 按输出 tag 统计 provider 数量与跨系列 provider 对数。

分类：
- `generic_staple_not_new_axis`：provider 无 setcode / 成员泛用；
- `identity_or_cost_dependency_not_combo`：reveal/pay_cost/demand_identity 等身份或代价依赖；
- `specific_cross_series_candidate`：剩余候选，按超边优先排序，非 generic。

验证：`_verify_extra_candidate` 用候选卡+填充卡构 40 卡卡组，调用 `tactics.solve_target(verify=True)`；引擎验证只接受 r252 `backward.solve` 支持的 Xyz 目标；link/synchro/fusion 返回 `not_xyz_procedure`，Xyz 目标若无合法起手路线也失败。

## 3. 结果

| 池大小 | 图耗时(s) | 关系数 | 超边数 | 候选数 | specific | generic | identity/cost | 引擎验证 |
|---|---|---|---|---|---|---|---|---|
| 50 | 19.6 | 421 | 8 | 529 | 74 | 392 | 63 | 0 |
| 100 | 21.0 | 1142 | 27 | 1056 | 153 | 667 | 236 | 0 |
| 200 | 36.1 | 4816 | 64 | 3909 | 1065 | 1571 | 1273 | 0 |

最大进程 RSS：约 110MB / 127MB / 162MB。耗时主要在图构建（profile 冷启动），轴/候选计算本身 <1s；候选数随池增大近似超线性（421→1142→4816 关系，529→1056→3909 候选）。

## 4. 代表性候选与分类

- 2 卡具体关系（真实跨系列例）：
  - pool50 前三 specific 含 `捕食植物 海鳝猪笼草 → 森罗的渡守 莲花`（send_to_grave），以及多张陷阱/魔法 place_field → 兰卡之虫惑魔。后者多为 `place_field` 语义过宽（把“从卡组盖放/放置”与通用虫惑魔场地/盖放联系起来），属于**泛用/语义过宽候选**，报告明确不当作新轴。
- 3 卡链（候选例，未引擎验证）：
  - pool50: `炼狱的落穴 / K9-66a 霜妖 / 兰卡之虫惑魔`；`一对一 / K9-66a / 兰卡之虫惑魔`。
  - pool100: `星辰炮手 宝瓶魔 → K9-66a → 星辰的裂角`（special_summon_hand → place_field）。
  - 这些链显示一个通用弱点：链方向可能由“place_field/盖放”反向拼接，且 `一对一` 等 generic 卡被误标为 specific 的情况需后续收紧；当前分类已把 `generic_member` 标成 generic，但仍有 no-setcode 之外的泛用链路。
- 超边候选：
  - pool200 首个 specific 超边：`特异英雄 神杖先驱(1948619)` 目标，素材含 `异色眼假面龙(21250202)` + `光道恶魔 魏丝(96576187)`，9 种跨系列素材组合；其次为 `光道主·大天使 米迦勒`、`森罗的守神 森精`、`DDD 深渊王 比尔伽美斯` 等。
  - 这些大多是**“额外目标 + 可用等级/种族素材组合”**：是合法的素材兼容关系，不等于可执行完整战术。200 池 25 个非 generic 超边候选都尝试了求解/验证，全部 solver_ok=False；失败原因分两类：
    1. Link/Synchro 目标不在 R252 求解器覆盖范围（`not_xyz_procedure`）；
    2. Xyz 目标（如森罗的守神 森精 rank8×2）：素材等级虽满足，但所需素材起手无法在第一回合合法上场（无自跳/通召能力不足），因此无解。
- 无任何跨系列组合在池实验中被引擎验证为完整战术（`engine_verified_candidates` 三个池均为空）。

## 5. 与宿主分析的跨系列证据

独立于池搜索，`hosts.py` 的宿主实验提供了引擎级跨系列行为证据：
- 把 `[灭火员×3+战斗机×1]`（R-ACE 系列）放入 VS 卡组（或用户真实 `md_他妈西` 卡组）时，FIRE 展示消费者从 0 变为 8 个（其中多属性 FIRE/DARK 展示 e4 类 5 个），且 14 个引擎场景验证了展示—手坑—属性丢失—替换链路。
- 该证据属于**在真实宿主中的跨系列资源支援**，不是池搜索路径自动找出的候选，但报告中单独作为“跨系列实际配套已由引擎验证”的实例列出，且与纯池搜索 0 验证区分。

## 6. 失败点与下一步

1. **语义宽度**：`place_field/target_demand/reveal` 关系把泛用动作引入链；需要需求侧索引 + supply 过滤窄度评分（而非全连接）。
2. **求解器覆盖**：R252 只支持 Xyz；跨系列候选大量是 Link/Synchro/Fusion，必须扩展 solver 或先做可执行性过滤再验证。
3. **可执行性**：等级兼容≠能上场；需在候选打分前加入起手资源/召唤次数/自跳条件约束（demand index + 剪枝）。
4. **验证成本**：候选 3909 时逐个求解不可行；需缓存已验证子计划、按 (素材组合, 目标) 共享求解、只对有明确素材依赖的候选验证。
5. **评估口径**：specific 1065 中仍含大量泛用素材/身份依赖；后续需要把“素材兼容/泛用补点/身份资源/真正跨系列 combo”四分法固化进输出，并保留全部候选避免截断。
