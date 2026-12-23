# ROUND 14 statistics corrected (R15 audit)

Artifacts: `experiments/circular_v2/r15_results/r14_statistics_corrected.json`,
`experiments/circular_v2/r15/r14_stats.py`, `r14_ranking.py`.
Frozen R14 files under `r14_results/` were not modified.

## Direct answer

- Old `higher_expansion_more_interruptible` count: **8**.
- Corrected bidirectional count
  (`higher_expansion_lower_adversarial_win_larger_opponent_policy_gap`): **24** (delta +16).
- Cause: old `find_counterexamples` iterated only outer `i < j` and tested
  `fa > fb`, `wa < wb`, `dropa > dropb`. Swapping the deck order gives the reciprocal
  orientation; those 16 cases were skipped. The fixed function checks every unordered
  pair in both directions (or equivalent per-target symmetric keys), with `tol=1e-9`.

## Corrected counts (14 R14 decks, unordered bidirectional pairs)

| category | random opp | own-win-max opp | full-info both max |
|---|---:|---:|---:|
| faster wait4, lower win | 50 | 62 | 59 |
| higher expansion, lower win | 30 | 48 | 43 |
| higher visible CA (same config), lower win | 56 | 63 | 67 |

The "higher expansion + larger opponent-policy gap" category is **24**
(`win_vs_random - win_vs_own_win_maximizing` at fixed greedy self). It is a
cross-opponent-policy gap, not a single-interference causal effect; the misleading
name `interruption_drop` was removed from `duel_analysis.py`.

## Other audit fixes

- Ties excluded using `tol=1e-9`; both metric ties and target ties counted separately.
  `pairwise_agreement` denominator excludes pairs tied on the metric or target.
- `visible_ca` was previously taken from the `true_win_vs_random` config for every
  target. Corrected to same-target matched config. Example adversarial ranking:
  old mismatched Spearman rho `-0.661538` (68/91 opposite), corrected matched
  `-0.525275` (63/91 opposite, misjudgment rate 0.692308). Random corrected
  `-0.349451` (56/91); full-info `-0.608791` (67/91). F3 rhos .417686 / -.154698 /
  .03536; R_H4-lower-better rhos -.198458 / -.504964 / -.392505.
- `duel_analysis.find_counterexamples` and `r14_stats.find_counterexamples_fixed`
  produce the same corrected counts. Reversing input dict order leaves counts and
  items unchanged (regression test `test_r14_counterexample_direction_symmetry_and_swap_invariance`).
- Misnamed `true_win_public_minimax`: frozen R14 actually uses full current state and
  an opponent that maximizes its own win, not a public-information minimizer; note
  kept in definitions and preserved for reproducibility.
- Horizon truncation in frozen R14 was folded into winner=2 ("draw"). R15 keeps
  `p_win`, `p_loss`, `p_draw`, `p_unresolved` separate; horizon-unresolved is never
  counted as a loss.
- `model_waiting` folds unknown waiting into `P_T_infinity`; R14 suite has zero
  unknown, documented but not silently changed.
- Counterexample traces were not paired-seed experiments; no causal claim is made.

## Code and tests

- `r14/duel_analysis.py`: symmetric pair examples, tie handling, explicit
  opponent-policy-gap naming.
- `r14/duel_metrics.py`: matched visible CA, tol=1e-9.
- R15 `r14_stats.py` + `r14_ranking.py`: independent corrected recomputation and
  rankings.
- Regression test: `experiments/circular_v2/tests/test_r15.py`.
