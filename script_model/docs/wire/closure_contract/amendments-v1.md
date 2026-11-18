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

## 2026-11-18 — `criteria-v4` → `criteria-v5`（A-3 形参 ABI）

- 授权：`delegated-rulings-v1.md` §1 A-3 行（合同补 ABI 参数类型，逐角色附语料证据）。
- 改动：`identity_rules_v2` 的 `IR-PARAM-SELF` 增 `param_kinds: {"c":"Card"}`
  （仅首参）；`IR-PARAM-HANDLER` 增
  `param_kinds: {"e":"Effect","tp":"Player","eg":"Group","ep":"Player","ev":"Event","re":"Effect","r":"Event","rp":"Player","chk":"Int"}`。
- 修正：`ep`（事件玩家）在合同与生产/独立核验中统一为 `Player`；旧表误写 `Event`。
- 同步：`manifest.json` pin；`slice_stage/records_attr.py`、
  `slice_stage/correspondence_identity_kind.py` 据此判定 `recv_kind`；
  `verify_closure_expect.ROLE_PARAM_KINDS` 同值。
- 旧产物：`criteria-v4` 的 full12 及此前交付保持原样；full13 起为 `criteria-v5`。
- 回滚：把 `criteria.json` 恢复为 v4 内容并重算 pin；full13 作废，重新生成 full14。

## 2026-11-18 — `primitives-v2` → `primitives-v3`（Q10 终点表）

- 授权：`delegated-rulings-v1.md` §1 Q10 行（O-DEP 终点表扩到全池方法，与
  Q-CONTRACT-DOMAIN 共用同一码册）。
- 改动：`engine_endpoints` 增 `PC-DUEL-GMATCHINGGROUP`
  （`Duel.GetMatchingGroup(f,p,l1,l2,extra)`，`kind=engine_read`，
  `return_roles=Group`）；full12 的 6,208 条 `endpoint_not_in_contract` 全部是它。
- 同步：`manifest.json` pin；生产 `closure_deps.bind` 与独立
  `records_alias.primitive_returns` 均从合同读表，无额外硬编码。
- 旧产物：`primitives-v2` 的 full12 及此前交付保持原样；full14 起为 `primitives-v3`。
- 回滚：把 `primitive_contract.json` 恢复为 v2 内容并重算 pin；full14 作废，
  重新生成后续交付。
