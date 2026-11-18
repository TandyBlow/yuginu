# 裁定执行记录（v1，2026-11-18）

用户在本轮明确回答：**“全部执行（含冻结区）”**——授权按各裁定文档中与总目标相容的
方案执行，包括解除 `script_model/wire/` 与 `closure_contract/` 的修改冻结、重生成交付、
重跑全部核验。本文件记录执行顺序与已落地项；不表示项目完成。

## 1 授权范围（逐字）

- 用户回答一：“全处理”
- 用户回答二（授权范围）：“全部执行（含冻结区）”

因此：
- `script_model/wire/` 既有 10+ 文件改动**追认**，并允许继续修改。
- `closure_contract/` 可按裁定方案修订（字段、原语、码册、动作表、ABI）。
- 允许重生成全池交付与逐实例账本相关产物；旧产物保留版本号，不覆盖证据。
- 每个可独立验证的改动立即验证并提交；推送仍按原分支规则。

## 2 执行顺序

1. **A-1 绑定**：生产绑定改为词法可见的最近创建（含嵌套块与 `Clone`）；重跑本套件。
2. **未记录位点**：`SetReset` 减法/嵌套、动态次数、未解析 handler（生产构造器修复）。
3. **Q-§7**：公共库返回效果（`origin: library_return`、库内创建点）。
4. **Q-CONTRACT-DOMAIN / Q10**：合同外方法载荷与终点表扩展。
5. **Q7 / Q8**：码册与动作原子表扩展。
6. **A-3**：参数/返回 ABI 种类，消解 `receiver_grounded_only`。
7. **O-FIDELITY**：脚本级记录形态。
8. **Q1–Q5**：数值拼写、子集外语句、顶层语句、括号、合同修订总开关。
9. **重生成 full10 + 全套件 + 逐脚本验收 + 人工抽审准备**。

## 3 已落地（本轮）

### A-1 绑定作用域（第一项）

- `script_model/wire/closure_declarations.py`：`decl_slot.effect_binding` 改用
  `closure_scope.creation_ptr(path, ptr, var)`（词法可见、最近创建、支持嵌套块与 `Clone`）。
- `script_model/wire/closure_identity.py`：`IR-LOCAL-CREATE` 的 `chain[0]` 同样改用
  `closure_scope.creation_ptr`，不再先取顶层 `closure_v2.creation_ptr`。
- 验证：
  - `script_model/wire/tests/` **741 passed / 105 skipped / 175 subtests**（1m43s）。
  - 已知三例重生成后绑定正确：`c12181376` while 体内绑定到 while 内 `local e1`；
    `c10060427` 绑定到行 24 的 `local e3`；`c11136371.plop` 绑定到循环内创建点。
  - 三卡 smoke 交付：624 条记录，0 崩溃。
- 尚未：全池重生成与全套件重跑（下一步）。

## 4 不表示什么

- **不表示 A-1 已全池生效**：需 full10 重生成后重跑套件确认 467 条冲突归零。
- **不表示其余裁定已执行**：第 2–8 项尚未落地。
- **不表示项目完成或验收通过**。
- **不表示旧产物作废**：full9 证据保留；full10 另立目录。

**本文件是执行记录，不构成新的条款或验收结论。**
