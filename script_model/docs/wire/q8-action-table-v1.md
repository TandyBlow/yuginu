# Q8 动作原子表（v1，2026-11-18）

按 `delegated-rulings-v1.md` Q8 实施：把合同外 `Duel.*` 动作加入 `engine_endpoints`，
以 `action_ref` 承载。**全池效果未实测前不写最终数**。

## 1 枚举

遍历冻结总账的 O-ACTION 开放实例，收集 `callee.receiver_lexical == 'Duel'` 且方法
不在 `engine_endpoints` 的调用：

- O-ACTION 开放实例 **10,394**；不同方法 **59**；未入合同 **58**；对应 **9,976** 条实例。
- 与 full12 的 O-ACTION `same_ptr` 9,976 完全相等。

前几项：`BreakEffect` 2,095、`Release` 1,092、`Equip` 695、`DiscardHand` 640、
`ChangePosition` 583。

## 2 合同（`primitives-v3` → `primitives-v4`）

58 条新条目：

```
id:   PC-DUEL-<METHOD-KEBAB>
sig:  Duel.<Method>()
kind: engine_action
rw:   <Method> 动作（Q8 全池终点）
basis: full14 Q8：<count> 条 O-ACTION 开放实例（Duel.<Method>）
```

非 wired：生产 `closure_actions` 走 `action_ref`（`primitive_id` + `args`），
不使用 v8 `atom_ref`；这是 Q8 裁定要求的承载方式。

## 3 定向实测（`[本轮实测]`）

113 卡定向交付：

| 项 | 修前 | 修后 |
| --- | --- | --- |
| 记录数 | 26,025 | **26,102**（+77 O-ACTION） |
| `full_pool_content` | 26,025 agrees | **26,102 / 26,102 agrees** |
| differs | 0 | **0** |
| 逐实例 `no_record` | 0 | 0 |
| acceptance | 113/113 clean | **113/113 clean** |

## 3.1 接收者命名空间碰撞（已修）

同名方法可能属于不同命名空间（如 `aux.ChangeBattleDamage` 与
`Duel.ChangeBattleDamage`）。生产原先只按方法名查表，2,204 卡样本出现 9 条
`endpoint_receiver_differs`。现在 `closure_rules.receiver_ok` 按合同签名的点号命名空间
限定接收者（`Duel.`/`Effect.`/`Card.`/`Group.`/`Auxiliary.`）；冒号签名不变。
修后同一 2,204 卡样本 **379,070 条、0 differs**（9 条 `rule_unchecked` 仍为已知未判）。

## 4 未完成

- full14 全池 effect 未实测；9,976 是枚举面，不是已通过数。
- 58 条 `sig` 只写方法名（空参数表）；参数角色表未逐条补，`action_ref.args` 已按源码
  实参照录并由 `check_action` 比对字面量。
- `record_same_ptr`（Q-CONTRACT-DOMAIN）未做；26,475 条人工抽审未做。

**本文件不构成完成声明。**
