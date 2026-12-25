# R23.1 修正记录（R24）

R23/R23.1 冻结结果原样保留（sha256 清单见 `frozen_r231_manifest.json`）；本节记录对 R23.1 结论的修正与复核，不覆盖历史文件。

## 1. 验收导出 semantic_status 修复（P0-D）

- 源文件：`experiments\circular_v2\r231_results\acceptance_r231_results.json`（冻结，不修改）。
- 修复前：user 行 `semantic_status` 为空 31/31，heldout_all 为空 102/102。
- 修复后：user 空 0，heldout_all 空 0。
- 取值分布（user）：{'ok': 22, 'partial': 9}；heldout_all：{'unsupported': 6, 'ok': 77, 'partial': 19}。
- 方法：`semantic_status.card_semantic_status(cid)` 逐效果读取 `patches._semantics(cid)` 的 `status`/`unmodeled`，卡级 roll-up partial > unsupported > ok；输出 `acceptance_r231_fixed.json`，其余字段原样保留。

## 2. 路由归因修复（P0-B 前后对比）

旧 `r231.hand_api.find_start_routes/find_extension_routes` 直接返回 `state_eval.top_trace`（整手最优轨迹，与指定卡无关）。新 `r24.routes.analyze_routes` 按实例 uid 绑定：首动作必须是指定卡自身，或该实例在后续步骤被使用，且相对去掉该卡后的基线有增量。

- 灰流丽(14558127)
  - 旧：starter 角色 []；top_trace 首段 ['元素英雄 天空侠', '元素英雄 天空侠', '命运英雄 血魔-D']；extender 角色 []
  - 新：start 路线 0 条 []；extension 路线 0 条；单独在场可启动=False
- 增援(32807846)
  - 旧：starter 角色 ['starter_indirect']；top_trace 首段 ['元素英雄 天空侠', '元素英雄 天空侠', '命运英雄 血魔-D']；extender 角色 ['extender_pre', 'extender_any']
  - 新：start 路线 1 条 [['增援', '幻影英雄 仿生人', '幻影英雄 仿生人']]；extension 路线 0 条；单独在场可启动=True
- 元素英雄 天空侠(40044918)
  - 旧：starter 角色 ['starter_direct']；top_trace 首段 ['元素英雄 天空侠', '元素英雄 天空侠', '命运英雄 血魔-D']；extender 角色 ['extender_pre', 'extender_any']
  - 新：start 路线 2 条 [['元素英雄 天空侠', '元素英雄 天空侠', '命运英雄 血魔-D'], ['元素英雄 天空侠', '元素英雄 天空侠']]；extension 路线 2 条；单独在场可启动=True

## 3. 引擎验证复核：R23.1 旧判定 vs R24 的 V0–V5

| 探针 | 旧 verified | 新等级 | V5 证据 | 分歧 |
| --- | --- | --- | --- | --- |
| speedroid | True | V5 | spsummon:c53932291 | - |
| zhanji | True | V5 | activate:c27182739 | - |
| ice_setter | True | V5 | spsummon:c50321796 | - |
| ice_mirror | True | V4 | - | - |
| draw2 | True | V4 | - | - |
| reinforce | True | V5 | summon:c40044918 | - |
| burial | True | V4 | - | - |
| reborn | True | V4 | - | - |
| bonfire | False | V5 | summon:c90241276 | - |
| coffin | False | V5 | activate:c2463794 | - |
| fiendsmith | True | V5 | spsummon:c2463794, activate:c2463794 | - |
| clock_trap | False | V5 | select:c74018812 | - |
| robin | True | V5 | select:c17827173@p0:2 | - |
| nadir | False | V5 | summon:c60303688 | - |
| ash | None | V4 | - | - |
| impermanence | None | V4 | - | - |
| heavy | None | V5 | activate:c92895501 | - |

- 17 条探针：{'V5': 11, 'V4': 6}；目标等级达成 17/17；负对照 3/3 通过。
- R23.1 旧验证 10/14 为关键词命中（只等价于 V1 级弱证据）：关键词可在任意后续标签或事件里命中，不要求发动/代价/结算/入区。
- 4 条旧 unverified（篝火/刻魔镇魂棺/狂时钟/天底使徒）均为情景搭建缺失（无合法检索目标、L1 放在手卡、期望 `sset` 而实际为 `SELECT_CHAIN`、缺额外卡组/卡组目标），修好情景后全部到 V5/V4。
- 新增重型电子人 92895501：引擎 V5；同时暴露抽象解析分歧（e1 语义把目标写成 `hand` + 机械族，引擎实际接受场上非机械族「征服斗魂」；抽象模拟器在该情景不枚举此发动）。

## 4. 保留与修正一览

- 保留：R23.1 虚拟卡/上下文角色结论、验收通过率本身（semantic_status 为空不改变 passed）。
- 修正：semantic_status 现为逐卡实际计算值（见 `acceptance_r231_fixed.json`）；路由归因不再返回全局 top_trace。
- 修正：引擎验证从关键词匹配升级为 V0–V5 分级，旧 4 条 unverified 的情景已修复并复核。
