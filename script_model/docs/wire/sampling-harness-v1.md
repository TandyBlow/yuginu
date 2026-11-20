# 人工分层抽审机制 v1（抽样框 / 盲目清单 / 签署校验）

总目标要求「人工分层抽样 ≥1%（当前分母下 26,475 条）；代理自动复核不得冒充人工签署；
任何一条抽检出错误，该族整族重查」。这个文件交代**机制已经就绪到什么程度、还差什么**。

## 1. 现状（一句话）

抽样框已建、样本已按 ≥1% 抽出、复核清单已生成 530 页；**人工复核尚未开始**——没有任何
人类复核人签署，因此按目标口径这一项**未完成**，也**不能用代理复核顶替**。

## 2. 口径

| 项 | 值 |
| --- | --- |
| 分母 | 冻结账本 2,647,430 个开放实例（`instance-ledger-v1.md`） |
| 抽样单位 | **实例**（path + 指针 + 义务），不是脚本、不是记录 |
| 分层 | 缺口组（17 组）× 义务 × 逐实例判定（`record_exact` / `record_same_ptr` / `no_record`）→ 实际 **29 层** |
| 抽样比例 | 每层 ≥1%（向上取整，每层至少 1 条） |
| 抽样方式 | 层内按 `sha256(冻结语料 SHA + path + 指针 + 义务)` 排名取前 n —— 同输入必得同一批样本，不依赖遍历顺序 |
| 随机种子 | 冻结语料 SHA `daeb8479…b39ef`（不引入新的随机源） |

> 抽样单位取「实例」是按总目标原文的分母推的；若这一条要改（例如改成按记录或按脚本），
> 只需换 `frame()` 的输入，抽样与清单机制不变（Q12）。

## 3. 实测（样本批次 `sampling2`）

| 项 | 值 |
| --- | --- |
| 抽样条目 | **26,489**（占 2,647,430 的 1.005%） |
| 层数 | 29 |
| 复核清单 | 530 页（每页 50 条），同目录附同名 `.answers.jsonl` 回填模板 |
| 抽样复现 | 同一 `(instances, seed, fraction)` 两次抽取逐字节相同 |

逐组抽样数（每组都 ≥1%，层多时因向上取整略高于 1%）：

| 缺口组 | 总体 | 抽样 |
| --- | --- | --- |
| G-action | 10,394 | 105 |
| G-condition | 12,929 | 130 |
| G-cost | 5,207 | 54 |
| G-decl | 232,674 | 2,328 |
| G-dep | 563,622 | 5,637 |
| G-duration | 8,280 | 84 |
| G-dynamic | 268 | 3 |
| G-fidelity | 13,224 | 133 |
| G-helper | 13,112 | 132 |
| G-identity | 470,709 | 4,708 |
| G-limit | 11,727 | 119 |
| G-oper | 30,924 | 310 |
| G-reg | 77,270 | 774 |
| G-review | 72 | 1 |
| G-structure | 1,143,778 | 11,438 |
| G-target | 19,660 | 197 |
| G-trigger | 33,580 | 336 |

## 4. 清单长什么样（盲目设计）

每页 Markdown 对每条给出：`path`、指针、义务、账本状态、缺口组、该位点有没有交付记录、
**源码片段（目标行标 `<== 目标行`）**、记录原文（JSON）、以及空的 `verdict` / `note` 栏。

**故意不写**独立第二实现的结论（`agrees` / `receiver_grounded_only` 等）—— 复核人先独立
判断，避免被机器结论带偏。`test_sampling.py` 有一条用例专门断言清单里不出现这些字样。

## 5. 签署与整族重查

`signoff()` 读回填后的 `.answers.jsonl`：

- `reviewer` 为空或含 `agent`/`pi`/`assistant`/`auto`/`gpt`/`claude`/`llm` → **拒收**
  （`reviewer_must_be_human_identity`）；`reviewed_at` 缺失 → 拒收；
- 逐层统计 `ok` / `wrong` / `unclear`，未回填的条目单列 `missing`（不会被当成通过）；
- 任何一条 `wrong` → 该条所属缺口组进 `family_recheck_required`（整族重查）。

## 6. 复现

```
PYTHONPATH=script_model/docs/wire:. python -c "
from slice_stage import sampling
print(sampling.draw('.git/pi-semantic-goal/runs/instance_ledger_full3/instances.jsonl',
                    '.git/pi-semantic-goal/runs/sampling2/sample.jsonl',
                    seed='daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef')['sampled'])
print(sampling.sheets('.git/pi-semantic-goal/runs/sampling2/sample.jsonl',
                      'script_model/_out/pool_delivery_full9',
                      '.git/pi-semantic-goal/runs/sampling2/sheets',
                      'D:/software/MDPro3/Data/script.zip', chunk=50))"
```

## 7. 边界

- 机制就绪 ≠ 抽样完成：现在**没有**人工签署，这一项状态是「未开始」；
- 代理（我）能做的到此为止：可以生成清单、校验回执、触发整族重查，但不能代替人签字；
- 抽样发现错误后的「整族重查」目前只到「标记 + 列出该族所有实例」这一步，重查本身要
  逐条重新判读源码，属于后续工作。
