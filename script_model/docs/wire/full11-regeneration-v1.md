# full11 重生成与复测（v1，2026-11-18）

本文件记录用 `745199c` 的生产修复重生成交付后的实测结果。**不构成验收**：
全池内容核验（`full_pool_content`）被系统因内存不足停止，`acceptance11` 未产出；
逐脚本判定仍是 full9 的旧数字。

## 1 交付身份（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 目录 | `script_model/_out/pool_delivery_full11` |
| 卡片 | **13,224** |
| 记录 | **2,250,320** |
| 开放实例 | 2,647,430；已认领 **2,250,320**；未认领 **397,110** |
| 生成耗时 | 842.8s |
| `manifest_sha256` | `711f7626efcf4810a916e1970e6edad396f8a9d44d1ea068b94388210372e85f` |

逐族认领（`summary.json`）：

| 族 | 认领 / 总数 | 备注 |
| --- | --- | --- |
| O-FIDELITY | **13,224 / 13,224** | 由 0 变全覆盖（Q1–Q4 保真子集） |
| O-REG | **76,652 / 77,270** | 旧基线 57,953；A-1 修复后嵌套创建可记录 |
| O-REPR-STRUCT | 1,143,778 / 1,143,778 | 不变 |
| O-DECL-ATTR | 226,643 / 232,674 | 未认领 6,031 |
| O-DEP | 342,338 / 577,002 | 未认领 234,664（Q10） |
| O-IDENT | 361,517 / 470,709 | 未认领 109,192 |
| O-OPERATION | 27,932 / 30,924 | 未认领 2,992 |
| O-TARGET | 19,193 / 19,660 | 未认领 467 |
| O-TRIGGER | 699 / 33,580 | 未认领 32,881（Q7） |
| O-ACTION | 418 / 10,394 | 未认领 9,976（Q8） |

## 2 A-1 修复的定向复测（`[本轮实测]`）

| 套件 | full9 | full11 | 结论 |
| --- | --- | --- | --- |
| O-DECL-ATTR `C10_binding_mismatch` | 228（60 脚本） | **0** | 冲突消除 |
| O-DECL `binding_null` | 31,555 | **922** | 嵌套/Clone 已绑定；余为 handler 参数/库返回/非词法接收者 |
| O-DECL `binding_proven` | 194,438 | **225,209** | +30,771 |
| O-IDENT `C14_chain_mismatch` | 239（60 脚本） | **0** | 冲突消除 |
| O-IDENT `proven` | 241,519 | **241,758** | +239 |

`summary.json` SHA：decl `5c393225…fdc7`；ident `d58ffb0d…623e`。
两套件 `scripts_with_*_failure` 均为 **0**。

新增 O-REG 与角色族在 full11 上的复核（`[本轮实测]`）：

| 套件 | 规模 | 结果 | `summary.json` SHA |
| --- | --- | --- | --- |
| O-REG 生命周期 | 38,353 唯一生命周期 | 38,266 proven／87 unjudged／0 failed；`registration_ok` 38,353 | `c37c929e…ac0ee` |
| 角色族（条件/代价/目标/处理） | 65,200 记录 | 65,198 proven／2 unjudged；库 handler 1,890 | `377ea76f…73c91` |
| 时长/限制 | 19,851 记录 | 19,770 proven／81 unjudged；`mask_with_subtraction` 67（已知） | `0979bf86…0f5b1a` |
| 触发码 | 699 记录 | 699 proven；`type_proven` 699 | `536189d6…3d8e` |
| 动作 | 418 记录 | 418 proven；`unjudged_args` 0 | `ecb14a50…c8b12` |
| `/effects/N`（账本侧） | 38,453 行 | 38,375 proven／78 unjudged（公共库返回） | `dedb06f5…5fb9f` |
| `child_keys`（新-7） | 1,143,778 行 | 缺字段 **0**（原 963）、多余字段 0 | `012e975d…a1f507` |
| payload 必填键 | 2,250,320 记录 / 2,250,320 表示 | `missing_by_field` **{}** | `76ba40a6…ef327d` |
| 结构载荷 `name` | 663,743 行 | `samples` **[]**（0 不符） | `b2b2d477…aa4635` |
| 结构载荷 `op`（BinOp） | 227,795 行 | `samples` **[]**（0 不符） | `aa8b3d38…777d8` |

## 2c 交付完整性审计（全池，`[本轮实测]`）

| 审计 | 规模 | 结果 | `summary.json` SHA |
| --- | --- | --- | --- |
| 记录/evidence 键集 | 2,250,320 | `samples` **[]** | `5d736983…9cdc3c` |
| `identity` 对象 | 2,250,320 表示 | `samples` **[]** | `715e1a10…f0700` |
| deps 目标/版本 | 1,957,893 deps；64,181 refs | `samples` **[]** | `36b9aa78…9acd7` |
| manifest 逐族 | 13,224 卡 / 130,988 族 | `mismatches` **[]** | `910963d3…00893` |
| manifest 覆盖/源 SHA | 13,224 | 缺 0／多 0 | `649ee39c…2bace` |
| summary 三面 | 15 族 | `diffs` **[]** | `e8d1a1e5…7d42` |
| `summary.manifest_sha256` | 2,250,320 记录 | 算术 true／无换行拼接 true／文件 SHA false（新-4 约定） | `23d23e0b…30942` |

## 3 记录→账本全池反向覆盖（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 记录 | **2,250,320** |
| 账本实例 | 2,694,607（1,212,575 行） |
| 匹配 | **2,250,320 / 2,250,320** |
| 无行 / 指针错配 / 义务错配 / 重复记录 / 账本重复 id | **0 / 0 / 0 / 0 / 0** |
| `summary.json` SHA | `2d281d66c2d2e4b4ea55a800cf2e0ce7678ca8acb80d5f866169f3bbf47b1e84` |

另有 **444,287** 个账本实例无记录（2,694,607 − 2,250,320），属缺口账，不按 C11 判失败。

## 4 切片 S 在 full11 上重跑（`[本轮实测]`）

| 项 | 结果 |
| --- | --- |
| 对应 / 内容 | **568 / 568** proven；内容 545 proven / 23 unjudged（合同外终点） |
| 记录→账本（切片） | **5,218 / 5,218** 匹配（比 full9 +25，新增 25 条 O-FIDELITY） |
| 控制 | K1–K5、K10、P2、P8、P9、P10、P12、P13 **12/12 捕获** |
| `calls.jsonl` SHA | `6c980114…b314c`（与 full9 相同，源码/账本侧未变） |
| `summary.json` SHA | `2e8cc7e4ef6bc90aa9ec60c1ce4f10cfe946f874f5fb0f107379d6b6232b63d8` |

## 5 子集验收（16 卡，`[本轮实测]`）

为验证 A-1 修复对判定的影响，在 full11 上对 **16 个脚本**跑通了
`full_pool_content` → `acceptance` 全链路（不是全池）：

| 项 | 结果 |
| --- | --- |
| 脚本 | 3 个原绑定冲突脚本（`c10060427`／`c11136371`／`c12181376`）＋8 张试点卡＋5 个保真/内联 handler/循环/goto 样例 |
| 记录 | 2,150（agrees 2,079／unjudged 71／**differs 0**） |
| 判定 | **1 accepted_clean / 15 accepted_unverified / 0 blocked** |
| 未判原因 | `receiver_grounded_only` 15（A-3 ABI）；`endpoint_not_in_contract` 2（Q10）；`pending_ruling` 16 |

3 个原冲突脚本不再因 `differs` 落入 blocked；它们仍未通过，因为接收者种类与合同外终点
两项未裁定。**不能把这 16 卡的结论外推到全池。**

## 5c 分块全池核验（9,200 / 13,224，被内存停止）

一次全池 `full_pool_content` 被系统因内存不足停止后，改用每 200 脚本一个独立进程
分块重跑；完成 **46 块 / 9,200 脚本** 后再次被系统因内存不足停止。系统要求不再
自行重启，因此 4,024 个脚本未跑。

| 项 | 结果 |
| --- | --- |
| 脚本 | **9,200 / 13,224** |
| 记录 | 1,500,732 agrees／66,026 unjudged／**0 differs** |
| 判定 | **25 accepted_clean / 9,077 accepted_unverified / 98 blocked** |
| 阻塞原因 | `instance_no_record` 98（Q-§7） |
| 未判原因 | `receiver_grounded_only` 9,174（A-3）；`endpoint_not_in_contract` 1,922（Q10）；`rule_unchecked` 11 |
| `summary.json` SHA | `5dbeb9cf…dbc6d`；`scripts.jsonl` `c06c4313…7e03d` |

这 9,200 卡的 `differs` 为 0；98 张 blocked 全部是 Q-§7 的记录缺口，不是内容差异。
**未跑的 4,024 卡不能外推**；全池判定仍以全量 `acceptance11` 为准。

## 5b 未完成：acceptance11

- `full_pool_content`（对 full11 的全池内容核验，产出 `per_script.jsonl` /
  `coverage.jsonl`）在运行中被系统以「内存不足」停止；系统说明这是资源停止，
  不是命令失败，并要求**不再自行重启**。因此本文件没有 `acceptance11` 判定。
- 当前可引用的验收数字仍是 full9 的 **136 blocked / 13,045 accepted_unverified /
  43 accepted_clean**；**不得**把 full11 的 `C10/C14 = 0` 读成验收改善或完成。
- 待内存条件允许并由用户确认后，重跑：
  ```
  PYTHONPATH=script_model/docs/wire python -m slice_stage.full_pool_content \
      script_model/_out/pool_delivery_full11 .git/pi-semantic-goal/runs/fpc11
  PYTHONPATH=script_model/docs/wire python -c "
  from slice_stage import acceptance
  print(acceptance.run('script_model/_out/pool_delivery_full11',
      '.git/pi-semantic-goal/runs/fpc11',
      '.git/pi-semantic-goal/runs/instance_ledger_full2/instances.jsonl',
      '.git/pi-semantic-goal/runs/acceptance11')['verdicts'])"
  ```

## 6 本批不表示什么

- **不表示 full11 通过验收**：acceptance11 未运行；逐脚本判定未更新。
- **不表示未认领面已被解决**：开放实例仍剩 **397,110** 未认领；账本实例中
  **444,287** 个没有记录（含非开放状态）。Q10／Q7／Q8／Q-§7 等仍未实施。
- **不表示 922 条 `binding_null` 是缺陷或可忽略**：其中 handler 参数、库返回效果、
  非词法接收者各自需要裁定/规则，未逐条归因。
- **不表示内容侧语义全验**：O-DECL／O-IDENT／C11 只覆盖各自受检字段。
- **不表示人工抽审**：26,475 条仍未开始。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
