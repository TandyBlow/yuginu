# 冻结合同修订记录

## 2026-11-18 — `fields-v3` → `fields-v4`（Q-§7 A）

- 授权：用户 2026-11-18 委托裁定（`delegated-rulings-v1.md` §0/§1）。
- 改动：`field_contract.json` 的 `payload_types.lifecycle_record.creation` 增加
  `origin: enum{local_create|library_return}` 与
  `lib_creation_ptr: str|null（<公共库路径>#<创建点 JSON 指针>）`。
- 同步：`manifest.json` 的 `field_contract.json` SHA pin 更新；
  `verify_closure_contract_nested.py` 形状；
  `verify_closure_expect*.py` 独立期望；
  `slice_stage/records_reg.py` 全池 O-REG 复核。
- 旧产物：`fields-v3` 的 full11 及此前交付保持原样，不重写；full12 起为 `fields-v4`。
- 回滚：把 `field_contract.json` 恢复为 `fields-v3` 内容并重算 pin；full12 作废，
  重新生成 full13。旧交付 SHA 不变。

## 2026-11-18 — `fields-v4` → `fields-v5`（Q-§7 B/C/D）

- 授权：用户 2026-11-18 委托裁定（`delegated-rulings-v1.md` §1 追加行）。
- 改动：`payload_types.lifecycle_record`：
  - `registration` 允许 `null`：同一绑定的源码里确实没有 `RegisterEffect`（模板效果、
    未使用分支）；不是「待补注册」。库内注册指针写 `<公共库路径>#<语句指针>`，
    与卡内裸指针区分。
  - `runtime_context` 增 `lib_owner: str|null`（库内装配/注册所用的库局部变量）与
    `grant_refs: array<str>`（`SetLabelObject` 引用该效果的语句指针）。
  - `assembly` 允许公共库语句键（`<公共库路径>#<指针>#O-DECL-ATTR`），用于库函数
    自己装配并注册的效果。
- 同步：`manifest.json` pin；`verify_closure_contract_nested.py` 形状；
  `verify_closure_expect*.py` 独立期望；`slice_stage/records_reg.py` 全池复核。
- 旧产物：`fields-v4` 的 full12 及此前交付保持原样，不重写；full13 起为 `fields-v5`。
- 回滚：把 `field_contract.json` 恢复为 `fields-v4` 内容并重算 pin；full13 作废，
  重新生成 full14；full12 及旧交付 SHA 不变。
