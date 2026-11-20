# 结构载荷 `op` 全池对账（v1，已执行）

2026-11-18。节点对应套件只比位置与 `node_kind`；`struct_slot.op` 此前未在全池核对。
本片逐 BinOp 记录比 `payload.op` 与独立映射的源码运算符。

## 1 判据

对每条 `node_kind=BinOp` 的 `struct_slot`：`payload.op` == 独立映射在该指针记下的
源码运算符（`+`/`-`/`*`/`/`/`%`/`^`/`..`/比较/逻辑等）。

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| BinOp 记录 | **227,795** |
| `op` 不符 | **0** |
| 源码指针未命中 | **0** |
| 双跑一致 | `summary.json` SHA-256 `f5992324251e54dc5497f7d9f20b7eacd1ae0d5974a2bd08247851609b0b4007` |

## 3 控制

单元测试 2 项（`tests/test_struct_binop_op.py`）：映射节点记录 `op`；匹配与错配各命中。

无交付产物整件篡改控制；这是判据级控制。

## 4 本批不表示什么

- **不表示 BinOp 的操作数/求值顺序正确**：只比运算符。
- **不表示其它 node_kind 的 `op` 字段正确**：非 BinOp 行按合同应为空；未在本片。
- **不表示结构载荷其它字段正确**：`child_keys` 另有片（963 行缺 schema 字段）。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.struct_binop_op --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
