# full11 全池 acceptance（HPC，2026-11-18）

本文件记录 **HPC job 263674** 对 `pool_delivery_full11` 的全池内容核验与逐脚本判定。
它是 full11 的完整 acceptance 结果，但**不表示项目完成**：136 卡 blocked、13,045 卡
unverified、26,475 条人工抽审未开始。

## 1 作业身份

| 项 | 值 |
| --- | --- |
| 主机 / 调度 | `hpc.bnbu.edu.cn`，Slurm，job **263674**，分区 `cpu`，节点 `hpccpu01` |
| 资源 | 1 节点 / 8 CPU / **64G** / 2h |
| Python | `~/miniconda3/envs/crf/bin/python`（3.11.17） |
| 开始 / 结束 | 2026-11-18 17:32:32 / 17:55:46（内容核验 1,355.9s） |
| 交付 | `script_model/_out/pool_delivery_full11`（13,224 卡 / 2,250,320 记录） |
| 输入 | 冻结账本 1,212,575 行、`v2.sqlite3`、`instance_ledger_full2/instances.jsonl`、冻结 `script.zip` |
| 取回包 | `hpc_outputs.tar.gz`，3,535,648 bytes，SHA `3d0bbb7f…dc43f8` |

## 2 全池内容核验（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 脚本 | **13,224**（`per_script.jsonl` 13,224 行） |
| 记录 | **2,250,320** |
| agrees | **2,155,628** |
| unjudged | **94,692** |
| **differs** | **0** |
| `coverage.jsonl` | 13,224 行 |
| `per_script.jsonl` SHA | `91a8d55f…cca377` |
| `coverage.jsonl` SHA | `6c7b9990…b9ad` |
| `diffs.jsonl` SHA | `c4387ac1…55aea` |

与本地已跑的 9,200 卡重叠部分逐字段比较：**0 mismatch**（records/agrees/unjudged/differs）。

## 3 逐脚本判定（`[本轮实测]`）

| 判定 | 卡数 |
| --- | --- |
| `accepted_clean` | **43** |
| `accepted_unverified` | **13,045** |
| `blocked` | **136** |
| 合计 | 13,224 |

`blocked` 原因：136 卡全部 `instance_no_record`，共 **153** 个实例（Q-§7 库返回效果）。

`accepted_unverified` 的未判记录（`scripts.jsonl` 计数）：
`receiver_grounded_only` **88,427**（A-3）、`endpoint_not_in_contract` **6,208**（Q10）、
`rule_unchecked` **57**。按卡数计（`summary.json`）：13,180 / 2,723 / 15；另有
`pending_ruling` 13,224 卡（Q-HINT 等，非阻塞）。

`summary.json` SHA：`9488e9cb…d34e39`；`scripts.jsonl` SHA：`1e9057ec…108b47`。

## 3b 独立复核（3-agent workflow，2026-11-18）

三个只读 agent 分别复算并在 journal 留档：

- 计数/重叠：13,224 脚本、2,250,320 记录、2,155,628 agrees、94,692 unjudged、
  **0 differs**；coverage 13,224 行；本地 9,200 卡重叠 **0 mismatch**。
- 判定：43 / 13,045 / 136；blocked 实例和 **153**；unverified 实例和
  88,427 / 6,208 / 57。`summary.json` 的 `blocking_reasons` 是**按卡出现次数**
  （13,180 / 2,723 / 15），不是实例和；153 与 136 的差是单位语义，不是漂移。
- `diffs.jsonl`：94,692 行全部为非 agrees；**0 行 `differs`**；全部 `O-IDENT`；
  13,181 个路径（43 卡无未判行）。
- 唯一异常：`progress.json` 是跑到 13,113 卡时的中途快照（2,224,913 记录），
  与最终 per_script 不一致；仅作进度提示，不作为结果。

## 4 与 full9 的关系

| 项 | full9 | full11 |
| --- | --- | --- |
| blocked / unverified / clean | 136 / 13,045 / 43 | **136 / 13,045 / 43** |
| O-DECL `C10_binding_mismatch` | 228 | **0** |
| O-IDENT `C14_chain_mismatch` | 239 | **0** |
| 记录→账本 C11 | 2,237,095/2,237,095 | **2,250,320/2,250,320** |

A-1／保真修复消除了内容差异与绑定冲突，但**没有改变验收判定**：136 张 blocked 仍全部
卡在 Q-§7，13,045 张 unverified 仍卡在 A-3／Q10。这是「内容更正确」与「验收更接近通过」
两件事不同的直接例证。

## 5 复现

```
# HPC
cd $HOME/yuginu
export PYTHONPATH=$HOME/yuginu/script_model/docs/wire
$HOME/miniconda3/envs/crf/bin/python -X utf8 -m slice_stage.full_pool_content \
    script_model/_out/pool_delivery_full11 runs/fpc11_hpc
$HOME/miniconda3/envs/crf/bin/python -X utf8 -c "
from slice_stage import acceptance
acceptance.run('script_model/_out/pool_delivery_full11', 'runs/fpc11_hpc',
 'instance_ledger_full2/instances.jsonl', 'runs/acceptance11_hpc')"
tar -czf runs/hpc_outputs.tar.gz runs/fpc11_hpc runs/acceptance11_hpc
```

作业脚本与上传/取回驱动见 `goal-hpc-continuation-v1.md`；凭据不落盘。

## 6 本文件不表示什么

- **不表示项目完成**：136 blocked + 13,045 unverified + 26,475 条人工抽审未开始。
- **不表示 136 blocked 是内容错误**：全部是 Q-§7 记录缺口；库返回效果尚未认领。
- **不表示 unverified 已被证明**：`receiver_grounded_only`／`endpoint_not_in_contract`
  仍是未判，不是通过。
- **不表示未受检字段正确**：跨语句数据流、运行时值、生命周期语义等不在受检范围。
- **不表示 A-1 修复改变了验收判定**：判定与 full9 相同；修复改变的是内容差异数。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
