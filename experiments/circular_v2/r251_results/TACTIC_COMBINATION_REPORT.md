# 战术组合与跨系列联合发现（P0 IX/XI、P1 XI–XIII）

## 已证明的部分

- 抽象层：`oracle.py`/`hypergraph.py` 的 27 个场景覆盖了战术组合的核心形态——共享资源（F/U/N/O）、联合不可达（P）、少起手多目标（Q）、资源循环（V）、同动作双贡献去重（W）。
- 能力画像 `caps_state.profile/pareto_vectors` 支持多目标联合终态（`meets`），可对“多阻抗”“阻抗+削手”等组合目标判定。
- 真实卡：斩机五卡手牌的正向搜索达到 `impedance 1 + removal 1 + discard 1` 的同一终态（拉普拉斯），真实引擎验证；耀圣单卡手牌上限达到 `impedance 1 + removal 1 + discard 1` profile。
- 跨系列：setcode 16-bit lane 解析 + `actions.providers` 可按能力/资源在池内查提供者；耀圣/宣告者 setcode 分组计数 `{472:10, 462:5, 4119:2}` 已可计算。

## 未完成

- 真实卡上的多卡组联合反向规划（“两个目标各自可达、联合不可达”的真实实例）未求解。
- 小战术组合（1/2/3 卡起手可形成的小 combo）的独立发现与计数未做。
- 真实跨系列 combo（斩机+耀圣、魔女的一击+提供者等）未做自动搜索与引擎验证。
- 未做 `S(G1,G2)=K(G1)+K(G2)-K(G1 AND G2)` 的真实卡数值观测。
