# 刻魔 7 组件 1-5 张多重集实验（R25.10.2 P5）

- 多重集数: 735，实验次数: 2205
- 预算: `{"expansions": 70, "time_limit": 1.0, "max_depth": 8, "route_cap": 1}`
- 条件中性填充卡: `[35699, 2830693, 3557275, 5230799]`
- 注意: 每次求解有预算上限；未穷尽状态标记为 BUDGET_EXHAUSTED/DEPTH_BOUNDED，仅代表预算内结果。

## 组件角色聚合

| 组件 | 在手手牌数 | 首步可用 | 实际使用 | 未使用 | 同时作为卡组目标 | 多角色 |
|---|---|---|---|---|---|---|
| 98567237 刻魔的咏圣 | 948 | 948 | 948 | 0 | 102 | 948 |
| 60764609 刻印群魔的刻魔锻冶师 | 948 | 927 | 948 | 0 | 0 | 948 |
| 97651498 魔轰神 路里 | 948 | 948 | 948 | 0 | 0 | 948 |
| 96576187 光道恶魔 魏丝 | 948 | 948 | 948 | 0 | 1 | 948 |
| 28803166 红泪之魔 落泪 | 948 | 948 | 948 | 0 | 21 | 948 |
| 19000848 夜明之光 布幽 | 948 | 948 | 948 | 0 | 18 | 917 |
| 71593652 天国之乱 | 948 | 0 | 921 | 27 | 0 | 805 |

## 单卡上手（strict 模式）

- 刻魔的咏圣: status=BUDGET_EXHAUSTED field={'49867899': 1} ever_used=[35699, 2463794, 2830693, 3557275, 5230799, 28803166, 46640168, 49867899, 60764609, 96576187, 97651498, 98567237]
- 刻印群魔的刻魔锻冶师: status=BUDGET_EXHAUSTED field={} ever_used=[35699, 2463794, 2830693, 3557275, 5230799, 28803166, 60764609, 96576187, 97651498, 98567237]
- 魔轰神 路里: status=DEPTH_BOUNDED field={'28143384': 1, '49867899': 1} ever_used=[35699, 2463794, 2830693, 3557275, 5230799, 19000848, 28143384, 28803166, 46640168, 49867899, 60764609, 71593652, 96576187, 97651498, 98567237]
- 光道恶魔 魏丝: status=DEPTH_BOUNDED field={} ever_used=[35699, 2463794, 2830693, 3557275, 5230799, 19000848, 28143384, 28803166, 46640168, 49867899, 60764609, 71593652, 96576187, 97651498, 98567237]
- 红泪之魔 落泪: status=DEPTH_BOUNDED field={'60764609': 1} ever_used=[35699, 2463794, 2830693, 3557275, 5230799, 19000848, 28143384, 28803166, 46640168, 49867899, 60764609, 71593652, 96576187, 97651498, 98567237]
- 夜明之光 布幽: status=EXHAUSTED_COMPLETE field={} ever_used=[19000848]
- 天国之乱: status=EXHAUSTED_COMPLETE field={} ever_used=[]

## 违反简单角色分类的例子（同卡既上手又作为卡组目标/多角色）

### 98567237 刻魔的咏圣
```json
[{"multiset": [98567237, 60764609], "mode": "strict", "roles": {"search": 64, "activate": 108, "discard": 23, "targets": 3}, "deck_used": {"35699": 1, "98567237": 1}, "final_field": {}}, {"multiset": [98567237, 60764609], "mode": "cost_only", "roles": {"search": 93, "activate": 180, "discard": 12}, "deck_used": {"35699": 1, "98567237": 1}, "final_field": {}}, {"multiset": [98567237, 60764609], "mode": "conditional", "roles": {"search": 178, "activate": 370, "discard": 49}, "deck_used": {"96576187": 1, "98567237": 1}, "final_field": {"46640168": 1}}, {"multiset": [98567237, 60764609, 60764609], "mode": "conditional", "roles": {"search": 178, "activate": 318, "discard": 51}, "deck_used": {"96576187": 1, "98567237": 1}, "final_field": {"46640168": 1}}]
```
### 60764609 刻印群魔的刻魔锻冶师
```json
[]
```
### 97651498 魔轰神 路里
```json
[]
```
### 96576187 光道恶魔 魏丝
```json
[{"multiset": [60764609, 96576187, 28803166], "mode": "conditional", "roles": {"normal_summon": 39, "discard": 139, "search": 25, "activate": 14, "materials": 27, "cost": 20, "targets": 12}, "deck_used": {"96576187": 1, "98567237": 1}, "final_field": {"46640168": 1}}]
```
### 28803166 红泪之魔 落泪
```json
[{"multiset": [28803166, 71593652], "mode": "strict", "roles": {"normal_summon": 257, "trigger": 245, "materials": 251, "targets": 129, "cost": 27}, "deck_used": {"28803166": 1, "60764609": 2}, "final_field": {"49867899": 1}}, {"multiset": [28803166, 71593652], "mode": "cost_only", "roles": {"normal_summon": 257, "trigger": 245, "materials": 251, "targets": 129, "cost": 27}, "deck_used": {"28803166": 1, "60764609": 2}, "final_field": {"49867899": 1}}, {"multiset": [28803166, 19000848, 71593652], "mode": "strict", "roles": {"normal_summon": 275, "trigger": 263, "materials": 269, "targets": 134, "cost": 25}, "deck_used": {"28803166": 1, "60764609": 2}, "final_field": {"49867899": 1}}, {"multiset": [28803166, 19000848, 71593652], "mode": "cost_only", "roles": {"normal_summon": 275, "trigger": 263, "materials": 269, "targets": 134, "cost": 25}, "deck_used": {"28803166": 1, "60764609": 2}, "final_field": {"49867899": 1}}]
```
### 19000848 夜明之光 布幽
```json
[{"multiset": [97651498, 19000848], "mode": "strict", "roles": {"normal_summon": 1, "targets": 10, "trigger": 3}, "deck_used": {"19000848": 1, "28803166": 1, "60764609": 1}, "final_field": {"28143384": 1, "49867899": 1}}, {"multiset": [97651498, 19000848], "mode": "cost_only", "roles": {"normal_summon": 1, "targets": 10, "trigger": 3}, "deck_used": {"19000848": 1, "28803166": 1, "60764609": 1}, "final_field": {"28143384": 1, "49867899": 1}}, {"multiset": [97651498, 19000848, 19000848], "mode": "strict", "roles": {"normal_summon": 2, "activate": 1, "targets": 10, "trigger": 3}, "deck_used": {"19000848": 1, "28803166": 1, "60764609": 1}, "final_field": {"28143384": 1, "49867899": 1}}, {"multiset": [97651498, 19000848, 19000848], "mode": "cost_only", "roles": {"normal_summon": 2, "activate": 1, "targets": 10, "trigger": 3}, "deck_used": {"19000848": 1, "28803166": 1, "60764609": 1}, "final_field": {"28143384": 1, "49867899": 1}}]
```
### 71593652 天国之乱
```json
[]
```