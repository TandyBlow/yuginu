# ⑤ 最小评分接线：V2 → 评分输入映射差异报告

- 申明：最小接线仅覆盖 LP_RECOVER/DESTROY/SEARCH 三类动作原子；text_missing_wired=范围内缺失（缺口信号）；text_unwired 只列出不判缺失；base_value 归评分层不随映射移植。

## c12021072

- matched：['LP_RECOVER']；v2_only：[]
- 范围内缺失（已接线类别文本有而 V2 未检出，缺口信号）：[]
- 文本侧未接线原子（只列出不判缺失）：['BATTLE_DESTROY_IMMUNE', 'CHAIN', 'MANDATORY', 'MENTIONS_CARD_NAME', 'SPELL_SPEED', 'TARGETS_HOW', 'TARGETS_OPPONENT', 'TIMING_WORD', 'TRIGGER_ON_SPECIAL_SUMMON', 'TRIGGER_PASSIVE']

| 侧 | 类型 | sub_type | 数量 | 基值/备注 |
| --- | --- | --- | --- | --- |
| 文本 | TRIGGER_ON_SPECIAL_SUMMON |  | 1.0 | 0.0（评分层） |
| 文本 | TIMING_WORD |  | 1.0 | 0.0（评分层） |
| 文本 | MANDATORY |  | 1.0 | 0.0（评分层） |
| 文本 | CHAIN |  | 1.0 | 0.0（评分层） |
| 文本 | LP_RECOVER |  | 1.0 | 0.3（评分层） |
| 文本 | TARGETS_HOW |  | 1.0 | 0.0（评分层） |
| 文本 | TARGETS_OPPONENT |  | 1.0 | 0.0（评分层） |
| 文本 | MENTIONS_CARD_NAME |  | 1.0 | 0.0（评分层） |
| 文本 | TRIGGER_PASSIVE |  | 1.0 | 0.0（评分层） |
| 文本 | TIMING_WORD |  | 1.0 | 0.0（评分层） |
| 文本 | MANDATORY |  | 1.0 | 0.0（评分层） |
| 文本 | CHAIN |  | 1.0 | 0.0（评分层） |
| 文本 | BATTLE_DESTROY_IMMUNE |  | 1.0 | 1.2（评分层） |
| 文本 | SPELL_SPEED |  | 1.0 | 0.0（评分层） |
| 文本 | TARGETS_HOW |  | 1.0 | 0.0（评分层） |
| 文本 | MENTIONS_CARD_NAME |  | 1.0 | 0.0（评分层） |
| V2 | LP_RECOVER |  | None | 300 @c12021072.recop:40 |

## c10532969

- matched：['DESTROY']；v2_only：[]
- 范围内缺失（已接线类别文本有而 V2 未检出，缺口信号）：[]
- 文本侧未接线原子（只列出不判缺失）：['CHAIN', 'LP_DAMAGE', 'MANDATORY', 'MENTIONS_CARD_NAME', 'SELF_REFERENCE', 'SPELL_SPEED', 'TARGETS_HOW', 'TARGETS_OPPONENT', 'TIMING_WORD', 'TRIGGER_ON_BATTLE_DAMAGE']

| 侧 | 类型 | sub_type | 数量 | 基值/备注 |
| --- | --- | --- | --- | --- |
| 文本 | TRIGGER_ON_BATTLE_DAMAGE |  | 1.0 | 0.0（评分层） |
| 文本 | TIMING_WORD |  | 1.0 | 0.0（评分层） |
| 文本 | MANDATORY |  | 1.0 | 0.0（评分层） |
| 文本 | CHAIN |  | 1.0 | 0.0（评分层） |
| 文本 | DESTROY |  | 1 | 2.0（评分层） |
| 文本 | LP_DAMAGE |  | 1 | 0.5（评分层） |
| 文本 | SPELL_SPEED |  | 1.0 | 0.0（评分层） |
| 文本 | TARGETS_HOW |  | 1.0 | 0.0（评分层） |
| 文本 | SELF_REFERENCE |  | 1.0 | 0.0（评分层） |
| 文本 | TARGETS_OPPONENT |  | 1.0 | 0.0（评分层） |
| 文本 | MENTIONS_CARD_NAME |  | 1.0 | 0.0（评分层） |
| V2 | DESTROY |  | None | tc @c10532969.operation:28 |

## c1050684

- matched：['SEARCH']；v2_only：[]
- 范围内缺失（已接线类别文本有而 V2 未检出，缺口信号）：[]
- 文本侧未接线原子（只列出不判缺失）：['CHAIN', 'FREQUENCY_RESTRICTION', 'FROM_HAND_ACTIVATION', 'MANDATORY', 'MENTIONS_CARD_NAME', 'ONE_TIME_USE', 'TARGETS_HOW', 'TIMING_WORD', 'TRIGGER_IGNITION']
- 粒度差：SEARCH: 文本侧 type=SEARCH_ARCHETYPE（接线未细分，基值按评分层子类计）

| 侧 | 类型 | sub_type | 数量 | 基值/备注 |
| --- | --- | --- | --- | --- |
| 文本 | FREQUENCY_RESTRICTION |  | 1.0 | 1.0（评分层） |
| 文本 | TRIGGER_IGNITION |  | 1.0 | 0.0（评分层） |
| 文本 | TIMING_WORD |  | 1.0 | 0.0（评分层） |
| 文本 | MANDATORY |  | 1.0 | 0.0（评分层） |
| 文本 | CHAIN |  | 1.0 | 0.0（评分层） |
| 文本 | SEARCH_ARCHETYPE |  | 1 | 1.8（评分层） |
| 文本 | TARGETS_HOW |  | 1.0 | 0.0（评分层） |
| 文本 | ONE_TIME_USE |  | 1.0 | 0.0（评分层） |
| 文本 | FROM_HAND_ACTIVATION |  | 1.0 | 0.0（评分层） |
| 文本 | MENTIONS_CARD_NAME |  | 1.0 | 0.0（评分层） |
| V2 | SEARCH |  | None |  @c1050684.activate:23 |

