# 全池结构载荷 `name` 对账（v1，已执行）

2026-11-18。`struct_slot` 的 `name` 字段此前只在切片 S 的 C7 对过；全池节点核验只比
`node_kind` 与位置。本片把 `name` 对账扩到全池 Call/Invoke 行，并确认
`literal`/`const_ref`/`op` 在这两类行上为空。

## 1 判据

| 项 | 判据 | 失败出口 |
| --- | --- | --- |
| Invoke | `payload.name` == 账本行 `callee.method` | `name_mismatch` |
| Call | `payload.name` == 账本行 `callee.name` | `name_mismatch` |
| 其它字段 | Invoke/Call 行 `literal`、`const_ref`、`op` 均为 null | `nonnull_*` |

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| Call/Invoke 结构行 | **663,743** |
| `name` 不符 | **0** |
| `literal`/`const_ref`/`op` 非空 | **0／0／0** |
| 双跑一致 | `summary.json` SHA-256 `bd530abce65e1b670c7a852678a6703e8e59e3bbbe3b824d49f74c2ea9a92751` |

## 3 控制

单元测试 2 项（`tests/test_struct_call_names.py`）：Invoke/Call 各一，全符；错 name
与错 literal 各命中出口。

无交付产物整件篡改控制；这是判据级控制。

## 4 本批不表示什么

- **不表示结构载荷的其它字段正确**：`child_keys`/`node_kind`/位置由节点对应套件核；
  `op` 仅确认 Call/Invoke 行为空，BinOp 的 `op` 未在本片。
- **不表示调用内容正确**：只比被调名。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.struct_call_names --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
