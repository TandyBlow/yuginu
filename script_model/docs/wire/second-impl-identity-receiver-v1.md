# 全池 O-IDENT 接收者形态核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第十二段。判 `rule_id` 的**语法主张**
是否与源码接收者形态相符；不判 `recv_kind` 的运行时对象种类。

## 1 范围

| 项 | 值 |
| --- | --- |
| `O-IDENT` 有记录（`record_exact`） | **361,517** |

## 2 判据（规则名 → 源码形态）

| rule_id | 期望的源码形态 | 失败出口 |
| --- | --- | --- |
| `IR-PARAM-SELF`／`IR-PARAM-HANDLER`／`IR-ALIAS` | 接收者是**本函数形参**（名字） | `C20_receiver_form`（不是名字接收者）／`C20_receiver_param`（不是形参） |
| `IR-LOCAL-CREATE`／`IR-LOCAL-QUERY` | 接收者在调用点有**可见局部绑定** | `C20_receiver_form`／`C20_receiver_local`（无可见局部）；歧义记 `receiver_ambiguous`（未判） |
| `IR-CHAIN-RECV` | 接收者是**调用/方法调用的结果** | `C20_receiver_form` |
| `IR-LIB-NS` | 裸名调用（`getmetatable`/`ipairs`）或**命名空间点号调用**（`Auxiliary.X`） | `C20_receiver_form` |
| `IR-LIB-TABLE` | 接收者是名字且**不是形参/局部**（库表） | `C20_receiver_form`；局部/歧义接收者记 `lib_local_receiver`／`receiver_ambiguous`（未判） |

**未判**：`recv_kind`（Card/Effect/Group/Table/EngineNS 等运行时种类）、规则在合同中的含义、
跨脚本解析。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 判定记录 | **361,517** |
| `receiver_proven` | **360,943** |
| `receiver_ambiguous`（未判） | **574** |
| `C20_*` 冲突 | **全 0** |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `f8958967586700cc5f7e4d42b4948bc5eeb42a359a1286af1997fa1b06547051` |
| 运行时长 | 约 2 分 39 秒 |

**规则形态修正披露**：首轮把 `IR-ALIAS` 限定为冒号调用、`IR-LIB-NS` 限定为裸调用，得 223 条
误报；源码里 `c.mat_filter(...)`（参数上的点号调用）与 `Auxiliary.X(...)`（命名空间点号调用）
都存在。修正依据是规则名指向的是**接收者**而不是调用语法，不是为了让数字归零；修正后
0 冲突，样本路径保留。

## 4 O-IDENT 现有覆盖拼图

| 判据 | 覆盖 | 结果 |
| --- | --- | --- |
| 本地规则语义（CREATE/QUERY） | 242,349 | 241,519 proven / 239 冲突 / 591 未判 |
| 链结构（全部规则） | 361,517 | 全部通过；35 条链尾例外观测 |
| 接收者语法形态（全部规则） | 361,517 | 360,943 proven / 574 未判 / 0 冲突 |
| `recv_kind` 运行时种类 | — | **未判** |

## 5 本批不表示什么

- **不表示 `recv_kind` 正确**：Card/Effect/Group/Table/EngineNS 的运行时判定未做。
- **不表示规则含义正确**：只判了规则名的语法主张。
- **不表示 574 条歧义接收者正确**：未判。
- **不表示 239 条链头冲突已修**（见 `ruling-binding-scope-defect-v1.md`）。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_identity_receiver \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（99 项，含本片 10 项）。

**本文件不构成条款、不构成实施授权，也不构成对 A-3 或任何规则的代选。**
