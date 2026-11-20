# 结构载荷 `child_keys` 与 schema 字段集对账（v1，已执行）

2026-11-18。`struct_slot.child_keys` 此前只在切片 S 的 C7 对过 Call/Invoke；全池节点
核验只比 `node_kind` 与位置。本片按 V2 schema 的 `required` 字段集逐 struct 记录对账。

## 1 判据

- 对每种 `node_kind`，取 `script_model/format/schema/atom_effect_v2.schema.json`
  的 `$defs[kind].required`，去掉元数据 `node/span/unexplained/rt_det`；
- 要求该集合 ⊆ `payload.child_keys`；
- `child_keys` 中不得出现 schema 属性集之外的键。

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| struct 记录 | **1,143,778** |
| `child_keys` 缺 required 字段 | **963（0.084%）** |
| 多余键 | **0** |

缺键分布：

| `node_kind` | 行数 | 缺失字段 |
| --- | --- | --- |
| `ForInStep` | **418** | `iter_exprs` |
| `ForNumStep` | **264** | `var`、`start`、`stop` |
| `FuncLit` | **141** | `params` |
| `GotoStep` | **82** | `label` |
| `LabelStep` | **58** | `label` |

其余 1,142,815 行（Invoke/BinOp/Call/LocalAssign/ReturnStep/IfStep/Assign/WhileStep/
RepeatStep）全部包含 required 字段。双跑一致：`summary.json` SHA-256
`5fb4117b3f5a1971f75e9819d837b3407fc307839f416f095035d55ea17f285f`。

## 3 这意味着什么（不代选）

两种解释，需裁定：

1. **记录不完整**：`child_keys` 应列出 schema 的全部非元数据字段，生产端在
   `ForInStep`/`ForNumStep`/`FuncLit`/`GotoStep`/`LabelStep` 上漏列，963 条结构原子
   不能完整表达子节点引用。
2. **`child_keys` 语义需收窄**：若合同只要求列「块/语句子节点」，循环的
   `var/start/stop`、`iter_exprs`、函数的 `params`、跳转的 `label` 可不在其中；但这
   需要改写 schema/合同措辞，并说明这些字段在别处如何表达。

现有节点对应套件只核位置与 `node_kind`，所以该差异此前不可见。

## 4 方案与影响（供裁定；不代选）

| 方案 | 动作 | 影响 |
| --- | --- | --- |
| A 修生产 | 在 struct 载荷构造中补齐 5 类节点的 `child_keys` | 需解冻 `script_model/wire/` 并重生成 full10；963 行变化 |
| B 收窄合同 | 明确 `child_keys` 只列某类子节点，并改 schema/合同措辞 | 需合同修订；963 行按新口径重判 |
| C 保留 | 不改 | 963 行维持缺键，作为已知未完成 |

## 5 控制

单元测试 1 项（`tests/test_struct_child_keys_audit.py`）：ForNumStep 缺
`var/start/stop` 命中；Call 全符；多余键 `foo` 命中。

## 6 本批不表示什么

- **不表示这 963 行之外的结构正确**：只核 `child_keys` 字段集。
- **不表示节点内容/位置错误**：位置与 `node_kind` 由节点对应套件核。
- **不表示已选 A/B/C**。
- **不表示全池验收**。

## 7 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.struct_child_keys_audit --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
