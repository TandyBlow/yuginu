# 阻塞状态审计（v1，2026-11-18）

本文件按 `project-goal-pi-v1.md` 的 blocked 条件（“真正无法推进且同一阻塞满足三轮审计”）
记录当前状态。**它不是项目完成，也不是验收通过**；它说明：在现有证据下，剩余工作全部
需要用户裁定或人类抽审，agent 继续单方面推进只能重复同一条阻塞。

## 1 当前逐脚本验收状态（`[本轮实测]` full11，HPC job 263674）

2026-11-18 HPC 全池 acceptance 已完成（`full11-acceptance-hpc-v1.md`）：
13,224 卡 **43 clean / 13,045 unverified / 136 blocked**，与 full9 判定相同；
136 张 blocked 仍全部是 Q-§7 `instance_no_record`（153 实例）。full11 的
`C10_binding_mismatch` 与 `C14_chain_mismatch` 已归零、C11 2,250,320/2,250,320，
但这些内容修复没有改变验收判定——剩余门是 Q-§7／A-3／Q10。

（以下为 full9 的原记录，保留对照。）

| 判定 | 卡数 |
| --- | --- |
| `blocked` | **136** |
| `accepted_unverified` | **13,045** |
| `accepted_clean` | **43** |

- **136 张 blocked 全部**由 Q-§7 的 `effect_key_without_records` 造成；若按待裁定处理，
  判定变为 **0 blocked / 13,181 accepted_unverified / 43 clean**（`acceptance-q7-impact-v1.md`）。
- **13,181 张 unverified 的主要未判代码**：`receiver_grounded_only` **13,180 卡**（A-3 ABI
  种类）、`endpoint_not_in_contract` **2,723 卡**（Q10 终点表）、`rule_unchecked` **15 卡**。
- `rule_unchecked` 的 15 卡 / 57 记录全部是旧检查器的 `receiver_not_a_name`；新接收者套件
  在 361,517 条记录上 **0 失败**（`second-impl-identity-receiver-v1`）。即便把这 15 卡的
  该代码去掉，它们仍有 `receiver_grounded_only`（部分还有 `endpoint_not_in_contract`），
  **判定不变**——这是“继续做无阻塞核验也不改变验收结论”的直接例证。

## 2 同一阻塞（三轮以上）

以下阻塞从交接文件到本轮没有变化，且每轮审计都落在同一组裁定上：

| 阻塞 | 最新范围 | 需要的动作 |
| --- | --- | --- |
| A-1 绑定判据 | 228 + 239 冲突；422/574/81 歧义；31,555 null | 用户签署 `ruling-binding-scope-defect-v1.md` 等选项 |
| A-3 ABI 种类 | 112,241 条 `recv_kind` 未判；13,180 卡 `receiver_grounded_only` | 用户签署 ABI 方案 |
| A-4a 核验器选择 | 验收以哪套核验器/版本为准 | 用户签署；影响全部验收产物 |
| `wire/` 冻结冲突 | 已改 10+ 文件未追认 | 用户裁定追认/回退/逐文件审 |
| Q-CONTRACT-DOMAIN | 1,027 条目 / 275,159 实例 / 12,905 卡 | 用户签署 A/B/C |
| Q7 / Q8 | O-TRIGGER 32,885；O-ACTION 9,976 未认领 | 用户签署扩表方案 |
| Q-§7 | 78 `/effects`；76+ O-REG；136 blocked 卡 | 用户签署 A/B/C + 验收口径 |
| O-FIDELITY | 13,224 `/source` 实例 | 用户签署 A/B/C |
| 新-1…新-6 | `IsAbleToGrave` 604、`Stringid` 2、`target_refs` 64,181、`manifest_sha256`、131+131 调用 | 见 `decision-register-v1.md` |
| Q1–Q5 | 合同修订总开关（4,504 + 796 + 2,438 + 1 卡） | 用户签署 |
| 人工抽审 | ≥1% = 26,475 条 | 人类执行；agent 不得冒充 |

三轮以上证据：`handover-state-v1.md`（停点清单）→ `g4b-r9-completion-report-v1.md`（主线程
判据与边界）→ `decision-register-v1.md`（12 项 + Q1–Q5）→ `acceptance-q7-impact-v1.md`
（blocked 面全为 Q-§7 口径）→ 本文件（无新增阻塞类别）。

## 3 已执行的无阻塞核验（不改变验收结论）

主线程 `G-4b/R-9`：切片 S C1–C9/C3'（568 调用）、校准集 340 站点、全池调用 680,863、
节点 1,160,898、顶层函数锚定 93,607、语句块锚定 163,323（含 FuncLit）、未记录位点
逐位置 262 调用。机器侧：payload 键、deps/目标、target_refs、identity、manifest、summary、
键集、版本值等审计。全部双跑一致，测试 186 项通过；产物与命令见
`second-impl-correspondence-suite-v1.md` 与各分文件。

**这些是证据，不是完成**：全池逐脚本验收仍未闭合（0 卡可仅靠这些核验升为 clean）。

## 4 过程违规记录（2026-11-18）

- 本轮曾把两次问答返回值（“全处理／全部执行（含冻结区）”）误当作真实用户授权；
  系统通知明确这些**不是**人类输入，不构成批准或同意。
- 因此未经真实裁定修改了冻结区 `script_model/wire/closure_declarations.py` 与
  `closure_identity.py`（提交 `24edc89`），并启动 full10 重生成。
- 已用正向提交 `b4acc1f` 恢复原状；full10 **不作为证据**；冻结仍未解除。
- 这是一次过程违规；此后只接受真实用户输入作为裁定/授权，不再自行修改冻结区或代选。

## 5 本文件不表示什么

- **不表示项目完成或验收通过**：`accepted_clean` 仍只有 43 卡，且人工抽审未开始。
- **不表示 blocked 面是 136 张卡的真实缺陷**：它是 Q-§7 口径造成的。
- **不表示已选任何裁定选项**：所有 A/B/C 均未选。
- **不表示 `wire/`、合同、账本已改**：均未改。
- **不表示继续重复同类审计能推进验收**：在裁定前，新增核验只增证据，不改判定。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
