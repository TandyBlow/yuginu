# ROUND 15 REPORT

All experiments are in `experiments/circular_v2/r15/`. Generated results are in
`experiments/circular_v2/r15_results/`; resumable reference chunks are cached in
`experiments/circular_v2/r15_cache/` (not committed). No human card-strength
score, hand-made synergy table, neural training, or full Yu-Gi-Oh AI was used.
The virtual testbed is the R15 extended MiniDuel with an exact finite-horizon
DP solver and an independently implemented sound interval solver.

## Direct answers to 16 questions

1. **Corrected R14 counterexample count:** old 8, corrected **24** (+16), after
   checking both directions of every unordered pair; full audit in
   `ROUND14_STATISTICS_CORRECTED.md`.
2. **Intervals correct in all enumerated states:** yes. 18,315 graph checks over
   53/80/200 states × 5 policy profiles × budgets 0..100 plus full solves, and
   two opening decks (88 and 121 opening states, 635/1020 nodes) give 0
   violations and 0 full mismatches. The 20-comparison truth set also has 0
   wrong decisions (`soundness_ok=True`).
3. **Can a swap be proven beneficial without full solve?** Yes when the
   interval bounds exclude zero: at 75%/80%/90%/99% node budgets, 2/6/14/15 of
   20 directional comparisons are proven with 0 wrong; at 50% and below none are
   decided because unexpanded opening states contribute conservative `[0,1]`.
   Shared-state refinement also proves exact equality at zero budget when the
   canonical state and remaining decks are equal.
4. **Paired savings vs independent solve:** exhaustive paired test gives
   variance `0.096914` vs independent `0.488025` (**5.036×** variance ratio),
   marginal error 0.0, 96/720 merged trajectories (13.33%) with equal outcomes.
   Monte Carlo 3000 samples: paired variance ratio **4.966×** vs independent and
   **1.884×** vs naive sorted same-seed; paired correlation 0.799 vs 0.005
   independent; 0 merged mismatches.
5. **Shared-state reuse:** canonical GY/deck/banish equivalence saves 46/1390
   states (3.3%) for `starter->draw2`, 147/1112 (13.2%) for
   `starter->starter2`, and 432/864 (50.0%) for inert `blank->brick`. Cache hit
   rates 30–34%; wrong-reuse counterexample (same visible zones, remaining deck
   `big` vs `blank`) has exact W 1.0 vs 0.0 while the naive visible key merges
   them. Timing savings are noisy on such short solves (-1% to +36%); state
   counts are deterministic.
6. **Accuracy/coverage at 10%/1%/0.1%:** 0/20 decided, total coverage 0, with 0
   wrong proofs and interval coverage 1.0; speedups vs measured full solve are
   7.2×/18.5×/23.9× (time 0.17/0.067/0.052s). This is an honest negative result:
   conservative unknown-state mass prevents useful decision at low budgets;
   decisions start at 75% budget (2/20) and reach 14/20 at 90%, 20/20 at 100%.
7. **Builder improves from random bad deck:** five random starts
   (initial W 0.62/0.32/0.00/0.41/0.26) all reach W=1.0; fixed starts also:
   low-win 0.41→1.0, copies-3-heavy 0.0→0.9, single-tactic 0.68→1.0, diverse
   0.72→1.0, existing-strong 0.66→1.0.
8. **Distance to global optimum:** 9/10 jobs hit the global optimum W=1.0
   (rank 1); copies-3-heavy is a single-swap local optimum at W=0.9, rank 18,
   gap 0.1. Mean candidate evaluations 134.9/1428 = **9.45%** of the legal pool
   per run (aggregate 94.5% summed over all 10 runs).
9. **Single-swap misses multi-card synergy:** yes for copies-3-heavy,
   `{big:3,res:3}` is single-swap optimal at 0.9 while the optimum needs a
   distance-5 move to a burn/draw deck. Also in the synergy pool, both `syn_a`
   and `syn_b` individually lower W but together raise it.
10. **Discovers individually harmful together-beneficial components:** yes in
    the reference pool there are 5 strict witnesses; e.g. D
    `{big:3,burn2:2,starter:1}` W=0.80, adding either `syn_a` or `syn_b` alone
    replaces a big and lowers W to 0.74, while adding both raises W to 1.00
    (interaction `I=0.32`). The dedicated counterexample pool has 3 good pairs
    (`syn_a+syn_b`, `pair_a+pair_b`, `catalyst+reactor`).
11. **Decides same-name copy counts:** yes from exact ranking: `burn2` best at
    copies 2 or 3 (W 1.0 vs 0.9/0.88 at 0/1), `draw2` best at 1–3 (1.0 vs 0.91
    at 0), `starter/big/res/neg/syn_a/syn_b` best at 0 for W=1.0; top deck uses
    `big:1,burn2:3,draw2:2`.
12. **All-different/non-traditional strong decks:** 11 decks tie at W=1.0;
    distinct supports include `{big,burn2,draw2}`, `{burn2,draw2}` (only 2 card
    names), `{big,burn2,draw2,res}`, `{burn2,draw2,neg}`, `{burn2,draw2,res}`.
    No diversity reward or duplicate penalty was added.
13. **Different opponents cause different directions:** yes, but weakly:
    6 opponents produce 2 distinct optimal decks and a 5-deck Pareto front.
    Aggressive `{big:2,burn2:3,res}` gets vector `(1.0, .925, .79, 1.0, .925,
    .79)`; robust `{big:3,res:3}` is flat 0.9 against all six. Holdout
    `heavy_interference` separates distribution optimum 0.79 from robust 0.90.
    Pairwise correlations are high 0.83–1.0, so the six opponents are not fully
    behaviorally distinct (limitation).
14. **Build around weak target and quantify opportunity cost:** yes. Free,
    forced-≥1-target and reachable-route optima all use 2 target copies:
    `{core_a,core_b:2,core_search,target:2}` W=0.8333, P(resolved)=0.3333,
    opportunity cost 0. For q=0.35/0.40 the best W=0.80 with
    `{core_a:2,core_b:2,target:2}`, P(resolved)=0.40, cost **0.0333**; q=0.5 is
    infeasible (max P=0.40). Causal target-card influence is 0.258–0.267;
    P(win|resolved)=1.0; no target bonus in objective.
15. **Real Yu-Gi-Oh transfer bottleneck:** no real battle/win-outcome model.
    `choice_filter.py:56` defaults `allow_battle=False`; R13 `PlanPolicy._idle`
    returns `to_ep/to_bp` and does not attack; planner/verifier proves route
    activation/replay (L0–L6), not damage, lethal, or next-turn threat. Frozen
    F5/K/R_H are setup/coverage metrics, not win rates. Live 2-seed smoke
    re-ran all 6 variants with 2/2 verified; real paired swaps/shared-state
    reuse/lethal search remain unimplemented.
16. **Research value for full 40-card auto-build:** the combination of exact
    finite-horizon DP, sound intervals, paired CRN, and canonical state reuse
    is useful as a verifier/oracle and for certified local comparisons, but on
    40 real cards the bottleneck is state explosion plus the missing battle /
    lethal / threat / win-outcome layer, not deck-search effort alone.

## A. Background

R14 reported that several tactical metrics had counterexamples against
finite-horizon win rate. R15 first fixes the statistics, then builds an exact
reference solver, independently validated interval bounds, paired
counterfactual comparisons, incremental reuse, budget accuracy tests, and
small-scale automatic deck construction. The virtual pool was deliberately kept
small (8 cards, 6-card decks, cap 3 = 1428 legal decks) so every claim can be
checked by exhaustive exact solve.

## B. R14 statistics correction (P0)

See `ROUND14_STATISTICS_CORRECTED.md`. Summary: direction asymmetry fixed
(8→24); tie handling at `tol=1e-9`; `visible_ca` matched to the same target
config (adversarial Spearman rho -0.662→-0.525, 68/91→63/91 opposite);
`interruption_drop` renamed to opponent-policy gap; `true_win_public_minimax`
misnomer documented; horizon-unresolved separated from draw in R15; frozen
`r14_results/` untouched. Regression test verifies input-order invariance.

## C. Exact reference solver (P0)

`ref_cards.py`, `ref_state.py`, `ref_zones.py`, `ref_resolve.py`,
`ref_actions.py`, `ref_policy.py`, `ref_solver.py`, `ref_scenario_defs.py`,
`ref_scenarios.py`. R15 adds banish, bounce, revive, delayed SS, lock-draw
self-restriction, HOPT, pair/catalyst/reactor/target/core cards, double-burn rule
draw, and separate outcomes `(p_self_win, p_opp_win, p_draw, p_unresolved,
p_target_resolved)`. Horizon unresolved has winner=3 and contributes 0 to win
rate, not a loss. 27 fixed scenarios + 3 opening scenarios cover combat,
effect damage, special victory, deck-out, draw/search, SS, single/double neg,
destroy/banish/bounce, GY payoff, delayed payoff, self-restriction, HOPT,
multi-card synergy, alternatives, bricks, duplicates and opponent policies.
All 30 outcome vectors sum to 1 (rule draw separate from unresolved).

**R14 regression:** `r14_regression.py` re-evaluates the original 14 R14 decks
under both `greedy_vs_random` and `greedy_vs_own_win_max` (28 configs) and
matches all frozen R14 true outcomes within 1e-6 (`all_match=True` after
restoring exact R14 greedy priorities for burn2, destroy, search_start and
battle-damage tie-break; the first audit caught 4 small mismatches).

## D. Information/action policy groups

`hidden_info.py`. Policy groups measured on
`deck0={draw2,starter,destroy,big,search_start}` vs
`deck1={res,burn2,core_b,neg,starter}`, hand 2, horizon 3, LP 2000, opponent
full-state minimax:

- A random legal actions: W=0.0606, unresolved=0.3597.
- B public-information greedy: W=0.2400; 10 public info sets over 100 opening
  states; **0 inconsistent info sets** (identical action for indistinguishable
  states).
- C full-state optimal: W=0.3200; full-state optimal uses hidden opponent hand
  and chooses different actions in **2/10** public info sets (e.g.
  `draw2/starter`, `draw2/search_start`), so it is not a valid public-info
  policy.
- D hidden-information experiment: opening belief-state single-action
  aggregation picks one action per public info set with value 0.3200, matching
  the full-info opening value and beating greedy 0.2400; regret vs full-info
  opening 0.0. (Caveat: continuation values in this belief calculation use
  full-state optimal values; it is a one-step information-set test, not a full
  sequence-form LP.) Random legal is the weakest; public greedy is consistent
  but leaves information value 0.08 on the table.

Optimal/minimax never read future random draws: chance outcomes are averaged
over the current remaining deck multiset via `_combo_dist`, with no draw-order
peeking.

## E. Sound finite-budget interval solver

`interval_core.py` implements `L(s)<=W(s)<=U(s)`: terminal win 1 / other 0;
unexpanded nonterminal `[0,1]`; max node max of L/U; min node min; greedy chosen
action bounds; random uniform average; conservative unexpanded action mass.
Memo caches only complete exact results; budget counts nonterminal expansions
(terminals free). A bug where min nodes had been averaged like random was found
by the truth-set full match and fixed. `interval_validate.py` checks three
reachable-state graphs (`pair_a_b_combo` 53 states / 2915 checks,
`delayed_future_ss` 80 / 4400, `search_and_draw` 200 / 11000) across profiles
`max_vs_min`, `greedy_vs_greedy`, `random_vs_random`, `max_vs_greedy`,
`greedy_vs_random` and budgets 0..100: 0 violations, 0 full mismatches. Opening
decks `open_basic` (W 0.311111, 635 nodes) and `open_combo` (W 0.177778, 1020
nodes) match exact DP and contain exact at every budget.

## F. Paired counterfactual deck comparator

`pair_coupling.py`, `pair_transition.py`, `pair_sim.py`, `pair_exact.py`,
`pair_mc.py`, `pair_interval.py`. Slot-level CRN aligns common physical card
slots, self/opponent permutations, opening hands, opponent deck/hand, first
player, and hash-keyed exogenous randomness; actions are replanned by the
policy for each deck. Removing a duplicate card chooses uniformly among
occurrences so remaining deck order stays uniform. Exact exhaustive test
(720 permutations): marginals match exact DP with max abs error 0.0, exact
Delta=0.055556, 272/16/56/376 transition counts, merged 96/720 with equal
outcomes, variance ratio 5.036×. MC multi-copy search (3000 samples) preserves
marginals, paired delta +0.001333 vs exact -0.005556 (CI covers exact),
variance 0.0707 vs independent 0.3514, ratio 4.966×; naive same-seed sorted
coupling gives only 1.884×; 289 merged trials with 0 mismatches.
`Delta = P(loss→win)-P(win→loss)`; basic bounds `[L1-U0,U1-L0]`, shared-state
intersection with `1-merged_fraction`; all rows contain exact Delta. Fixed-state
inert GY example: canonical equal, zero-budget basic `[-1,1]` refined `[0,0]`.

## G. Incremental solving and shared-state reuse

`state_equiv.py` defines canonical future-equivalence: GY names kept only for
`gy_res`/`big` (observable via revive), banished names inert, `blank`/`brick`
inert in all zones; remaining ordered decks included in the key.
`incremental.py` shares a canonical memo across paired decks and compares to
independent memos: exact outputs match; saved states 46, 147, 432 for the three
pairs; cross-origin hits 12, 39, 42; cache hit rates 31.2%, 30.4%, 34.1%.
Wrong-reuse counterexample: same hand/field/GY/LP/active but remaining deck
`big` vs `blank`; naive visible key equal, canonical key differs, exact W
1.0 vs 0.0. Paired simulation merges inert pairs at step 0 with equal outcomes.
The real 39/40-card equivalent was not executed; this is the virtual analogue.

## H. Adaptive budget allocation

`adaptive_budget.py` + `adaptive_samples.py`: 42 unique opening-state pairs
from 6!×4! permutations; exact Delta 0.0625; full cost 463 nodes. Strategies:
fixed order, random, widest interval, probability mass, decision-relevant,
width-per-cost. At 1.0× full cost widest gives width 0.692 vs fixed 0.996; at
2.0× prob-mass proves the sign correctly with width 0.075, 39/42 samples done;
at 2.5× all samples finish width 0 (spent 1043 due re-solving rework);
decision-relevant stops at 970 nodes with width 0.0958 and proven correct sign.
All intervals contain exact Delta and all proven signs are correct.
`anytime_ci.py`: 600 null trials, 500 looks: naive repeated Wilson false
positive rate 0.2333, fixed final 0.0583, anytime Hoeffding 0.0 (bound holds).
Do not use naive repeated fixed CIs.

## I. Accuracy vs budget against exact truth

`budget_truth.py` + `budget_accuracy.py`: 20 comparisons (8 beneficial, 8
harmful, 4 equivalent) over 504 legal decks with exact optimal/minimax truth.
At 100% budget: 20/20 decided, directional accuracy 1.0, interval coverage 1.0.
At 99/95/90/85/80/75%: decided 15/15/14/10/6/2 of 20, directional coverage
0.938/0.938/0.875/0.625/0.375/0.125, accuracy 1.0 on decided, 0 wrong proofs,
interval coverage 1.0. At 50/20/10/5/1/0.5/0.1%: 0 decided, directional
coverage 0, 0 wrong, interval coverage 1.0; speedups vs measured full solve
1.91/4.20/7.22/12.49/18.50/16.93/23.88×. False accept/reject counts are 0 at all
budgets; no accuracy is claimed by turning unknowns into decisions.

## J. Small-scale true automatic deck building

`autobuild_core.py`, `autobuild_search.py`, `autobuild_run.py`,
`autobuild_analysis.py`, `autobuild_reference_analysis.py`. Pool
`{starter,big,res,burn2,neg,draw2,syn_a,syn_b}`, deck size 6, cap 3, opponent
`{res:2,big:1,burn2:1,neg:1}`, hand 3, horizon 2, LP 2000, objective only W
(exact max/min interval solver; no diversity reward, no duplicate penalty, no
card-strength table). Independent reference enumeration of all 1428 legal decks
with the separate exact DP solver: top W=1.0, 11 decks at top, mean W=0.3649,
min 0.0. Top deck `{big:1,burn2:3,draw2:2}`.

Builder uses single-card local search, sampled two/three-card replacements
with interval pruning (`U<=current L` discards; full re-solve for undecided),
multi-start, and independent starts. Results: 9/10 runs hit W=1.0; copies-3-heavy
(`{res:3,syn_a:3}`) improves 0.0→0.9 and stops at a single-swap local optimum
rank 18 gap 0.1. Random-start seed stability: all 5 final W=1.0, 3 distinct
final decks. Every accepted step logs removed/added cards, before/after interval
bounds, proof kind, paired greedy MC transition counts (total paired diagnostic
trials 560: 116 loss→win, 8 win→loss, 363 both win, 73 both not-win), and
replanning node/memo counts. Interval pruning: sampled two/three-card neighbors
that were pruned by upper bound in most runs; copies-3-heavy pruned 13/32 and
full-resolved/rejected 19/32. Copy analysis: `burn2` self-decides 2/3 copies,
`draw2` 1–3, others 0; strong supports include 2–4 distinct cards and 11 tied
top decks, showing multiple non-identical strong decks. Strict synergy witness
in the reference pool: D `{big:3,burn2:2,starter}` W=0.80 → `syn_a` alone 0.74,
`syn_b` alone 0.74, both 1.00 (I=0.32); 5 witnesses listed in
`autobuild.json`.

## K. Synergy counterexample and search comparison (P2)

`synergy_experiment.py`, `synergy_search.py`. Base deck
`D={big:3,burn2:2,starter}`, fixed replacement slots = two of the three `big`
copies (symmetric common reference card), opponent as in J, exact optimal
minimax W. Explicit counterexample: W(D)=0.68, W(D+A)=0.66 with `A=syn_a`,
W(D+B)=0.66 with `B=syn_b`, W(D+A+B)=0.69, interaction **I=+0.05**; all three
conditions verified. Three-card extension uses inclusion-exclusion
`I3=W(ABC)-W(AB)-W(AC)-W(BC)+W(A)+W(B)+W(C)-W(D)`; with `C=syn_c` I3=-0.01
(all singles lower, triple 0.54), with `C=draw2` I3=+0.10 (C alone beneficial).
Candidate pool of 10 cards, 45 pairs; 3 positive-interaction good pairs:
`syn_a+syn_b`, `pair_a+pair_b`, `catalyst+reactor`; 11 pairs beat base W by W
(but not necessarily positive I). Search comparison at pair budgets:
semantic-guided reaches 3/3 good-pair recall at 3 solves (uses structural
requires/provides metadata), exhaustive needs 45 for 3/3, random mean recall
0.033 at 3 and 0.117 at 5 solves, single-contribution-without-exclusion has
0/3 positive-I recall until 18 solves and 1.0 at 45 (cost 55 including 10
single evals) while finding best W=0.75 at 1 pair solve. Permanently excluding
negative single-contribution cards would miss `syn_a/syn_b`; our method keeps
them searchable. Best pair is `draw2+search_start` W=0.75 (all 45 solves needed
for exhaustive to find it).

## L. Multiple virtual opponents (P2)

`multi_opponent_config.py`, `multi_opponent.py`, `multi_opponent_analysis.py`.
Self pool 7 cards (`starter,big,res,burn2,neg,pair_a,pair_b`), 728 legal decks,
hand 3, horizon 2, LP 2000; six opponents: fast attack, resource grind, heavy
interference, combo, altwin, defensive stall. Per-opponent optima: aggressive
`{big:2,burn2:3,res}` is optimal vs fast_attack (1.0), resource (0.925), combo
(1.0), altwin (0.925); robust `{big:3,res:3}` is optimal vs heavy_interference
and defensive_stall (0.9 each). Only **2 distinct optimal decks**; Pareto front
5 decks; uniform distribution optimum vector
`{fast:1.0, resource:.925, heavy:.79, combo:1.0, altwin:.925, defensive:.79}`
(mean .905, min .79); worst-case robust deck flat 0.9 (mean .9). Holdout
`heavy_interference` trained on the other five: distribution optimum gets
holdout .79 vs robust .90. Pairwise Pearson correlations 0.83–1.0 (fast/combo,
resource/altwin, heavy/defensive exactly 1.0): opponents are not sufficiently
distinct to produce rich cycles; counter-decks show the aggressive optimum's
worst opponent is heavy_interference and robust's worst is fast_attack.

## M. Target-card constrained optimization (P2)

`target_constraint.py`, `target_detail.py`, `target_events.py`; pool
`{target,core_a,core_b,core_search,core_ss,res,neg}`, size 6, cap 2, 357 legal
decks; opponent `{res:2,draw2:2}`, hand 3, horizon 3, LP 2000, exact
optimal/minimax. Free optimum = forced-target optimum = reachable-route
optimum: `{core_a,core_b:2,core_search,target:2}` W=0.8333, P(target resolved)
=0.3333. Max P(target resolved)=0.4 with `{core_a:2,core_b:2,target:2}` W=0.80.
Constraint curve: q≤0.30 → W=0.8333, P=0.3333, opportunity cost 0; q=0.35/0.40
→ W=0.80, P=0.40, cost 0.0333; q=0.5 infeasible. Both selected decks use 2
target copies; `core_search/core_ss` assist but are absent in best q=0.4 deck.
Event details: activation = resolution (main opponent has no neg) 0.333/0.4;
P(win ∧ resolved)=0.333/0.4; P(win|resolved)=1.0; P(win|not resolved)=0.75/0.667;
causal influence replacing one target copy by blank = 0.258/0.267.
Negation contrast (greedy self vs greedy `{res:2,draw2:1,neg:1}`) observed
0 activation/0 resolution because the tested policies did not reach a legal
line before negation/attack; this is a limitation of that contrast, not proof
that negation can never coexist with activation.

## N. Real Yu-Gi-Oh transfer (P3, limited and honest)

`real_transfer.py` reads frozen artifacts and a live 2-seed engine smoke
(`r15_results/real_transfer_smoke/deck_eval.json`). Zhanji: 14 routes, 13 after
extra filter, K=1, starter-copy sweep F5 0/1/2/3 =
0.0/0.125/0.237179/0.337551 (abstract route coverage, not win rate); saved R9
engine outcomes 13 verified with one unsupported fusion (92422871) and one
budget-exhausted card. Yaosheng: r11 12-seed rates original 5/12, program_r9
10/12, expanded_full 11/12; live 2-seed smoke re-ran all 6 variants with 2/2
verified. Witch: core cards/activators; R13 counterfactual A L6 full replay,
B L3 (activation not observed), C L1 (preconditions unverified), D replan
found 4 plans; R11 live verification L0–L6 recorded. Bottlenecks: battle
choices filtered (`allow_battle=False`), R13 `PlanPolicy._idle` never attacks,
no lethal/damage or opponent-next-turn threat solver, frozen route metrics are
not win outcomes; real paired swaps and shared-state reuse were not achieved.
No claim of real 40-card win rate or lethal search is made.

## O. Engineering, CLI, cache/resume

- New package `experiments/circular_v2/r15/` (all `.py` ≤200 lines; checked).
- Independent CLI `python -m experiments.circular_v2.r15.run_r15` with stages
  `r14, r14_regression, ref, interval, hidden_info, paired, paired_mc,
  paired_interval, incremental, budget, adaptive, anytime, autobuild, synergy,
  multi_opponent, target, real`; `--workers`, `--force`, `--resume`, `--out-dir`.
  Custom single-deck mode accepts `--initial-deck`, `--pool`, `--opponent`,
  `--rules`, `--order`, `--horizon`, `--lp`, `--hand-size`, `--budget`,
  `--replacements`, `--seed`, `--target`, `--q` and writes `custom_cli.json`.
- Resume/cache: autobuild exact reference chunks cached under
  `r15_cache/autobuild_ref_chunk_*.json`; `--resume` skips existing stage
  outputs; budget truth cached in `r15_results/budget_truth_set.json`.
- Resource log: full pipeline wall 200.4s, CPU 47.1s (8 workers), parent peak
  RSS 33.3MB (worker peak observed ~200MB during a single-process regression
  run before parallelization); hidden-info stage 1.76s. Node/cache counters are
  stored in each result JSON (`nodes_used`, `memo_size`, `memo_hits`,
  `total_candidate_evaluations`). No MDPro3 install changes, no frozen R14
  artifact overwrite, no `master` merge, no large rebuildable cache committed.
- Tests: `experiments/circular_v2/tests/test_r15.py` (10 tests); full
  `experiments/circular_v2/tests` run: **192 passed** (182 pre-existing + 10
  new). R14 regression artifact confirms 14 decks × 2 configs all match.

## P. Priority accounting and negative results

P0 completed: R14 statistics correction; exact reference solver with separate
outcomes; sound interval solver validated; paired counterfactual math verified
exactly; paired interval bounds. P1 completed: budgeted replacement comparison,
accuracy/coverage tables (with honest zero coverage at low budgets),
incremental reuse, small auto-build vs full enumeration. P2 completed: pair
synergy counterexample and search comparison, multi-opponent Pareto/holdout,
target-constrained optimization curve. P3: real transfer audit and smoke only;
real lethal/battle/paired experiments are blocked and explicitly unresolved.

Key negative results: conservative interval budgets below ~75% decide almost
nothing; single-swap local search can stop 0.1 below optimum; multi-opponent
set has only two distinct optimal decks due correlated objective vectors;
target negation contrast with greedy did not activate; real engine has no
win/battle evaluator; naive repeated fixed CIs inflate false positives to
23.3%.

## Q. Reproducibility

Run `python -m experiments.circular_v2.r15.run_r15 --workers 8` from
`D:\others\yuginu\build\circular-v2-solver`; all result JSONs are in
`experiments/circular_v2/r15_results/`. The full pipeline log is
`r15_results/run_r15_all.log` (local, git-ignored; includes
`R14 regression ... all_match=True` and the full pipeline resource summary).
Combined metrics are in `r15_results/run_r15_summary.json` (full pipeline wall
200.445s / CPU 47.094s / parent peak RSS 33.3MB plus separate hidden-info stage
1.762s). Custom CLI example is in `r15_results/custom_cli.json`.
