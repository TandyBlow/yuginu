# A-3 形参 ABI 接地（v1，2026-11-18）

按 `delegated-rulings-v1.md` A-3 A 实施：合同补形参种类表，核验器据此判定
`IR-PARAM-SELF` / `IR-PARAM-HANDLER` 的 `recv_kind`。**全池效果未实测前不写最终数**。

## 1 合同（`criteria-v4` → `criteria-v5`）

`identity_rules_v2` 增加机器可读的 `param_kinds`：

| 规则 | 形参 → 种类 |
| --- | --- |
| `IR-PARAM-SELF` | `c` → `Card`（仅函数首参，position 0） |
| `IR-PARAM-HANDLER` | `e`→Effect、`tp`→Player、`eg`→Group、`ep`→Player、`ev`→Event、`re`→Effect、`r`→Event、`rp`→Player、`chk`→Int |

`ep`（事件玩家）旧表误写 `Event`，已统一为 `Player`；生产
`closure_identity.ROLE_PARAM_KINDS` 与独立 `verify_closure_expect.ROLE_PARAM_KINDS` 同值。

## 2 核验器

- `slice_stage/records_attr.check_ident`：形参在 `param_kinds` 中时，
  `recv_kind` 相符 → `agrees`（`grounding=contract_abi`）；不符 → `recv_kind_differs`；
  未登记形参仍 `receiver_grounded_only`。`IR-PARAM-SELF` 额外要求是首参。
- `slice_stage/correspondence_identity_kind`：同一规则，`kind_proven` / `C21_kind`。

## 3 定向实测（`[本轮实测]`）

113 卡定向交付（`_tmp_deliv130q10`，25,712 条记录）：

| 项 | 修前 | 修后 |
| --- | --- | --- |
| `receiver_grounded_only` | 1,021 | **0** |
| `endpoint_not_in_contract` | 72 | 72（Q10 另修） |
| `full_pool_content` differs | 0 | 0 |

逐实例账本（113 卡裁剪账本）：`record_exact` 25,712 / `record_same_ptr` 4,800 /
`no_record` 0；acceptance **113/113 `accepted_clean`**。

## 4 未完成

- full14 全池 acceptance 才给全池数；full12 的 88,427 条是目标面，不是已减数。
- `rule_unchecked` 57（`receiver_not_a_name`）仍不判。
- `record_same_ptr` 396,957（Q-CONTRACT-DOMAIN）不在本批。
- 26,475 条人工抽审未做。

**本文件不构成完成声明。**
