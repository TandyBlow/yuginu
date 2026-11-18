# Q10 `Duel.GetMatchingGroup` 终点（v1，2026-11-18）

按 `delegated-rulings-v1.md` Q10 实施：把 full12 的 6,208 条
`endpoint_not_in_contract`（O-IDENT `IR-LOCAL-QUERY`）对应的终点加入合同。
**全池效果未实测前不写最终数**。

## 1 合同（`primitives-v2` → `primitives-v3`）

`engine_endpoints` 增：

```
PC-DUEL-GMATCHINGGROUP
sig: Duel.GetMatchingGroup(f,p,l1,l2,extra)
kind: engine_read
return_roles: Group
```

full12 的 6,208 条 `endpoint_not_in_contract` 全部是它（`c20050865` 等）。

## 2 生成与核验

- 生产 `closure_deps.bind` 从合同建 `method → entry` 表：`GetMatchingGroup` 调用
  现在产 `O-DEP` 记录（`target.primitive_id=PC-DUEL-GMATCHINGGROUP`，`args` 照录）。
- 独立 `records_alias.primitive_returns` 读同一合同：`IR-LOCAL-QUERY` 的
  `contract_return_role=Group`，与记录 `recv_kind=Group` 比对。
- 无硬编码：合同是唯一表源。

## 3 定向实测（`[本轮实测]`）

113 卡定向交付（`_tmp_deliv130q10`）：

| 项 | 修前 | 修后 |
| --- | --- | --- |
| 记录数 | 25,659 | **25,712**（+53 O-DEP） |
| `endpoint_not_in_contract` | 72 | **0** |
| `full_pool_content` differs | 0 | 0 |
| `agrees` | 25,587 | **25,712 / 25,712** |

逐实例账本 + acceptance（113 卡）：**113/113 `accepted_clean`**。

## 4 未完成

- full14 全池 acceptance 才给 6,208 的减数；本文件不预写。
- `record_same_ptr` 396,957（Q-CONTRACT-DOMAIN）与 Q8 动作表不在本批。
- 26,475 条人工抽审未做。

**本文件不构成完成声明。**
