# 独立第二实现 · 切片 v13：记录内容（O-REPR-STRUCT 的节点种类与常量）

v12 验的是「记录落得到源码位置」。这一层再进一步：验**记录说的内容**与源码是不是
同一件事——同一位置、同一语法种类、同一个常量/名字/字面量/运算符。

## 1. 判据（记录字段 + 独立解析，两边都比）

`O-REPR-STRUCT` 记录的 payload 形如
`{"node_kind": "Invoke", "child_keys": [...], "const_ref": null, "name": "SetCode", "literal": null, "op": null}`。
本片逐条核对：

| 记录字段 | 与什么比 |
| --- | --- |
| `node_kind` | 独立 AST 同一位置的节点种类（映射到 V2 名称后比较） |
| `name` | 独立节点的名字；`Invoke` 节点用方法名比 |
| `const_ref` | 同上（常量引用也是一种名字） |
| `literal` | 独立节点的字面量值 |
| `op` | 独立节点的运算符 |

位置是 V2 风格深路径（如 `/functions/s.op/body/body/0/values/0/lhs/lhs`）。独立侧用
一张**显式键名对照表**在同一条路径上走：`values→values/exprs`、`targets→names/targets`、
`iter_exprs→exprs/iter`、`entries→fields`、`expr→expr/inner`；V2 的 Block 包装
（`body/body/N`）在独立侧不需要，第二个 `body` 段做恒等。走不通就记
`path_not_comparable`，**不猜**。

## 2. 实测结果（校准集 319 脚本，43,244 条 O-REPR-STRUCT 记录）

| 状态 | 数量 |
| --- | --- |
| 完全一致（种类 + 常量/名字/字面量/运算符） | **43,239（99.99%）** |
| 种类不同 | 2 |
| 路径不可比 | 2 |
| 顶层序号越界 | 1 |

5 条非一致**全部**追溯到同一处已知分类差异：`script/utility.lua` 的
`Auxiliary.GCheckAdditional=function(...)`——生产把它留在 `top_body`（第 7 位），
独立侧把它算作函数定义。该处之后的顶层语句序号因此整体错位一位，产生 2 条种类不同
和 1 条越界；另 2 条路径不可比中，1 条是 `goto` 的 `/stop` 段（独立 AST 未建模该段），
1 条落在错位后的嵌套路径上。

**没有一条差异是「记录声称 A、源码是 B」的独立错误**：种类与常量全部对得上。

## 3. 负控制（10 例全检出）

| 控制 | 注入 | 期望 | 实际 |
| --- | --- | --- | --- |
| `claim_kind` | 把记录声称的节点种类改成 `InventedStep` | `kind_differs` | 5/5 检出 |
| `change_literal` | 把记录里的常量/名字/字面量改掉（挑本来一致的记录） | `args_differ` | 5/5 检出 |

`change_literal` 起初**假阴性**：控制挑到了 payload 里三个字段全为 null 的记录，改不出
错误。改为「只挑带常量/名字/字面量字段且本来就一致的记录」，并保留
`no_fixture` 分支——没有可注入对象时如实报告，不伪装检出。

## 4. 开发中自暴露并修掉的缺陷

1. **`Invoke` 的名字字段位置不同**：V2 把方法名放在 payload 的 `name`，独立 AST 放在
   `method`；起初拿 `name` 比 `name`，643 条全部误报。
2. **Block 包装**：V2 的 `body/body/N` 在独立侧是「列表再取下标」，起初第二个 `body`
   段直接失败，687 条路径不可比。
3. **循环迭代器键名**：独立 AST 的 `for_in` 把迭代表达式放在 `exprs`，不是 `iter`；
   40 条 `iter_exprs/0` 因此不可比。
4. **单元素列表**：V2 的 `iter_exprs`/`entries` 是列表，独立侧可能存单个节点；补上
   「单节点当一元列表」的处理。

## 5. 未覆盖的边界

- 只覆盖 `O-REPR-STRUCT` 一种义务（43,244 条）；`O-IDENT`、`O-DECL-ATTR`、`O-REG`、
  `O-TRIGGER` 等义务的 payload 语义未验；
- `child_keys` 字段未参与比较（只比种类与常量）；
- `/stop` 这类独立 AST 未建模的路径段记 `path_not_comparable`；
- 同一条语句上多条记录之间的归属关系未验。

## 6. 未获接受的部分

本片证明「43,244 条结构记录里 43,239 条的种类与常量与源码一致，其余 5 条全部由一处
已知分类差异解释」；不证明其他义务记录的内容正确，也不减少任何未认领缺口。
