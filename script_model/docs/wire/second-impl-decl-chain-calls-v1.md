# O-DECL-ATTR 链式收尾调用纳入判据（v1，已执行）

2026-11-18。`O-DECL-ATTR` 有 4 条记录位于链式收尾调用
`aux.AddContactFusionProcedure(...):SetValue(...)`；此前因接收者不是名字被记
`decl_shape_out` 跳过。本片只放开该形态并把可判部分判掉，不改绑定语义。

## 1 判据调整

`correspondence_decl` 的形态闸：`invoke` 一律纳入（接收者可以是调用链）；`field_call`
仍要求接收者是名字（点号调用）。链式调用的 `effect_binding` 按记录值判定：若为 null，
`binding_null` 记未判；实参仍按 E4 判。

## 2 实测结果（`[本轮实测]`）

| 项 | 判前 | 判后 |
| --- | --- | --- |
| `decl_records` | 226,639 | **226,643** |
| `decl_shape_out` | 4 | **0** |
| `arg_proven` | 226,639 | **226,643** |
| `binding_null` | 31,551 | **31,555** |
| `binding_ambiguous` | 422 | 422 |
| `C10_binding_mismatch` | 228 | 228 |
| `content_proven` | 194,438 | 194,438 |
| `content_unjudged` | 31,973 | **31,977** |
| `content_failed` | 228 | 228 |

4 条记录的实参全部 proven；绑定为 null 未判，与其余 31,551 条同口径。

**与字段类型统计对齐**：`attribution-payload-types-v1.json` 记录的
`decl_slot.effect_binding=None` 为 **31,555**；此前 decl 内容核验报 31,551，
差 4 正是这 4 条被形态闸跳过的记录。判后两者相等。

双跑一致：`summary.json` SHA-256
`53883db2dfc1ddf4496c48f25d42334ae4aec87d24a13e88f0ff6c115ca65c7f`。

## 3 控制

| 编号 | 构造 | 结果 |
| --- | --- | --- |
| 单元 1 | 点号调用 `e1.SetCode(...)`，实参与绑定齐全 | `content_proven` |
| 单元 2 | 链式调用 `aux.X(c):SetValue(1)`，绑定 null | `arg_proven` 1、`binding_null` 1、`content_unjudged` 1 |

无交付产物整件篡改控制；本片是判据级控制。

## 4 本批不表示什么

- **不表示 31,555 条 `binding_null` 的绑定语义正确**：仍按未判计，`A-1` 未决。
- **不表示 228 条 `C10_binding_mismatch` 已修**：原样保留。
- **不表示链式接收者的运行时身份**：只判实参与记录形态。
- **不表示其它义务族有变化**，也不表示全池验收。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_decl --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
