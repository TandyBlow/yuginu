# 人工抽审抽样框（v1，2026-11-19）

本文件只准备**抽样框与审阅说明**；**没有执行任何人工抽审，也没有填写任何判定**。
用户 2026-11-19 已追加裁定「取消人工抽审」；抽样框保留备查，不再作为完成前置。

## 1 抽样方法（确定性、可复算）

- 总体：冻结账本的 2,647,430 个开放实例（与 full16/full17 同一账本）。
- 样本量：`ceil(1% × 2,647,430) = 26,475`。
- 分层：`(obligation, primary_class)`，共 **42** 层。
- 配额：按层比例四舍五入、每层至少 1，再增减到总和 26,475。
- 层内选取：对 `sha256("<path>#<ptr>#<obligation>")` 升序取前 quota 条；无随机数，
  可用同一总体复算出同一清单。
- 清单：`human_audit_sample_v1.jsonl`（10,572,761 bytes，26,475 行），字段：
  `id / path / ptr / obligation / primary_class / generation_verdict /
  generation_reason / hash`。

`generation_verdict` 是机器判定，**不是人工结论**；审阅时不得复制它。

## 2 主要层的配额（节选）

| 层 | 配额 |
| --- | --- |
| O-REPR-STRUCT / noncall_structure | 4,796 |
| O-DEP / identity_unproven | 4,672 |
| O-IDENT / identity_unproven | 4,672 |
| O-REPR-STRUCT / identity_unproven | 4,672 |
| O-DECL-ATTR / identity_unproven | 2,327 |
| O-DEP / interaction_query | 536 |
| O-REPR-STRUCT / interaction_query | 536 |
| O-REG / registration | 388 |
| O-REPR-STRUCT / registration | 388 |
| O-REG / effect_record | 385 |
| O-TRIGGER / identity_unproven | 336 |
| O-OPERATION / identity_unproven | 309 |
| 其余 30 层 | 合计 5,376 |

完整配额可用第 1 节方法复算；层内样本已写入清单。

## 3 人类审阅步骤（每条）

1. 用固定语料 `script.zip`（SHA-256 `daeb8479…4b39ef`）打开 `path`，定位 `ptr`
   指向的函数/语句。
2. 打开被验收交付（full17；在 full17 未收口前可用 full16）的
   `records/<name>.jsonl`，取 `id` 对应记录的载荷。
3. 独立判断：记录的终点/实参/绑定/角色/生命周期是否与源码一致；是否存在漏译、
   错译或凭空增加。**不要参考** `generation_verdict` 下结论。
4. 在审阅表填：`human_verdict`（`agree`/`disagree`/`unjudged`）、`reviewer`、
   `reviewed_at`、`notes`（disagree 必须写源码行与理由）。
5. 只有带审阅人签字/账号与日期的行才计入 26,475。

## 4 当前状态

- 抽样框：已生成 26,475 行（本地 `human_audit_sample_v1.jsonl`）。
- 人工判定：**0 / 26,475**（按用户 2026-11-19 裁定取消）；本文件不构成抽审执行。
- full17 收口与 VPN 恢复后才能取最终交付；层样本键来自冻结账本，不随交付代次变化。

**本文件不构成完成声明，也不代替人类签字。**
