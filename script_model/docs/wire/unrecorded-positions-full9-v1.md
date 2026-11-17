# 剩余未记录源码位点归因（full9，v1，已执行）

2026-11-18。对 full9 交付重跑 `coverage_attribution`（1 分 14 秒），把剩余未记录位点
按「账本欠而交付缺记录」与「源码语义不在账本」两类分开。**只归因，不修生产/账本，不代选。**

## 1 实测（`[本轮实测]`）

证据：`unrecorded-positions-full9-v1.json`（SHA-256
`7e05b2b507b1bbbc7515426287db2f71f768539c54678fba7c20e021889de7aa`）。

| 族 | 未记录位点 | 分类 |
| --- | --- | --- |
| `O-DURATION` | **120** 位点 / 127 调用 | 127 调用均为账本 gap、交付无记录 |
| `O-LIMIT` | **1** | 账本 gap、交付无记录 |
| `O-OPERATION` | **1** | 账本 gap、交付无记录 |
| `O-IDENT` | **80** 位点 / 81 调用 | 81 调用均**不在账本**（无 `O-IDENT` 义务） |
| `O-REG` | **51** 位点 / 52 调用 | **50 调用不在账本**；**2 调用为账本 gap、交付无记录** |

**逐位置全量核验**（`[本轮实测]`，`unrecorded-positions-verify-v1.json`，SHA-256
`4a0c9c97a9fda51e553c3f2bfe1d52bd4e1bf3945b453a87a1bcd8c0ea554efc`，双跑相同）：
每个未记录位点用独立映射找到具体调用指针，逐调用查账本义务与交付记录。
**无 `obligation_absent`／`record_present` 误分类**；即上文桶计数全部被逐位置核验坐实。

其余大族：`O-DEP` 43,509（均为「另有义务覆盖」或提示，纯读取 0）、
`O-DEP@local_endpoint` 63,720、`O-DEP@non_contract` 47,227、`O-TRIGGER` 30,720
（Q7/Q10 口径，未变）。

## 2 账本欠而交付缺记录（131 调用）

### 2.1 `O-DURATION` 120 位点 / 127 调用：全部为 `SetReset`

| 桶（语句形态｜实参形态） | 数 | 样例 |
| --- | --- | --- |
| `if`｜name | 75 | `script/c11136371.lua` `plop` 嵌套 `SetReset(RESET_EVENT+…)` |
| `call_stmt`｜binop | 33 | `script/c12975671.lua` `sprop`：`SetReset(RESET_EVENT+RESETS_STANDARD-RESET_TOFIELD)` |
| `for_in`｜name | 4 | `script/c10732060.lua` `lvop` |
| `if`｜number / field / binop | 5 | — |
| `while`｜name / invoke | 2 | — |
| `call_stmt`｜name | 1 | `script/utility.lua` `Auxiliary.BecomeOriginalCode` |

人工核对两例：`c12975671.sprop` 的 `body/5/expr` 账本含 `O-DURATION gap`，交付无
`O-DURATION` 记录（有 `O-DECL-ATTR`/`O-DEP`/`O-IDENT`/`O-REPR-STRUCT`）；
`c11136371.plop` 的嵌套 `body/4/branches/0/body/body/1/body/body/5/expr` 同样有 gap、
无记录；同函数的顶层 `body/9/expr` 有记录。

**可复现的形态**：顶层 `SetReset` 的掩码含减法（`…-RESET_TOFIELD`）时，生产端
`_const_chain` 只沿 `+` 分解，掩码项为空 → 不产记录；嵌套分支/循环中的 `SetReset`
也未产记录。二者都是生产能力边界，不是账本缺义务。

### 2.2 `O-LIMIT` 1：动态次数

`script/c95973569.lua` `s.matchk`：`ef:SetCountLimit(ct)`，`ct` 是局部变量；
账本有 `O-LIMIT gap`，交付无记录（生产只接受字面量次数）。

### 2.3 `O-OPERATION` 1：处理函数未解析

`script/c12800564.lua` `s.tpop` 嵌套 `SetOperation(...)`；账本有 `O-OPERATION gap`，
交付无记录（桶标签 `handler=missing_definition`）。

## 3 源码语义不在账本（131 调用）

| 族 | 构成 | 说明 |
| --- | --- | --- |
| `O-IDENT` 80 位点 / 81 调用 | local 44（创建后未再被使用）、if 28、return 4、while 3、for_in 1，均为 `used_later=no/no_local` | 账本行只有 `O-REG`/`O-REPR-STRUCT`，不要求 `O-IDENT`；生产按「只记被使用的效果」执行 |
| `O-REG` 51 位点 / 52 调用 | call_stmt 44、return 4、for_in 2、if 1；`RegisterEffect(e)` 的 `e` 来自公共库返回 | **50 调用**账本行没有 `O-REG` 义务（Q-§7 公共库返回面）；**2 调用**账本有 `O-REG` gap、交付无记录 |

人工核对：`c1127737.initial_effect` 第 14 条语句的创建行账本为
`O-REG + O-REPR-STRUCT`，无 `O-IDENT`；`c12157563.s.initial_effect` 的
`c:RegisterEffect(e1)`（`e1=aux.AddRitualProcEqual2(...)`）账本只有
`O-IDENT/O-DEP/O-REPR-STRUCT`，无 `O-REG`。

## 4 方案与影响（供裁定；不代选）

| 对象 | 选项 | 影响 |
| --- | --- | --- |
| `O-DURATION` 127 / `O-LIMIT` 1 / `O-OPERATION` 1 / `O-REG` 2（共 **131 调用**） | A 改生产构造器（减法掩码、嵌套绑定、动态次数、handler 解析）；B 改合同允许这些形态；C 保留为已知缺口 | A 需解冻 `script_model/wire/` 并全池重生成；B 需合同修订；C 这 131 调用永久缺口 |
| `O-IDENT` 81 调用 | A 扩账本义务（冻结账本不可改，需另立新账）；B 认「未使用效果不记身份」并写入验收口径；C 保留 | 影响 81 个创建调用；与「完整表示」字面要求有张力 |
| `O-REG` 50 调用 | 与 Q-§7 同一裁定（A 认领库内创建点／B 维持／C 只记依赖） | 50 条注册语义；影响库返回效果的验收口径 |

## 5 本批不表示什么

- **不表示这些位点的语义错误**：只说明「无记录/不在账本」。
- **不表示 `coverage_attribution` 的口径是验收判据**：它是缺口面测量，不是闭合规则。
- **不表示这些位点的修复方案已选**：A/B/C 均需裁定；逐位置核验只确认了「账本欠/不在账本」。
- **不表示账本可以修改**：账本冻结；新增义务需另立账或裁定。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.coverage_attribution \
    script_model/_out/pool_delivery_full9 <out_dir>
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
