# 独立第二实现 · 切片 v18：别名与接收者身份（IR-ALIAS / IR-LOCAL-QUERY / IR-CHAIN-RECV / IR-LIB-NS / IR-LIB-TABLE）

v14 把身份记录里的 `IR-LOCAL-CREATE`、`IR-PARAM-SELF`、`IR-PARAM-HANDLER` 判了，其余
规则只到「链可定位」。这一片把这五类补上。

## 1. 判据

| rule_id | 记录声称 | 源码里核对什么 |
| --- | --- | --- |
| `IR-ALIAS`（`Param`） | 接收者是个参数 | 使用点的接收者名字必须是本函数**参数或先绑定的局部名**；都不是就报 `receiver_unbound` |
| `IR-LOCAL-QUERY`（`Group`） | 局部名来自一次返回 Group 的查询 | 链头（绑定右值）的被调终点，在合同里写明的 `return_roles` 是否含声明的种类；合同没写的终点记 `endpoint_not_in_contract` |
| `IR-CHAIN-RECV`（`Card`） | 接收者是链式调用的结果 | 链头表达式的被调终点，合同返回角色是否为 `Card` |
| `IR-LIB-NS`（`Auxiliary`/`EngineNS`） | 接收者是库/引擎命名空间 | 被调名的基础名是否是该类别下的库名（`Auxiliary`/`aux`；`Duel`/`Effect`/`Card`/`Group`；裸全局函数算 `EngineNS`），且**未被本函数参数/局部遮蔽** |
| `IR-LIB-TABLE`（`Table`） | 接收者是库表 | 同上，接受 `bit`/`table`/`string`/`math`，被遮蔽就报 `receiver_kind_differs` |

合同只读 `primitive_contract.json`（返回角色与签名）；记录词 ↔ 源码名的对照表写在代码里，
并在本条报告中列出，属于「解释记录词汇」，不是从生产答案反推期望。

## 2. 实测（校准集 319 脚本）

| 项目 | 改前 | 改后 |
| --- | --- | --- |
| 判为一致 | 76,220 | **77,686** |
| 如实未判 | 1,645 | **179** |
| 有差异 | 5 | 5 |
| `O-IDENT` 一致 | 10,107 | **11,573** |

未判的 179 条构成：154 条 `endpoint_not_in_contract`（绑定右值或链头的终点不在合同 35 条
条目里，属 Q10 边界）、25 条 `rule_unchecked`（接收者不是名字、链头不是函数、接收者种类不在
对照表内）。**没有一条 `recv_kind_differs`**，即没有发现记录声称的种类与源码证据矛盾。

有差异的 5 条仍是结构切片的旧账（2 条种类不同、2 条路径不可比、1 条顶层序号越界），
全部由 `utility.lua` 的 `GCheckAdditional` 分类错位与 `/stop` 段未建模解释。

## 3. 过程中修正的判据错误

`IR-LIB-NS` 起初被我理解成「接收者必须是裸全局函数」，于是 197 条 `Auxiliary.X()` 全部被判
`receiver_kind_differs`。源码里 `Auxiliary.X()` 的接收者就是库命名空间 `Auxiliary`，记录
没有说错——错的是我的对照表。修正后按类别比对基础名，差异归零。

## 4. 未覆盖 / 未获接受

- 154 条 `endpoint_not_in_contract` 未判：需要 Q10 裁定「合同外终点算不算可判」；
- `IR-PARAM-HANDLER` 里 `recv_kind` 为 `Group` 的 118 条只验了「接收者有依据」，没验种类；
- 本片只在校准集上测；全池测量由 `full-pool-content` 驱动单独出数。
