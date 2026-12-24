# POLICY_FAIRNESS_REPORT (R21)

## 1. Public-information decision interface

`r21/policy.py::choose_action(observation, legal_actions, own_deck,
tactic_library, action_history, search_budget=0, policy_seed=0, *,
memory=None, original_map=None, selection="coverage", tactic_stats=None,
tactic_mass=None, viewer=1)` is the public interface. The observation is the
strict public observation from `r19/fairness.public_observation_strict` plus a
masked prompt from `sanitize_prompt_legal`; `legal_actions` are masked choice
views; `own_deck` is `{main: {code: count}, extra: {code: count}}`;
`action_history` is the executed public action list.

Visible to the policy: own hand, own deck counts, public field/grave/banish,
revealed cards, phase/turn, current legal actions, executed history. Not
visible and never read by `PublicPolicy`: future main-deck order, opponent
unknown hand/facedown, opponent hidden extra cards, RNG state, source answer
route, hidden world hashes, cache keys.

The policy is deterministic in public state. `search_budget` is reserved and
ignored (no simulation in this version); `policy_seed` is accepted for API
compatibility and does not alter decisions (see RNG isolation test). The
policy never calls `semantic_replay` or any rollback mechanism.

## 2. Lockstep hidden-world tests

`r21/fairness.py` runs two live `ArenaRunner`s in lockstep on hidden worlds
whose visible state is identical. Two practical fixes were required:

- `r17.backend.activate_core(runner.session.core)` before every operation on
  each runner (the DLL has global callbacks; without activation two live
  runners corrupt each other's snapshots).
- Observations and labels are canonicalised over non-observable hand/extra
  order (`canonical_obs`, `norm_action_label`), and prefixes are replayed with
  refreshed prompt hashes (`replay_prefix_labels`) since raw `ph` hashes
  include hidden hand payloads.

Hidden worlds tested: `deck` (swap unseen main-deck cards at positions 6/7),
`opp` (swap opponent hidden hand cards 0/39), `extra` (swap own extra deck
order). Matrix: 4 seeds (5010, 5011, 5019, 5027) x (deck/opp/extra) full-turn
locksteps, plus 18 mid-route prefixes for seed 5010 across distinct viewer
prompt names and deck/opp swaps.

Results (`r21_results/fairness_lockstep_r21.json`):

- 30 cases, **30/30 leak-free** (zero action mismatches).
- 1,226 policy actions and 1,826 engine steps compared before stopping
  (policy version `r21-public-v3`; the v1/v2 runs also gave 30/30 leak-free,
  v1 had 1,225 actions).
  - full_turn: 12 cases, 785 actions, 1,194 steps, 3 cases reached an
    observable hidden-world difference and stopped there.
  - mid_route: 18 cases, 440 actions, 632 steps, 8 cases reached an observable
    difference and stopped.
- Prompts covered: `SELECT_BATTLECMD`, `SELECT_CARD`, `SELECT_CHAIN`,
  `SELECT_EFFECTYN`, `SELECT_IDLECMD`, `SELECT_PLACE`, `SELECT_POSITION`,
  `SELECT_SUM`, `SELECT_YESNO` (covers draws/search effects/random selection
  through engine prompts, opponent chain windows, mid-combo choices and
  attack declaration via `SELECT_BATTLECMD`). Prompt types not observed in
  these routes (`SELECT_OPTION`, `SELECT_TRIBUTE`, `SELECT_RELEASE`,
  `SELECT_UNSELECT_CARD`) remain untested by lockstep.

## 3. Policy selection rules and dynamic switching

`selection_order` supports four deterministic, training-only rules:
`first`, `coverage` (static hand-clause mass), `empirical` (R20 audit
successes/trials with Laplace smoothing), and `shared_prefix` (mean shared op
prefix with other matched tactics). Ties break deterministically by IDs.

- Functional switching test: a synthetic two-tactic library where the active
  tactic mismatches the current prompt is marked dead, the policy increments
  `switches`, and picks the next live tracker's matching op; afterwards it
  falls back to public ordering.
- Online switch is forward-only: real P5 execution records `switches`,
  `plan_actions`, `fallback_actions`; no rewind API exists.
- Shared-prefix structure (`policy_analysis.json`): 29 tactics, 406 pairs; all
  406 pairs share at least one leading op (mostly initial forced/auto steps),
  mean shared prefix 4.764 ops, maximum 81 ops (near-duplicate routes, e.g.
  `T_487818d888b57865` / `T_812cc185c2552877` with 81 shared ops). Per-tactic
  ops lengths 59–141. This shared structure is the basis of the
  `shared_prefix` selection rule, but selection comparison on 20 diagnostic
  seeds (`selection_comparison_r21.json`, v3) gave identical outcomes for
  first/coverage/empirical/shared_prefix on each R21 deck (yaosheng 5/20,
  zhanji 1/20) because each matched hand had only one matching tactic; a
  difference between selection rules requires ambiguous hands, not present
  in that sample.
- Real switching statistics from 420 P5 evaluations in `revaluation_records.json`
  (14 decks x 30 seeds, policy v3; `policy_analysis.json`): 50 wins, 44 records
  with at least one matched tactic; 5 records had `switches > 0` and all 5
  lost (0 switched wins; 50 no-switch wins); 3,202 plan actions and 35,394
  fallback actions. Frozen acceptance P5 records (3,200 = 8 decks x 300 main
  + 8 x 100 secondary): 517 wins, 459 matched, 16 switched records (0.5%)
  with 2 switched wins and 14 switched losses, 515 no-switch wins, 37,875
  plan actions, 259,963 fallback actions, mean 0.33 s, mean route length 138.
  Switching is rare; it occurs on 2 winning paths in acceptance but without a
  paired control the causal contribution is not isolated. Fallback ordering
  dominates actions on unmatched hands (and explains the extra zhanji
  fallback wins on `matched=0` hands).
- Fallback loop defect and fix: the v1 fallback ordering could repeat the same
  legal label indefinitely on unmatched Zhanji hands (cycle
  `spsummon:c68934651 -> unselect_pick -> cancel` repeated to `PROMPT_LIMIT`;
  observed in `zhanji_diagnosis.json` S4–S9). v2 capped each
  `(prompt, label)` at 2 repeats, which stopped the cycle but also cut some
  productive long fallback combos. v3 instead records the recent fallback
  label sequence in public-history memory and blocks the period of any
  repeating cycle (periods 1–4), with a per-label cap of 4 as a backstop and
  `to_ep/to_bp/no_chain/finish` preference when all candidates are blocked.
  On seed 20043 this changes `PROMPT_LIMIT` (300+ actions) to `TURN_CHANGED`
  in 244 actions / 0.26 s. No hidden information is involved.

## 4. Fairness protocols and cache isolation

- Shared DB (protocol A): all decks are matched against the identical
  normalized library (`r21/library.py`, 29 tactics, clauses + parametric ops,
  `library_sha` recorded); no deck-specific answers.
- Independent DB (protocol B): each deck gets the same discovery budget on
  training seeds 20001..20032 (`r21/cross_eval.py`), producing per-deck
  dedicated libraries; outcomes are reported in `POLICY_CROSS_EVALUATION.md`.
- Unified evaluator (`r21/evaluate.py`): modes P0–P6 share the same seed,
  opening, root prefix and verification. Cache keys include `eval_version`,
  `engine_version`, deck sha, opponent sha, seed, mode, library sha/params,
  selection, policy version, and tactic-stat sha for P5. Old cache entries
  without the version (including an earlier P1 signature bug) are ignored.

## 5. Online no-rollback and RNG isolation tests

`tests/test_r21.py::test_online_policy_has_no_rollback` monkeypatches
`r19.fairness.semantic_replay` to raise and still runs a full P5 turn on
seed 5010 (no rollback path invoked).
`test_policy_rng_isolation_and_selection` checks identical decisions across
`policy_seed` and `search_budget` changes, and deterministic ordering for all
selection modes. `test_multi_decision_hidden_consistency` re-runs a functional
lockstep and checks the artifact summary (30/30 leak-free, >=1000 actions).

## 6. Known limitations

- The policy performs no simulation; `search_budget` is reserved. Independent
  sampling from known deck composition is not implemented yet.
- Real switching was observed 16 times in 3,200 acceptance P5 records (2 wins,
  14 losses) and 5 times in 420 revaluation records (0 wins); more ambiguous
  hands or paired switching ablations are needed before judging the switching
  rule causally.
- Lockstep covers prompts encountered by the 4 seeds/18 prefixes above; unseen
  prompt families need future coverage.
- On unmatched hands, P5 fallback ordering was changed in v2 to break
  repeated-label cycles and in v3 to cycle detection over recent public
  history (plus per-label cap 4). Some hands may still explore distinct labels
  and hit `max_steps` (`PROMPT_LIMIT`). v3 acceptance/re-evaluation reports
  the post-fix statuses.
- Extra-deck order can change engine material-selection prompts (audit record
  zhanji seed 5071, see `R20_EXECUTION_AUDIT.md`), so one plan is not invariant
  under extra-order swap.
