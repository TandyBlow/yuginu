# 逐脚本验收判定 v1（13,224 张卡的距离表）

总目标的完成条件是「固定全集逐脚本通过验收、未完成缺口为零」。这个文件把已有证据汇成
**每卡一张单子**，给出可证伪的三种判定，不新造判据、不把未判算成通过。

## 1. 判定口径

| 判定 | 条件 | 含义 |
| --- | --- | --- |
| `blocked` | 有矛盾（独立第二实现在受检字段内判出差异）**或**有缺记录（`no_record` 实例 / 合同终点的纯读取位点没记录） | 必须修代码或补记录 |
| `accepted_unverified` | 无矛盾、无缺记录，但有**如实未判**的受检字段 | **不算通过**；等 ABI 参数种类（`ruling-abi-typing-v1.md`）与 Q10 裁定落地后重分流 |
| `accepted_clean` | 三者皆无（仍可能带待裁定项） | 按现行口径通过；不代表这些卡的待裁定项已解决 |

「待裁定项」单独列出、不算缺陷也不算通过：

- `O-FIDELITY` 的 13,224 条 `/source` 实例（记录形态待裁定，Q-§8）；
- `O-DEP` 里 `hint` 位点的归属（Q-HINT）；
- **只有结构原子覆盖的 275,190 个实例**（12,905 张卡）：合同没有能表达「调用了哪个终点、
  实参是什么」的载荷类型，见 `ruling-abi-typing-v1.md` §9（Q-CONTRACT-DOMAIN）。

## 2. 全量结果（交付 `pool_delivery_full9`，核验运行 `fpc9_asm2`）

| 判定 | 脚本数 |
| --- | --- |
| `blocked` | **136** |
| `accepted_unverified` | **13,045** |
| `accepted_clean` | **43** |
| 合计 | **13,224** |

`blocked` 的 136 张卡只有一种原因：`effect_key_without_records`（冻结账本里的效果键上
没有任何交付记录），共 153 个实例，逐条归因见 `instance-ledger-v1.md` §5：

- 78 条是创建点证不出是效果对象（其中 76 条是 `aux.AddXxx` 在 `utility.lua` 里创建后
  `return`，属待裁定 Q-§7）；
- 75 条是源码里该分支根本没注册（创建 + 装配齐全，没有 `RegisterEffect`）。

`accepted_unverified` 的未判字段分布（脚本数）：`receiver_grounded_only` 13,180、
`endpoint_not_in_contract` 2,723、`rule_unchecked` 15（一张卡可同时有多个）。
前两类分别卡在两个待裁定项上：ABI 参数种类（88,427 条记录）、合同外终点（Q10）。

## 2b. 「可查看」的机器检查（渲染覆盖）

总目标还要求每张卡「能查看原始 Lua、完整翻译、源码位置对应」。这条也用机器查了：
`slice_stage/verify_render_coverage.py` 用**独立解析器**枚举每个脚本里每条语句与每个函数头
的行号，再检查渲染件（查看件第 2 节用的同一渲染器）里有没有对应的 `-- L<n>` 标记，并统计
未知语句类型占位符（`<Kind>`）。

全池实测（13,224 脚本）：**缺行 0、占位符 0**。为此修掉一个真实缺陷：函数头原来不打行号
标记，函数定义那一行在翻译里无法对应回源码。

## 3. 这张表证明了什么、没证明什么

**证明**：

- 13,224 张卡逐张都有判定，且判定只由可核对的数字推出（`differs`、`no_record`、
  `unrecorded_with_contract_endpoint`、各 status 计数）；
- 矛盾为 0（按受检字段口径），缺记录的卡能被点名（136 张，附归因与实例数）；
- 未判没有被算成通过：`accepted_unverified` 单列，且逐卡列出未判字段与条数。

**没证明**：

- `accepted_clean` 的 43 张卡**只说明受检字段里没发现矛盾、也没未判字段**，不覆盖
  未受检的语义（跨语句数据流、运行时值、生命周期语义等），见
  `second-impl-scoped-evidence-v1.md` §2 的未受检清单；
- `accepted_unverified` 不是通过；它恰好是待裁定项落地后要重新判定的那批；
- 这张表**不是**人类抽审的替代品（Q12 的 1% 分层抽样仍未开始）。

## 4. 复现

```
PYTHONPATH=script_model/docs/wire:. python -c "
from slice_stage import acceptance
print(acceptance.run(
    'script_model/_out/pool_delivery_full9',
    '.git/pi-semantic-goal/runs/fpc9_asm2',
    '.git/pi-semantic-goal/runs/instance_ledger_full2/instances.jsonl',
    '.git/pi-semantic-goal/runs/acceptance2')['verdicts'])"
```

产出 `scripts.jsonl`（每卡一行：记录数、一致/未判、逐实例判定、缺口清单、未判字段、
待裁定项、最终判定）与 `summary.json`。

双跑一致：`scripts.jsonl` 逐字节相同；`summary.json` 里只有输入目录路径不同（记录的是
输入位置，不是结果）。比较器 `slice_stage/verify_determinism.py`。`test_acceptance.py`（8 项）钉住：三种判定互斥、
差异必 blocked、未判不算通过、效果键缺口 blocked、`/source` 待裁定不算缺陷、
创建/注册/装配位点与 `hint` 不算真实缺口、纯读取位点算缺口。
