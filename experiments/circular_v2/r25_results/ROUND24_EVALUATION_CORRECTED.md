# ROUND24_EVALUATION_CORRECTED

## 范围与冻结保护

- R24 冻结数据未覆盖：`r24_results/` 原文件保持不变；修正结果写入 `r25_results/r24_corrected.json`。
- 使用与 R24 完全相同的自然手牌/种子（seed 20261225）、相同求解器配置（depth=2, budget=60, choice_cap=1）。
- 修正入口：`python -m experiments.circular_v2.r25.r24_recompute`（14.74 s）。

## 修正内容

1. 删除 `effective` 单布尔作为主结论；拆为逐层证据：
   - `p_legal_action`：至少一个合法动作；
   - `p_effect_activation`：实际发动/触发效果；
   - `p_resource_conversion`：发生资源/区域转换；
   - `p_follow_up`：保留手牌/资源或场上有回收；
   - `p_concrete_terminal_capability`：场上/后场/墓地有 V2 提取出的具体阻抗/擦/刨坟/削手/封锁/保护/特殊胜利；
   - `p_hand_interference`：手牌中可用的干扰（条件事件未逐一验证）；
   - `p_direct_win`：明确的特殊胜利脚本；
   - `p_search_incomplete` / `p_known_route_complete`：搜索截断与已知道路完成度分开。
2. 初始手牌、新生成卡、已消耗卡、保留手牌、场上、后场、墓地分别记录；不再以“有效”混合。
3. 概率界审计：原 `any_starter_lower/upper` 只是静态 starter 标签覆盖率，重命名为 `static_starter_label_coverage` / `static_starter_or_conditional_coverage` / `static_two_starters`，并标注 `label coverage only; inclusion into true startup not proven`。

## 修正后的聚合结果（自然手牌）

| 卡组 | n | legal | effect | resource | follow | concrete terminal | hand interf | direct win | old effective | old eff 但无 concrete terminal | mean max concrete imp | mean max hand interf |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| zhanji | 100 | 1.00 | 0.88 | 1.00 | 1.00 | 1.00 | 0.96 | 0.00 | 1.00 | 0 | 0.94 | 1.97 |
| yaosheng | 100 | 1.00 | 0.98 | 1.00 | 1.00 | 0.86 | 0.81 | 0.00 | 0.99 | 13 | 1.01 | 1.82 |
| hero | 20 | 1.00 | 0.90 | 1.00 | 1.00 | 0.95 | 0.40 | 0.00 | 0.90 | 1 | 0.00 | 0.40 |
| icebarrier_built | 20 | 1.00 | 0.95 | 1.00 | 0.90 | 0.95 | 0.15 | 0.00 | 0.95 | 1 | 0.30 | 0.15 |
| fiendsmith | 20 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.10 | 0.00 | 0.95 | 0 | 0.95 | 0.10 |
| labrynth | 20 | 1.00 | 0.95 | 1.00 | 1.00 | 1.00 | 0.40 | 0.00 | 1.00 | 0 | 0.50 | 0.45 |
| floowandereeze_built | 20 | 1.00 | 0.80 | 1.00 | 1.00 | 1.00 | 0.25 | 0.00 | 0.95 | 0 | 0.75 | 0.25 |
| dogmatika | 20 | 1.00 | 0.80 | 1.00 | 1.00 | 1.00 | 0.55 | 0.00 | 1.00 | 0 | 0.90 | 0.65 |
| vs | 20 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.65 | 0.00 | 1.00 | 0 | 0.00 | 0.85 |

关键修正：Yaosheng 旧 `effective` 0.99 中有 13/100 在没有具体终场能力时被判有效；修正后 concrete terminal 0.86。Zhanji 旧 `effective` 1.00 的 mean max concrete impedance 仅 0.94（旧布尔主要由资源/动作/攻击力类谓词撑起），不能再把“valid/effective”解释为有终端阻抗。

## 引擎重放修正

- `engine_replay_v2.json` 与 `replays_v2/` 保留每次 offer/chosen、chain 激活/结算、原路线/替代路线。
- 11 个手牌全部有抽象计划；原策略成功 6/11（16 个动作匹配，7 个缺失）；替代路线成功 8/11（20 匹配，3 缺失，4 处类型重映射）。提升来自同卡号实体/顺序与类型映射（如 yaosheng deterministic、deck_targets、hero natural_0）。
- 重放策略区分：`original` 严格计划顺序（允许后置顺序匹配但记 out_of_order），`alternative` 允许同 cid 类型重映射。
- 局限：引擎重放只覆盖 11 个手牌，不是全池；重放成功不等于完整规则终场。

## 反例与限制

- 手牌干扰（如灰流丽）只有可用窗口假设，未逐事件验证。
- 静态层（V2/AST）不等于引擎确认；`p_direct_win=0.0` 只是当前搜索手牌/深度未出现特殊胜利卡，不是全池不存在。
- 概率重命名不把静态标签覆盖率解释为真实起手上界。
