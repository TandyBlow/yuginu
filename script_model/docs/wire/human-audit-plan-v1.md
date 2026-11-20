# 人工抽审抽样框（v1，2026-11-19）

本文件只准备**抽样框与审阅说明**；**没有执行任何人工抽审，也没有填写任何判定**。
目标要求 ≥26,475 条由人类签字的分层抽审，agent 不得冒充；该要求未取消。

## 1 抽样方法（确定性、可复算）

- 总体：冻结账本的 2,647,430 个开放实例（与 full18 同一账本）。
- 样本量：`ceil(1% × 2,647,430) = 26,475`。
- 分层：`(obligation, primary_class)`，共 **42** 层。
- 配额：按层比例四舍五入、每层至少 1，再增减到总和 26,475。
- 层内选取：对 `sha256("<path>#<ptr>#<obligation>")` 升序取前 quota 条；无随机数，
  可用同一总体复算出同一清单。
- 清单：`human_audit_sample_v2.jsonl`（13,357,892 bytes，26,475 行；v1 保留），字段：
  `id / instance_id / path / ptr / obligation / primary_class / generation_verdict /
  generation_reason / hash`。
- `id` 是选取键 `path#ptr#obligation`；`instance_id` 是冻结账本的实例 id
  （25,252 行与 `id` 相同，1,223 行多出 `#handler_condition` 等子键）。
  实测 2,647,430 个开放实例的选取键两两不同，26,475 个样本键各对应一个实例。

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
2. 打开被验收交付 full18 的 `records/<name>.jsonl`，取 `record_id == instance_id`
   的记录载荷。`instance_id` 已含子键；不要用截短的选取键 `id` 做等值查找。
3. 独立判断：记录的终点/实参/绑定/角色/生命周期是否与源码一致；是否存在漏译、
   错译或凭空增加。**不要参考** `generation_verdict` 下结论。
4. 在审阅表填：`human_verdict`（`agree`/`disagree`/`unjudged`）、`reviewer`、
   `reviewed_at`、`notes`（disagree 必须写源码行与理由）。
5. 只有带审阅人签字/账号与日期的行才计入 26,475。

## 4 当前状态

- 抽样框：`human_audit_sample_v2.jsonl`（26,475 行，13,357,892 bytes，
  SHA-256 `054c28e5…fd4026`），本地与 HPC 各一份；v1 保留。
- 审阅包：`human_audit_packet_v1.tar.gz`（7,364,404 bytes，
  SHA-256 `d42baa6b…fe6947`），内含 `human_audit_packet_v1.jsonl`
  （26,475 行，72,557,150 bytes，SHA-256 `b7d2b684…32afbd`）。
  每行恰附 1 条 full18 记录（`record_id == instance_id`）、1 段源码摘录；
  `human_verdict` 等人工字段全部为空。
- 本地 `hpc_audit/` 同时保存上述两个文件；生成脚本 `_tmp_make_audit_packet.py`
  （HPC 上为 `~/yuginu/make_audit_packet.py`）。
- 人工判定：**0 / 26,475**；本文件不构成抽审执行，也不构成项目完成。
- 最终交付为 full18（2,647,430 条记录、实例账本全 exact）；层样本键来自冻结账本，不随交付代次变化。

**本文件不构成完成声明，也不代替人类签字。**
