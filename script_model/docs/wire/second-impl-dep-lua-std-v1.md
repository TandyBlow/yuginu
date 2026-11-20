# O-DEP 终点表扩展：lua_std 与库别名解析（v1，已执行）

2026-11-18。`O-DEP` 内容核验的终点表此前只取 `engine_endpoints` 与
`lib_domain_functions`（35 条），池内 734 条 `O-DEP` 记录落在表外。本片把
`lua_std_primitives` 的可调用名与库域名的别名写法入表，把可判的记录判掉；
剩余 606 条保持未判并说明原因。

## 1 判据调整

`contract_all_endpoints`：

1. 增加 `lua_std_primitives` 中**可调用**的裸名条目（`getmetatable`、`ipairs`）；
   非调用形态（字段读写、变参表构造）按标识符规则过滤，不入表。
2. 库函数域同时登记解析后的点号写法：`aux.AddCodeList` 与
   `Auxiliary.AddCodeList` 都指向 `PC-AUX-ADDCODELIST`（`utility.lua:2` 的
   `aux=Auxiliary` 是源码事实）。

目标匹配不变：`lua_std` 与引擎终点都按 `ref_kind=primitive` + `primitive_id`；
库函数域按 `ref_kind=function_domain` + `domain_id`。

## 2 实测结果（`[本轮实测]`）

| 项 | 判前 | 判后 |
| --- | --- | --- |
| 终点表可匹配调用 | 396,608 | **396,736**（+128） |
| `checked` / `content_proven` | 341,604 | **341,732** |
| `content_failed` | 0 | **0** |
| `unjudged_args` | 0 | 0 |
| 表外 `O-DEP` 记录 | **734** | **606** |
| 账本不欠义务（观察） | 55,004 | 55,004 |

新增 128 条记录全部 proven：`ipairs` 67、`getmetatable` 51、
`Auxiliary.AddCodeList` 10（`procedure.lua` 内部写法）。

双跑一致：`summary.json` SHA-256
`8afb35601f465c0196a3718b6a294be050974a5f00a741a783140e3cc659321a`。

## 3 剩余 606 条（未判，不是失败）

| 记录 | 条数 | 未判原因 |
| --- | --- | --- |
| `c:IsAbleToGrave()` → `PC-CARD-ISABLETOGRAVE` | **604** | 合同条目的签名是点号 `Card.IsAbleToGrave(c)`，注记写「以函数值引用传入过滤器槽位（非调用点）」；源码与记录用的是冒号调用。冒号↔点号的等价需要接收者类型（Card）证明，本片不代判 |
| `Auxiliary.Stringid(...)` → `PC-AUX-STRINGID` | **2** | 合同把它列为 `lib_refs_non_domain`（text-only 豁免），不是 `O-DEP` 终点；本片不把它入表 |

## 4 控制

| 编号 | 构造 | 结果 |
| --- | --- | --- |
| 单元 1 | 临时合同：冒号终点、库域、`ipairs` | 三张表均可命中；`Auxiliary.AddCodeList` 解析到同一 id |
| 单元 2 | 非调用形态签名（字段读写/变参表） | 被标识符规则过滤，不入表 |
| 双跑 | 全池两次 | 逐字节相同 |

无交付产物整件篡改控制；本片是判据级控制。

## 5 本批不表示什么

- **不表示 604 条 `IsAbleToGrave` 记录的终点正确或错误**：冒号/点号等价未判。
- **不表示 2 条 `Stringid` 记录应存在或不应存在**：lib_ref 豁免范围未判。
- **不表示 `lua_std` 的实参语义**：只比终点、实参数目/槽号/种类/字面量。
- **不表示其它义务族有变化**，也不表示全池验收。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_dep --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
