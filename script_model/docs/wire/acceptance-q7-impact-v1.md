# Q-§7 在逐脚本验收中的判定影响（v1，只读分析）

2026-11-18。现有 `acceptance.py` 把实例 `no_record` 原因
`effect_key_without_records` 当作真实缺口（`blocked`）。这些实例是公共库返回效果
（Q-§7，裁决未定）。本片只计算「若按待裁定处理」的判定变化，**不改 acceptance 逻辑**。

## 1 实测（`[沿用]` acceptance4 快照，full9）

输入：`acceptance4/scripts.jsonl`（13,224 卡；delivery full9；run `fpc9_asm2`），
证据 `acceptance-q7-impact-v1.json`（SHA-256
`eed4df03ef91729d72a2c4f83b263d222bc2ed7427695674162bfdab3a49b833`，双跑相同）。

| 项 | 值 |
| --- | --- |
| 当前 `blocked` 卡 | **136** |
| 其中「仅 Q-§7 原因」 | **136** |
| 其中其他原因 | **0** |
| 若 Q-§7 按待裁定处理 | `accepted_unverified` **136**（全部仍有 `receiver_grounded_only`） |
| 替代总判定 | blocked **0**／accepted_unverified **13,181**／accepted_clean **43** |

即：当前 blocked 面**全部**是 Q-§7 的判定口径造成的，不是独立缺陷集合。
`accepted_unverified` 仍不是「已验收」；它只表示无矛盾但有字段未判。

## 2 方案与影响（供裁定；不代选）

| 方案 | 动作 | 影响 |
| --- | --- | --- |
| A 按待裁定处理 | 把 `effect_key_without_records` 加入 acceptance 的 pending 原因 | blocked 136→0；`script_model/wire/tests/test_acceptance.py::test_effect_key_gap_blocks` 的预期需同步改；验收口径变更 |
| B 维持 blocked | 不改 | 这 136 卡继续显示为缺口，尽管 Q-§7 未决 |
| C 单列第三类 | 新增 `pending_ruling_blocked`，既不算缺陷也不算通过 | 需改判定枚举与汇总；报告更细 |

## 3 本批不表示什么

- **不表示这 136 卡已通过**：替代判定是 `accepted_unverified`，仍含未判字段。
- **不表示 Q-§7 已裁定**：只量化口径影响。
- **不表示 acceptance4 是当前实时状态**：快照沿用；生产/账本变化后须重跑。
- **不表示其他裁定（ABI、Q7、Q8 等）已解决**。
- **不表示全池验收**。

## 4 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.acceptance_q7_impact \
    --scripts .git/pi-semantic-goal/runs/acceptance4/scripts.jsonl --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
