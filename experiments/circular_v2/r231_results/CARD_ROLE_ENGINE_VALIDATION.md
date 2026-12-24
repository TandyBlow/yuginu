# 真实卡牌引擎验证记录（R23.1）

实现：`experiments/circular_v2/r231/engine_lab.py`，复用 `experiments/circular_v2/r23/engine_validation.py` 的只读原版 ocgcore `Driver`/`drive`，以及 `experiments/circular_v2/r17/arena.py` 的 `ArenaSession`。MDPro3 安装目录、卡库和脚本压缩包均未修改。

## 1. 规模与结果

- `arena_available = true`；R17 arena 本地对照 3 个检查（speedroid、zhanji、ice_setter），均返回有效 `SELECT_IDLECMD` 标签：
  - speedroid `81275020`: `summon/spsummon/mset/to_ep`
  - zhanji `36521307`: `summon/mset/activate.../to_ep`
  - ice_setter `18319762`: `summon/mset/sset:12580477/...`
- 原版 ocgcore probe：**16** 行；其中 14 行有确定性期望关键字，**10 verified / 4 unverified**，`errors=0`；另 2 行（灰流丽 `14558127`、无限泡影 `10045474`）没有确定性 prompt 期望，不计入 verified/unverified。
- 序列驱动：**14** 条，每条最多 12 步，保存 `events` 中的 prompt、合法标签、选择的动作和 `final` 区域快照。
- 抽象预测覆盖率：10/14 = **71.4%**（有确定性期望的 probe）；4 个未验证记录 `unimplemented_rules=4`，不丢弃、不改成通过。
- 模型参考角色（同一 `engine_lab.py` 用 `hero` 卡组、`depth=2,budget=80` 计算）仅作对照，不参与探针通过判定；完整列表在 `engine_validation_r231.json.model_roles_reference`。

## 2. 逐探针记录

| label | 卡号 | prompt | 合法标签（截断） | 期望 | 验证 |
|---|---|---|---|---|---|
| speedroid | 81275020 | SELECT_IDLECMD | summon/spsummon/mset/to_ep | activate,spsummon | verified（spsummon） |
| zhanji | 36521307 | SELECT_IDLECMD | summon/mset/activate.../to_ep | activate,spsummon | verified（activate） |
| ice_setter | 18319762 | SELECT_IDLECMD | summon/mset/sset:12580477/to_ep/shuffle_hand | activate | verified（activate） |
| ice_mirror | 9396662 | SELECT_IDLECMD | summon/reposition/mset/to_ep | activate,spsummon | verified（activate） |
| draw2 | 55144522 | SELECT_IDLECMD | sset/activate.../to_ep | activate | verified（activate） |
| reinforce | 32807846 | SELECT_IDLECMD | sset/activate.../to_ep | activate | verified（activate） |
| burial | 81439173 | SELECT_IDLECMD | sset/activate.../to_ep | activate | verified（activate） |
| reborn | 83764718 | SELECT_IDLECMD | sset/activate.../to_ep | activate | verified（activate） |
| bonfire | 85106525 | SELECT_IDLECMD | sset/to_ep | activate | unverified：期望标签缺失 |
| coffin | 2463794 | SELECT_IDLECMD | to_ep | activate | unverified：期望标签缺失 |
| fiendsmith | 35552985 | SELECT_CHAIN | chain:0:c35552985.../no_chain | activate | verified（activate） |
| clock_trap | 2511 | SELECT_CHAIN | chain:0:c2511:d40176.../no_chain | sset | unverified：期望标签缺失 |
| robin | 18940725 | SELECT_IDLECMD | summon/mset/to_ep | summon,activate | verified（summon） |
| nadir | 1984618 | SELECT_IDLECMD | sset/to_ep | activate | unverified：期望标签缺失 |
| ash | 14558127 | SELECT_IDLECMD | summon/mset/to_ep | 无确定性期望 | 不计数 |
| impermanence | 10045474 | SELECT_IDLECMD | sset/to_ep | 无确定性期望 | 不计数 |

## 3. 分歧记录（原始状态与缺失语义）

`divergences` 中每条包含 `label`、`card`、`abstract_plan`、`legal_labels`、`divergence_step`、`missing_semantics`：

| label | 卡号 | 抽象计划 | 合法标签 | 分歧步骤 | 缺失语义 |
|---|---|---|---|---|---|
| bonfire | 85106525 | activate | sset:c85106525:2:0, to_ep | 0 | expected label keyword absent（探针目标/合法展开上下文不足） |
| coffin | 2463794 | activate | to_ep | 0 | expected label keyword absent（探针未提供可激活条件/目标） |
| clock_trap | 2511 | sset | chain:0:c2511:d40176:2:0, no_chain | 0 | expected label keyword absent（实际 prompt 为 SELECT_CHAIN，不是初始盖放选择） |
| nadir | 1984618 | activate | sset:c1984618:2:0, to_ep | 0 | expected label keyword absent（额外/目标条件未满足或未被 prompt 暴露） |

这些是当前探针设置与引擎语义覆盖的真实分歧，**本轮没有为了把统计做漂亮而修改期望或封禁卡号**，也没有声称已修复；原始驱动事件与最终快照保存在 `engine_validation_r231.json` 的 `sequences[].drive`。如需验证修复前后，应在 R24 为这四类补足目标/手牌/连锁 setup，再重新运行同一探针，而不是放宽判定。

## 4. 结论与 R24 接口

- 已验证的正例覆盖了：自我特召（speedroid）、检索/通常召唤（zhanji）、魔陷激活（ice_setter、draw、reinforce、burial、reborn、fiendsmith）、同调/额外流程中的初动（ice_mirror、robin）。
- 未验证的 4 个探针主要是 setup/提示链问题，不足以直接推断模型角色错误；它们作为负结果保留。
- 引擎证据在可视化页面 `visual_r231.py` 的 `_engine(cid)` 中按卡号展示；没有对应探针时显示“无对应引擎探针”。
