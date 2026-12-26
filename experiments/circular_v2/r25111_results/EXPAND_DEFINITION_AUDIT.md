# Expand 判据审计（R25.11.1 P0）

## 定义链

r2511/routes.solve_one records every HS.solve_hand terminal state including the initial state; compile_template keeps its depth=len(steps); eval_lib sets expanded = depth>0 and conditions.feature_mask emits condition 'expand' whenever expanded is true; the CountModel treats condition 'expand' like any other mask bit.

'expand' is true for any valid template with at least one recorded solver step: a bare normal_summon of an otherwise unused monster, a discard/cost-only action, a search with no follow-up, a link_summon with no usable effect, or an activation that returns to an equivalent state all satisfy it. It is not a criterion of useful development.

For every component hand multiset the solver's first action layer includes normal_summon/activation if the card is legal, so max expand over budget B tracks probability of drawing at least one component; the reported max equals 1-C(40-B,5)/C(40,5) for B=1..18 because every single component hand can perform some depth>=1 step in the universal deck (or after link/effect).

## 单卡孤立探测（牌组仅有该卡1张 + 填充卡；起手=该卡+4填充）

| 卡 | status | 非空路线数 | 路线类型 |
|---|---|---|---|
| isolated_A_duanzao | EXHAUSTED_COMPLETE | 0 | none |
| isolated_B_yongsheng | EXHAUSTED_COMPLETE | 0 | none |
| isolated_C_lurrie | EXHAUSTED_COMPLETE | 2 | normal_summon_only,normal_summon_then_link |
| isolated_D_wei | EXHAUSTED_COMPLETE | 2 | normal_summon_only,normal_summon_then_link |
| isolated_E_luolei | EXHAUSTED_COMPLETE | 2 | normal_summon_only,normal_summon_then_link |
| isolated_F_buyou | EXHAUSTED_COMPLETE | 1 | normal_summon_only |
| isolated_G_tianguo | EXHAUSTED_COMPLETE | 0 | none |

## 结论

expand is downgraded to a debug/existence statistic; it must not be used as the primary objective for construction optimization. Reports from R25.11 that used expand as a proxy are reclassified accordingly.

