# 真实终场模型（R25.11.1 P2 实现现状）

## 已实现
- 终场逐效果行字段: `cid/name/eid/kind/zone/timing/tags/opponent_facing/target_count/hopt/status/requires_opponent_window/conditional/costs/capacity/unmodeled`。
- `status` 区分: `pending`（触发中）、`legal_now`（当前可发动）、`window_conditional`（需触发事件/对方窗口/条件）、`static`（场卡文本）。
- `capacity`: 对超量取除素材类 cost 计算 `len(xyz_mats)//cost.count`；凯撒两素材时为 2。
- 资源与冲突: 状态记录 `sp_used`、`flags.equips`、`flags.xyz_mats`、`hopt`、`normal_used`、`locks`；终场输出 `competition` 列出同卡多用途。
- 保护标签: 装备赋予 `protect:target` 记录 `protects_cid`；场卡+匹配装备名产生 `protect:effect`；条件文本无装备时不误计。
## 已由真实引擎验证
- 合法状态/代价/能力动态变化: 凯撒 2 素材两次无效后第三次不提供；大圣棺装备时赫赫君王不能被对方 Veiler 取对象，破坏装备后可被取对象。
## 仍缺（诚实限制）
- 未实现完整逐效果条件求值（例如“包含把怪兽特殊召唤效果的卡发动时”的链检查只标注 unmodeled/req:chain_check）；
- 终场聚合仍是标签 unit 计数，不是完整可执行策略/结算模拟；多效果共享起点、互斥分支、费用与结算收益仍有近似；
- 同一效果被多次发动只以 capacity 或 hopt 表达，无通用多次结算收益；
- 统计/概率阶段尚未用此模型重跑 16384。

