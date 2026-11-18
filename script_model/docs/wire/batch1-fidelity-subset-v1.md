# 批次 1：保真子集 Q1–Q3 + 生成链修复（v1，2026-11-18，已执行）

本批按 `delegated-rulings-v1.md` 的 A-1（A）、Q1（A）、Q2（A）、Q3（A）、
O-FIDELITY（A）、新-7（A）、新-5（内联 handler 部分）实施。只改生成链与
独立核验副本；**未改冻结合同、未改冻结账本、未重生成全池交付**。

## 1 变更

| 文件 | 改动 | 对应裁定 |
| --- | --- | --- |
| `wire/closure_declarations.py` | `decl_slot.effect_binding` 改用 `closure_scope.creation_ptr`（最近词法可见创建） | A-1 A |
| `wire/closure_identity.py` | `IR-LOCAL-CREATE` 的 `chain[0]` 改用同一创建点解析 | A-1 A |
| `wire/closure_structure.py` | `SLOT_KEYS` 补 `iter_exprs/var/start/stop/params/label` | 新-7 A |
| `wire/closure_handlers.py` | `Set*` 的 `function(...)` 内联 handler 记为 `value_expression` | 新-5 A（部分） |
| `wire/closure_pool.py`、`wire/closure_pool_deliver.py` | O-FIDELITY 进入构造器分派（不再跳过） | O-FIDELITY A |
| `wire/closure_fidelity_tokens.py` | 十六进制数值按值归一（`0xff0000` = `16711680`） | Q1 A |
| `wire/closure_fidelity_parse.py`、`closure_fidelity_statements.py` | 语句/表达式子集扩：while/repeat/数值 for/do/break/goto/label/local function/function 字面量 | Q2 A |
| `wire/closure_fidelity.py` | `script_layout_full`：顶层非 function 语句按序保留 | Q3 A |
| `wire/closure_fidelity_v2.py` | V2 规范形同步扩展；顶层语句对账；数值归一；原子外括号归一 | Q1–Q4 |
| `wire/closure_fidelity_parse.py` | 原子（Name/ConstRef/字面量）外括号归一；其它括号保留 | Q4 A（修订） |
| `docs/wire/verify_closure_scan*.py`、`verify_closure_fidelity.py` | 独立副本同步扩展（不导入生产） | Q1–Q3、A-4a |
| `docs/wire/verify_closure_expect*.py` | 独立 `creation_ptr_at`：词法可见最近创建（含 Clone/命名空间遮蔽） | A-1 A |
| `wire/tests/test_closure_pool.py` | 预览现含 O-FIDELITY，认领面与交付面相等 | O-FIDELITY A |

## 2 验证（`[本轮实测]`）

| 检查 | 规模 | 结果 |
| --- | --- | --- |
| wire 生产测试 | 全量 | **741 passed / 105 skipped / 175 subtests** |
| docs 独立核验测试 | 全量 | **191 passed** |
| 保真 400 脚本抽样：生产 vs 独立核验 | 400 | 双方 **400/400** 通过；载荷（含两个 inventory SHA）**0 差异** |
| 保真全池通过率 | 13,224 | **13,224 / 13,224**（生产与独立核验双方） |
| `creation_ptr_at` vs `closure_scope.creation_ptr` | 400 脚本 / **20,549** 行 | **0 差异** |
| A-1 定向重生成：绑定可见性 | 8 脚本 / **407** 个 binding+chain[0] | **0 不可见** |
| 新-7 定向：五类节点 `child_keys` | ForIn/ForNum/FuncLit/Goto/Label | 必填键**全部出现**，0 缺 |
| 内联 handler 定向 | `c12800564.s.tpop` | O-OPERATION 产出 `value_expression` |

定向重生成命令：
`python -c "from script_model.wire import closure_pool_deliver as d; d.deliver('<out>', wanted={...8 paths...})"`
（产物为临时目录，核验后删除；未纳入证据。）

## 3 边界

- **未重生成全池交付**：`pool_delivery_full9` 仍是当前交付；本批改动要等统一重生成
  才进入交付，届时所有 SHA 与套件需重跑。
- **未改合同**：`fidelity_report` 载荷形态未变（`correspondences` 仍只计函数体语句，
  顶层语句只参与相等断言，不进入哈希）；Q1–Q3 只改判据与解析子集。
- **不重开 `a2-*` 映射子稿**：扩展的是保真解析器，不是 `a2-r1` 的对应规则。
- **0 差异不等于全池正确**：抽样与定向核验只覆盖列出的规模；全池逐脚本结论以
  重生成后的套件为准。
- **新-5 只做了内联 handler 一项**；减法掩码、动态次数、2 条注册仍未修（下一批）。
- **下一批顺序**：合同修订（`duration_slot.mask_removed`、`limit_slot.count_expr`、
  `effect_binding` 可 null、`recv_kind` 补 `Param/Event`）→ 减法掩码/动态次数生产修复
  → Q-§7 库内创建点 → Q10/Q7/Q8/Q-CONTRACT-DOMAIN 码册 → full11 重生成 + 全套件 + 验收。

## 4 全池保真实测（`[本轮实测]`）

- 命令：逐脚本调用 `closure_fidelity_v2.report`（13,224 个脚本）。
- 首测：**13,214 通过 / 10 未通过**。10 个失败定位为两类：
  - 5 个：Lua 侧保留原子（ConstRef）外括号，V2 侧不保存 → 按 Q4 归一（原子外括号不参与比较）；
  - 5 个：块内 `function aux.xxx(...)` 语句与 V2 `LocalFuncDef` 形态不一致 → 两侧统一为
    `['function', name, params, varargs, body]`。
- 修复后复测：10/10 通过；生产与独立核验副本逐字节相同。
- **全池生产↔独立核验双向对账**：13,224 个脚本，生产 13,224/13,224 通过，
  独立核验 13,224/13,224 通过，**载荷 0 差异、0 异常**（含两个 inventory SHA、
  `correspondences`、`mismatches`）。

## 5 复现

```
python -m pytest script_model/wire/tests -q
python -m pytest script_model/docs/wire/tests -q
PYTHONPATH=script_model/docs/wire python - <<'PY'
# 生产 vs 独立核验逐脚本比较（抽样）
PY
```

**本文件不构成条款、不构成实施授权；不表示全池验收或项目完成。**
