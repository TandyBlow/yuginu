# 路线优化数学模型（P5–P8）

## P=(H,D,X,C,A,O,L,R)

- H 起手需求：`opening_requirements`（槽位、类型过滤、固定卡、是否消耗）
- D 主卡组件：`deck_req`；X 额外组件：`extra_req`；C 动作序列：`steps`
- A 终场能力：`capability_predicates`；O 终场区域：`final_zones`
- L 限制：`locks`；R 资源向量：`resource_vector`（opening_slots / typed_slots / normal_used / deck_component_cards / extra_component_distinct / lock_count / hand_remaining / field_count / grave_count 等）

## 支配与不可比较

- 严格支配：Q 的能力谓词集合 ⊇ P 的集合，且所有资源轴不差、至少一轴更好（`route_model.dominates`）。
- 无加权总分；所有 Pareto 非支配路线全部保留（`route_model.pareto_front`）。
- 路线等价级别 E0–E5 定义见 `route_model.equivalence_level`；E4 需真实引擎干扰探测。

## 后向需求与替换

- `dependency.replacement_plan` 提取检索实体、过滤条件、下游角色（通常召唤/连接素材/融合素材/代价/目标）。
- `route_match.replay` 支持前缀替换 + 后缀重连、跳过已满足的通常召唤、按原后缀目标缩小候选分支。
- 引擎验证 `verify.verify_route` 对每条候选路线独立重放；失败状态 `ENGINE_REJECTED`。

## 本次优化运行

```json
{
 "route_id": "r2510-2ff7ebb1cbe0",
 "status": "VERIFIED",
 "candidate_count": 60,
 "n_route_successes": 96,
 "n_verified": 88,
 "seconds": 43.35,
 "orig_resources": {
  "opening_slots": 2,
  "extra_opening_slots": 1,
  "typed_slots": 1,
  "fixed_opening_cards": 1,
  "normal_used": true,
  "normal_summon_count": 1,
  "discard_count": 1,
  "deck_component_cards": 5,
  "deck_component_distinct": 5,
  "extra_component_distinct": 3,
  "hand_remaining": 1,
  "field_count": 2,
  "grave_count": 4,
  "banished_count": 0,
  "lock_count": 0,
  "external_steps": 0
 },
 "plan": {
  "ok": true,
  "search_step": 0,
  "entity": 96576187,
  "roles": [
   "fusion_material",
   "material",
   "normal_summon",
   "search_result"
  ],
  "search_filter": {
   "type_groups": [
    {
     "mask": 1,
     "names": [],
     "all": false
    }
   ],
   "race_groups": [
    {
     "names": [
      "RACE_FIEND"
     ],
     "bits": 8
    }
   ],
   "attr_groups": [
    {
     "names": [
      "ATTRIBUTE_LIGHT"
     ],
     "bits": 16
    }
   ],
   "abilities": [
    "IsAbleToHand"
   ]
  }
 }
}
```
