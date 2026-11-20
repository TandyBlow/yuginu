# Q7 触发码册（v1，2026-11-18）

按 `delegated-rulings-v1.md` Q7 实施：把 `criteria.code_roster` 从 7 条扩到全池
实际 `(effect_type, code)` 对。**全池效果未实测前不写最终数**。

## 1 枚举方法（可复现）

1. 遍历冻结总账的 O-TRIGGER 开放实例；
2. 把 `rules.code_class` 临时替换为「任意非空 `(type,code)` 都返回类」；
3. 对每条实例调用生产 `closure_declarations.code_slot`，收集它实际会产出的
   `payload.effect_type` / `payload.code`；
4. 去重得到 **689** 对（29,115 条 O-TRIGGER 实例）；不是按常量名猜。

Q7 裁定文本里的 983 是先前估计；本轮实测为 689 对，按实测入册，差异留账。

## 2 分类（规则生成，非逐条人工复核）

| 类 | 条数 | 规则 |
| --- | --- | --- |
| event_trigger | 330 | `EVENT_*` |
| passive_property | 162 | 其余 `EFFECT_*`（默认） |
| rule_modifier | 98 | `UPDATE/SET/CHANGE/ADD/REMOVE/INDESTRUCTABLE/IMMUNE/REDIRECT/EQUIP_LIMIT` 等 |
| rule_restriction | 92 | `CANNOT/DISABLE/LOCK/LIMIT` |
| rule_grant | 7 | `PROC/GRANT/QP_ACT/ADD_EXTRA` |

边界例：`EFFECT_LIMIT_SUMMON_PROC` 同时含 `LIMIT` 与 `PROC`，按上表顺序归
`rule_restriction`；`RESET_CHAIN`（2 条）与数字码（1 条）归 `passive_property`。
**`code_class` 不被 `records_trigger` 核对**；人工抽审须覆盖这些边界。

## 3 核验器修正

`records_trigger` 原先只收「绑定行 ≤ SetType 行 ≤ SetCode 行」；冻结语料有 5 例
`SetCode` 写在 `SetType` 之前。窗口改为「绑定行之后、下一次同名绑定之前」，
与生产取同一绑定内 SetType 的口径一致。

## 4 定向实测（`[本轮实测]`）

113 卡定向交付：

| 项 | 修前 | 修后 |
| --- | --- | --- |
| 记录数 | 25,712 | **26,025**（+313 O-TRIGGER；Q8 后合计 26,102） |
| O-TRIGGER `agrees` | — | **313/313** |
| `full_pool_content` differs | 0 | 0 |
| 逐实例 `no_record` | 0 | 0 |
| acceptance | 113/113 clean | **113/113 clean** |

## 5 未完成

- full14 全池 effect 未实测；29,115 条 O-TRIGGER 是枚举面，不是已通过数。
- Q8 动作表未做；`record_same_ptr`（Q-CONTRACT-DOMAIN）未做。
- `code_class` 规则生成的边界需人工抽审。
- 26,475 条人工抽审未做。

**本文件不构成完成声明。**
