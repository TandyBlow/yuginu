# 角色族公共库 handler 核验扩展（v1，已执行）

2026-11-18，第 5 步「按缺口族扩展」的补充段。`second-impl-roles-content-v1.md` 把
`handler_function` 的未判面留在「外部/局部/内联」1,892 条；本片把其中**公共库函数**一条
判掉，不改原报告的数字（原报告是那次运行的证据）。

## 1 判据 R2L（公共库 handler）

独立事实**取自公共库源码本身**（不读交付、不读生产代码）：

| 事实 | 来源 |
| --- | --- |
| 表与别名声明 | `script/utility.lua:1-2`：`Auxiliary={}`、`aux=Auxiliary` |
| 库脚本集合 | `script/utility.lua`、`script/procedure.lua`、`script/constant.lua` |
| 顶层函数形参 | 独立解析器读 `function A.f(...)`／`local function f(...)` |

判定：实参文本形如 `<recv>.<name>` 时，按别名解析出 `resolved`；若 `resolved` 是某公共库
声明的表，则期望 `definition.function == '<resolved>.<name>'`、`definition.path ==` 该库路径、
`definition.script_sha256 ==` 自算库 sha、`params ==` 库源码声明形参。

| 级 | 失败出口 |
| --- | --- |
| R2L 名字 | `C13_definition_name` |
| R2L 路径 | `C13_definition_path` |
| R2L 摘要 | `C13_definition_sha` |
| R2L 形参 | `C13_params` |
| 库中查不到该函数 | `handler_library_absent`（**未判**，不是失败） |
| 别名/表不可解析 | `handler_external`（**未判**） |

单元控制（`tests/test_correspondence_roles.py`，4 项）：干净用例 proven；错形参→`C13_params`；
错路径→`C13_definition_path`；库中无此函数→`handler_library_absent`＋未判。
**没有**做交付产物的整件篡改控制；这 4 项只是判据级控制。

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 记录 | **65,199** |
| handler：本脚本函数 | 60,089（全部 proven） |
| handler：公共库函数（本片新增） | **1,890**（全部 proven） |
| handler：其余外部/参数型 | **2**（未判） |
| value proven | 3,218 |
| `content_proven` | **65,197**（原 63,307，+1,890） |
| `content_unjudged` | **2**（原 1,892，−1,890） |
| `content_failed` | **0** |
| 各 `C13_*` 冲突 | 全 0 |
| 公共库函数名 | 68 个，全部为 `function Auxiliary.X(...)` 声明；库 sha 与记录一致 |
| 运行时长 | 63 秒 |
| 双跑一致 | `summary.json` SHA-256 `aef1eed31cec6174c24f08087168df11aee9c23ff7281ed64327d0ada0f18e11`（两次全池逐字节相同） |

**剩余 2 条未判的成因（人工核对源码）**：

| 脚本与位置 | 源码事实 |
| --- | --- |
| `script/utility.lua` `Auxiliary.AddBanishRedirect` 体 | `condition` 是形参（第 1883 行）；仅当 `type(condition)~="function"` 时回落到 `Auxiliary.BanishRedirectCondition`（1884–1885），随后 `SetCondition(condition)`（1891） |
| `script/utility.lua` `Auxiliary.EnableChangeCode` 体 | `condition` 是形参（第 433 行）；仅当 `condition==nil` 时回落到 `Auxiliary.TRUE`（437），随后 `SetCondition(condition)`（443） |

两处的实际处理函数取决于调用方实参，源码本身不能确定为某一个函数；记录里写的是回落目标，
**不能判为 proven**，如实留未判。

## 3 本批不表示什么

- **不表示 2 条参数型 handler 正确**：其值由调用方决定，本片未做跨过程数据流。
- **不表示运行时语义**：handler 是否被引擎调用不在本片。
- **不表示 `value_expression`／`body_domain_id` 有变化**：本片只动 handler 的公共库分支。
- **不表示 3,521 条 `same_ptr` 实例已覆盖**，也不表示原报告 63,307/1,892 被改写。
- **不表示其它义务族有变化**：`O-IDENT`、`O-REG`、`O-TRIGGER`、`O-ACTION` 不在本片。
- **不表示全池验收**。

## 4 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_roles \
    --out .git/pi-semantic-goal/runs/<run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
