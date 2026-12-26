# 刻魔组件投入指南（自动推导版）

说明: 本指南比例完全来自模型对 16384 向量的精确概率评价与真实引擎抽样；未用人工经验赋分。无单一“推荐比例”时保留非支配候选（多个答案）。

| 构筑环境 | 锻冶师 | 咏圣 | 路里 | 魏丝 | 红泪 | 布幽 | 天国之乱 | 额外组件 |
|---|---|---|---|---|---|---|---|---|
| low_slot_high_expand | 0 | 2 | 3 | 3 | 3 | 3 | 0 | 固定5张 |
| high_coverage | 2 | 3 | 3 | 2 | 3 | 3 | 3 | 固定5张 |
| high_terminal_L | 2 | 1 | 0 | 1 | 2 | 1 | 1 | 固定5张 |
| normal_preserve | 0 | 0 | 0 | 0 | 2 | 3 | 0 | 固定5张 |
| anti_grave_bounce | 3 | 3 | 3 | 3 | 3 | 0 | 0 | 固定5张 |
| negative_control_zero | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 固定5张 |
| random_a | 1 | 3 | 2 | 2 | 1 | 0 | 1 | 固定5张 |
| random_b | 1 | 2 | 2 | 1 | 2 | 0 | 0 | 固定5张 |

## 代表候选（程序自动非支配解摘要）

下表列出 8 个结构代表候选（避免强制单一答案；完整非支配集合见 count_optimization.json）。

- **low_slot_high_expand**: `[0, 2, 3, 3, 3, 3, 0]`，slots=14，P_U(expand)=0.9000，P_L(expand)=0.9000
- **high_coverage**: `[2, 3, 3, 2, 3, 3, 3]`，slots=19，P_U(expand)=0.9354，P_L(expand)=0.9354
- **high_terminal_L**: `[2, 1, 0, 1, 2, 1, 1]`，slots=8，P_U(expand)=0.6393，P_L(expand)=0.6393
- **normal_preserve**: `[0, 0, 0, 0, 2, 3, 0]`，slots=5，P_U(expand)=0.5066，P_L(expand)=0.5066
- **anti_grave_bounce**: `[3, 3, 3, 3, 3, 0, 0]`，slots=15，P_U(expand)=0.9193，P_L(expand)=0.9193
- **negative_control_zero**: `[0, 0, 0, 0, 0, 0, 0]`，slots=0，P_U(expand)=0.0000，P_L(expand)=0.0000
- **random_a**: `[1, 3, 2, 2, 1, 0, 1]`，slots=10，P_U(expand)=0.7418，P_L(expand)=0.7418
- **random_b**: `[1, 2, 2, 1, 2, 0, 0]`，slots=8，P_U(expand)=0.6940，P_L(expand)=0.6940

## 各卡单张增量速览（孤立 / 其余=1 上下文）

- A_duanzao: 孤立 k1/k2/k3=0.0000/0.0000/0.0000；其余=1 k1/k2/k3=0.4469/0.2644/0.2323 (max_gain_U)
- B_yongsheng: 孤立 k1/k2/k3=0.0000/0.0000/0.0000；其余=1 k1/k2/k3=0.3168/0.1501/0.0895 (max_gain_U)
- C_lurrie: 孤立 k1/k2/k3=0.1250/0.1122/0.1004；其余=1 k1/k2/k3=0.2587/0.0879/0.0780 (max_gain_U)
- D_wei: 孤立 k1/k2/k3=0.1250/0.1122/0.1004；其余=1 k1/k2/k3=0.1691/0.0879/0.0780 (max_gain_U)
- E_luolei: 孤立 k1/k2/k3=0.1250/0.2244/0.1122；其余=1 k1/k2/k3=0.4984/0.1601/0.0834 (max_gain_U)
- F_buyou: 孤立 k1/k2/k3=0.1250/0.1122/0.1004；其余=1 k1/k2/k3=0.1691/0.1122/0.1004 (max_gain_U)
- G_tianguo: 孤立 k1/k2/k3=0.0000/0.0000/0.0000；其余=1 k1/k2/k3=0.1691/0.0490/0.0448 (max_gain_U)

## 手牌实例说明

- 牌组 `low_slot_high_expand` 起手 `[5388481, 2468169, 97651498, 3606209, 3134241]`（组件计数 `[0, 0, 1, 0, 0, 0, 0]`）：求解 status=EXHAUSTED_COMPLETE，路线存在=True，引擎复验=True（route zones ok=True）。
- 牌组 `low_slot_high_expand` 起手 `[1784619, 98567237, 2830619, 32864, 3134241]`（组件计数 `[0, 1, 0, 0, 0, 0, 0]`）：求解 status=EXHAUSTED_COMPLETE，路线存在=True，引擎复验=True（route zones ok=True）。
- 牌组 `low_slot_high_expand` 起手 `[487395, 1784619, 756652, 3606209, 98567237]`（组件计数 `[0, 1, 0, 0, 0, 0, 0]`）：求解 status=EXHAUSTED_COMPLETE，路线存在=True，引擎复验=True（route zones ok=True）。
- 牌组 `low_slot_high_expand` 起手 `[98567237, 2311603, 97651498, 2468169, 1784619]`（组件计数 `[0, 1, 1, 0, 0, 0, 0]`）：求解 status=BUDGET_EXHAUSTED，路线存在=True，引擎复验=True（route zones ok=True）。
- 牌组 `low_slot_high_expand` 起手 `[2118022, 28803166, 5388481, 4042268, 2957055]`（组件计数 `[0, 0, 0, 0, 1, 0, 0]`）：求解 status=EXHAUSTED_COMPLETE，路线存在=True，引擎复验=True（route zones ok=True）。
- 牌组 `low_slot_high_expand` 起手 `[3732747, 97651498, 96576187, 756652, 3606209]`（组件计数 `[0, 0, 1, 1, 0, 0, 0]`）：求解 status=EXHAUSTED_COMPLETE，路线存在=True，引擎复验=False（route zones ok=False）。

- 起手 5 张中某组件抽到 h 张、余下牌组有 x-h 张；模板只有在 r<=h 且 d<=x-h 时有效。1/2/3 张的差别来自：
  - 1 张：上手概率 C(x,1)C(40-x,4)/C(40,5)；可启动但后续抽到同卡概率低；
  - 2 张：抽到 1 张概率升高且仍有 1 张留卡组/手牌用于丢弃、触发或作为素材（d<=x-h 的剩余卡组条件）；重复上手可负担多次消耗/二次展示；
  - 3 张：上手至少 1 张概率最高，但第二/三张的边际收益递减（见上表逐卡 k1/k2/k3）；手卡超量同卡不额外增加终场能力，仅增加重复上手时的动作冗余。
- 未抽到组件（仅填充卡）时 expand=0；抽到并消耗后，若模板需要从卡组取用（检索/堆墓/融合素材/特召），还需 x-h>=d；替换掉某组件会同时改变上手与剩余牌组两侧概率（见 `replacement_opportunity.csv`）。
- 注意: 本指南未完成人类推荐比例对照（冻结后另行执行）。

