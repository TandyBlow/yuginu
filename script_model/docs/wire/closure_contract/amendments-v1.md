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

## 2026-11-18 — `criteria-v5` → `criteria-v6`（Q7 触发码册）

- 授权：`delegated-rulings-v1.md` §1 Q7 行（触发码册扩到全池不同 `(type,code)` 对）。
- 改动：`code_roster` 由 7 条扩到 **689** 条；来源是冻结总账里 O-TRIGGER 开放实例
  经生产 `code_slot` 在「全部码可认」临时表下枚举出的实际 `(effect_type, code)` 对。
- 分类：按常量前缀/模式表逐条赋值（`EVENT_*`→event_trigger；
  `CANNOT/DISABLE/LOCK/LIMIT`→rule_restriction；`PROC/GRANT/QP_ACT/ADD_EXTRA`→rule_grant；
  `UPDATE/SET/CHANGE/ADD/REMOVE/INDESTRUCTABLE/IMMUNE/REDIRECT` 等→rule_modifier；
  其余→passive_property）。分布 330/162/98/92/7。**分类是规则生成，不是逐条人工复核**；
  `records_trigger` 只核对 `code`/`effect_type`，不核对 `code_class`；人工抽审仍须覆盖。
- 核验器修正：`records_trigger` 的 `SetType` 收集窗口改为「绑定后到下一次同名绑定前」，
  允许 `SetType` 写在 `SetCode` 之后（冻结语料实测 5 例）。
- 旧产物：`criteria-v5` 的 full12 及此前交付保持原样；full14 起为 `criteria-v6`。
- 回滚：把 `criteria.json` 恢复为 v5 内容并重算 pin；full14 作废。

## 2026-11-18 — `primitives-v3` → `primitives-v4`（Q8 动作表）

- 授权：`delegated-rulings-v1.md` §1 Q8 行（动作原子表扩到合同外 `Duel.*` 动作，
  保留 `action_ref` 承载）。
- 改动：`engine_endpoints` 增 58 个 `Duel.*` 动作，`kind=engine_action`（非 wired，
  走 `action_ref`）；覆盖 full12 的 9,976 条 O-ACTION 开放实例。
- 生成：从冻结总账 O-ACTION 开放实例枚举出未入合同的 `Duel` 方法（58 个）；
  每个条目的 `sig`/`rw`/`basis` 记录方法与实例数。
- 旧产物：`primitives-v3` 及此前交付保持原样；full14 起为 `primitives-v4`。
- 回滚：把 `primitive_contract.json` 恢复为 v3 内容并重算 pin；full14 作废。

## 2026-11-19 — `fields-v5` → `fields-v6`（Q-CONTRACT-DOMAIN）

- 授权：`delegated-rulings-v1.md` §1 Q-CONTRACT-DOMAIN A（新增 `domain_call_slot`
  载荷+终点码册）。
- 改动：`payload_types.domain_call_slot`：
  `{endpoint: str, call_ptr: str, receiver: {kind: str, ptr: str|null},
  args: array<{slot: int, value_kind: enum{lit|const_ref|name|expr},
  literal: str|int|float|bool|null, ptr: str|null}>, order: int}`。
- 生产：`closure_run._dispatch` 对没有义务记录、指针本身是 `Invoke`/`Call` 的开放实例，
  用 `closure_domain` 产 `domain_call_slot`；id 仍为该实例 id。
- 独立：`slice_stage/records_domain.py` 逐条核对终点、接收者和实参；`full_pool_content`
  按表示 kind 分派。
- 旧产物：`fields-v5` 的 full14 及此前交付保持原样；full15 起为 `fields-v6`。
- 回滚：把 `field_contract.json` 恢复为 v5 内容并重算 pin；full15 作废。
