# 数量优化数据准备（R25.10.2 P11）

- 预算: `{"expansions": 300, "time_limit": 6.0}`
- 跨数量缓存: `{"applicability_key": "(pool.base, cid) -> static_card_caps", "count_independent": "卡牌动作/能力与投入数量无关，数量只改可用副本", "observed_cache_hits": 199061, "observed_cache_misses": 90}`
- 本实验不使用任何人类投入比例/人工排序启发式。

## 数据结构接口

- `HandCapability`: deck_id+hand -> status/tags/units/stats
- `RouteRequirement`: route -> hand/deck/extra/normal/hopt/locks
- `CardContribution`: card+hand -> gained/lost tags and unit deltas
- `ReplacementResult`: target_in_hand.json 中的替换/重分配结果
- `ResourceCounterfactual`: remaining_resource.json 中的资源禁用结果
- `InterruptionOutcome`: interference.json 中的窗口与重排结果
- `TerminalCapability`: terminal_capability.json 中的多维能力向量

## k=0..3 局部实验摘要

| 组件 | 手牌 | k=0 标签/状态 | k=1 | k=2 | k=3 | 非单调 |
|---|---|---|---|---|---|---|
| 98567237 刻魔的咏圣 | H_rich | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | True |
| 98567237 刻魔的咏圣 | H_one_wei | []/EXHAUSTED_COMPLETE | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | False |
| 60764609 刻印群魔的刻魔锻冶师 | H_rich | ['grave:bounce', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | False |
| 60764609 刻印群魔的刻魔锻冶师 | H_one_wei | ['grave:bounce', 'value:followup']/EXHAUSTED_COMPLETE | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | False |
| 97651498 魔轰神 路里 | H_rich | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | False |
| 97651498 魔轰神 路里 | H_one_wei | ['grave:bounce', 'value:followup', 'value:next_turn', 'value:recycle']/EXHAUSTED_COMPLETE | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | False |
| 96576187 光道恶魔 魏丝 | H_rich | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | True |
| 96576187 光道恶魔 魏丝 | H_one_wei | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | False |
| 28803166 红泪之魔 落泪 | H_rich | ['grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | False |
| 28803166 红泪之魔 落泪 | H_one_wei | ['grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/EXHAUSTED_COMPLETE | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | False |
| 19000848 夜明之光 布幽 | H_rich | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | False |
| 19000848 夜明之光 布幽 | H_one_wei | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | False |
| 71593652 天国之乱 | H_rich | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/BUDGET_EXHAUSTED | False |
| 71593652 天国之乱 | H_one_wei | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']/DEPTH_BOUNDED | False |

## 非单调数量效应（逐项列出）

- 98567237 H_rich k0..3: tags=`{'0': ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'], '1': ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'], '2': ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'], '3': ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']}` units=`{'0': {'value:followup': 2, 'value:next_turn': 2, 'value:recycle': 2, 'lock:continuous': 1}, '1': {'value:followup': 4, 'value:next_turn': 3, 'value:recycle': 3, 'grave:bounce': 1}, '2': {'value:followup': 4, 'value:next_turn': 3, 'value:recycle': 3, 'grave:bounce': 1}, '3': {'value:followup': 4, 'value:next_turn': 3, 'value:recycle': 3, 'grave:bounce': 1}}`
- 96576187 H_rich k0..3: tags=`{'0': ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'], '1': ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'], '2': ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'], '3': ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']}` units=`{'0': {'grave:bounce': 1, 'value:followup': 3, 'value:next_turn': 2, 'value:recycle': 2, 'lock:continuous': 1}, '1': {'value:followup': 4, 'value:next_turn': 3, 'value:recycle': 3, 'grave:bounce': 1}, '2': {'value:followup': 4, 'value:next_turn': 3, 'value:recycle': 3, 'grave:bounce': 1}, '3': {'value:followup': 4, 'value:next_turn': 3, 'value:recycle': 3, 'grave:bounce': 1}}`

## 限制

- k 是同一固定 40 张底座中某组件副本数；若固定手牌含该组件超过 k 张，超出部分替换为中性填充卡以保持手牌合法（实际手牌见 grid 记录）。
- 非单调条目同时可能受手牌替换与预算截断影响，不能只归因于副本数量。
- 预算有限时状态/标签差异只能作为下一轮真实数量搜索的输入特征，不能直接当最终最优投入数。
