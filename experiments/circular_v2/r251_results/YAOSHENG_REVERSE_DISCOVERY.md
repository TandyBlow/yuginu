# 耀圣自动依赖与反向发现（Y1–Y7 现状）

数据：`yaosheng_r251.json`。通用编译管线读取 40+15 耀圣卡组（`r25_results/decks/yaosheng_r25_40_15.ydk`），未读任何手写约束。

## 1. 自动提取

- 34 张卡、68 个 action、33 张卡至少 1 个 action；caps：`recovery 23 / removal 12 / lock 5 / negate 5 / erase 3 / protection 2 / discard 2 / grave_banish 1`；19 个 unmodeled 条目（条件/过滤方法未建模）。
- 额外卡组程序解析：`50954680 水晶翼同调龙` → synchro，`non_tuner_filter = TYPE_SYNCHRO AND nontuner`，`non_tuner_min = 1`，调整+非调整同调怪兽，等级和 8；`materials.check` 以 `喷气同调士(Lv1 调整)+防火剑刃龙(Lv7 同调)` 返回 legal=True。真实引擎差分用例 `synchro_crystal_wing` 与 `synchro_no_tuner` 均一致。
- 名称/id 核对：`41420027` 为“神之宣告”，不在该卡组；`79606837` 为“虹光之宣告者”，在额外卡组。R25 报告中“崇光 vs 虹光”的称谓与卡 id 不一致处已在报告注明。

## 2. 反向/正向发现

- 单向起点（单张下级手牌）正向搜索：budget_nodes=50 耗尽，最佳 profile `impedance 1, removal 1, discard 1`（路径末步 `59581480:e1`）；`joint_lower` 同样预算耗尽、同 profile。
- 联合目标（多张起手）未做；6 阻抗终态未找到/未验证。
- 跨系列：setcode 分组 `{472:10, 462:5, 4119:2}`（耀圣/宣告者相关 lane），组内共享检索/阻抗资源的结构已由 `cards.setcodes`（16-bit lane 相等）+ `actions.providers` 支持，但跨系列联合反向规划尚未实现。

## 3. 缺口

- 未做真实引擎的耀圣路线回放；未做反向多层（卡组→墓地→额外）求解；未测“一卡起手”与“多卡起手”的最小初始资源对比数值。
