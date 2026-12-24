# JOINT_OPTIMIZATION_REPORT (R21)

Objective: maximize `W(D,T,pi,O,B)` — probability that a legal 40-card deck `D`,
program-discovered tactic set `T`, public-information policy `pi`, fixed
opponent `O` and search budget `B` achieve the round goal (normal going-second
hand, opponent declines optional first-turn actions, win inside viewer's turn
under real engine rules). No card strength scores, no fixed combo targets, no
artifact seeding in any input.

## Data split (strict)

- Discovery seeds: `20001..20040` (40 paired seeds per profile).
- Policy/deck tuning seeds: `20041..20064` (24 paired seeds; disjoint from discovery).
- Diagnostic seeds (R20 historical block, not used for fitting): `6001..6030`.
- Frozen acceptance seeds: `14001+` (see `acceptance_manifest.json`), untouched by this optimization.

## Alternating procedure (`r21/joint_opt.py`)

1. Start from `{profile}_r20_free.ydk` and the shared R20 normalized library
   (`r21/library.py`, 29 tactics with clauses + parametric ops).
2. Search each discovery seed with H1 (400 nodes / 5 s), extract a parametric
   plan from the verified winning route (`r20.discovery_worker`), deduplicate
   into `T_disc` (auto-discovered tactics for this deck).
3. Evaluate every candidate tactic (shared + discovered) with T1 plan execution
   on tuning seeds; keep only tactics with at least one verified plan win
   (`T_exec`, executable-tactic filtering) and union with `T_disc`.
4. Optimize deck counts under `T_opt = T_disc ∪ T_exec` with the R19 static
   coverage optimizer (cap 3, 40 cards, same pool/extra, `max_rounds=2`,
   `use_two_card=False`).
5. Re-run discovery and executable filtering on the new deck, repeat for 2 rounds.
6. Save final deck, tactic library and per-round evidence.

Controls: A = R19 free deck (R19 static optimizer) evaluated under shared DB;
B = R20 free deck under shared DB; C = R20-free/deck optimized with only
confirmed executable tactics (also reported as C r20 deck + executable set);
D = fixed R20 deck, discovered-tactics-only policy (no deck change); E = deck
optimized from shared static library (two rounds); F = full joint loop above.
All controls evaluated with the same P5 public policy (version
`r21-public-v3`) / P2 plan evaluator on the same 24 tuning seeds.

## Results (tuning seeds, 24 paired hands per deck)

| profile | build | online P5 wins | plan P2 wins | notes |
|---|---|---:|---:|---|
| yaosheng | human | 3/24 | 3/24 | shared DB |
| yaosheng | A r19_free | 6/24 | 5/24 | shared DB |
| yaosheng | B r20_free | 10/24 | 11/24 | shared DB |
| yaosheng | C exec-only optimized | 8/24 | 8/24 | executable shared set |
| yaosheng | C r20 deck+exec set | 9/24 | 9/24 | |
| yaosheng | D fixed deck, disc-only | 0/24 | 0/24 | discovered tactics did not transfer to tuning seeds (matched 7, 0 wins) |
| yaosheng | E static shared re-opt | 11/24 | 12/24 | |
| yaosheng | F r21_free | 9/24 | 3/24 | matched 9; P5 won 9 |
| zhanji | human | 2/24 | 0/24 | shared DB |
| zhanji | A r19_free | 4/24 | 3/24 | shared DB |
| zhanji | B r20_free | 5/24 | 3/24 | shared DB |
| zhanji | C exec-only optimized | 5/24 | 3/24 | same deck as R20 (no optimizer move) |
| zhanji | C r20 deck+exec set | 5/24 | 3/24 | |
| zhanji | D fixed deck, disc-only | 2/24 | 0/24 | matched 0; both wins via fallback |
| zhanji | E static shared re-opt | 5/24 | 3/24 | same deck as R20 |
| zhanji | F r21_free | 3/24 | 2/24 | matched 2 / 24 |

All P5 executions terminated by `TURN_CHANGED`/`WIN_SELF` (no `PROMPT_LIMIT`
in v3; the earlier v1 joint artifacts had 20 `PROMPT_LIMIT` on zhanji and
were replaced).

Per-round evidence:

- Yaosheng: round 1 discovered 8 tactics on 8/40 H1 wins (8 new IDs
  `T_disc_*`), 8 executable tactics, optimizer evaluated start 31.7694% static
  coverage and found no improving move (deck unchanged). Round 2 repeated the
  same discovery set (seeds cached, identical) and 8 executable tactics;
  round 1 and final online 9/24 (matched 9). Final library has 16 tactics
  (8 discovered + 8 shared executable).
- Zhanji: round 1 discovered 2 tactics (2/40 H1 wins), 1 executable
  (`T_0c137f70a101f3fd`); optimizer moved the deck from R20 static 4.2849% to
  4.4094%: +2 `增殖的G`, −2 `电脑网挖矿`. Round 1 deck scored 4/24 online
  (matched 3), 3/24 plan. Round 2 discovered 1 more tactic but the same
  single executable; optimizer moved static 4.4094% → 4.4244%:
  −1 `三战之才`, +1 `幽鬼兔`, −1 `炽魂代码人`, +1 `欢聚友伴·抖抖海月水母`;
  round 2/final online 3/24 (matched 2), plan 2/24. Final library 3 tactics.

## Interpretation

- Joint optimization did **not** improve real policy win rate over the best
  existing build on tuning seeds: yaosheng R20 free / E static scored
  10–11/24 vs R21 joint 9/24; zhanji R20/B-E/C scored 5/24 and R19 4/24 vs
  R21 joint 3/24. This is a negative result and is preserved.
- Deck-only static coverage optimization (E/B) matched or slightly beat
  joint discovery on yaosheng; executable-only optimization (C) dropped to
  8–9/24. The bottleneck is hand coverage by verified tactics: discovered
  tactics are seed/opening-specific (`hand_min` equals the opening hand) and
  rarely transfer to other random openings (yaosheng D matched 7 but won 0;
  zhanji D matched 0 with 2 fallback wins), so the joint loop cannot add
  enough independent opening coverage to move the deck optimizer.
- On zhanji, the joint loop optimized static clauses (1 executable tactic)
  and slightly improved static coverage (4.2849% → 4.4244%), but the final
  deck is not better under actual public policy; the deck changes are driven
  by one tactic's clause, illustrating the false-improvement risk of
  single-metric static optimization.
- Cost: yaosheng joint run 56.84 s, zhanji 57.24 s (12 workers); each
  optimizer round 0.2–1.4 s; discovery 40 H1 searches dominates.

## Generated decks

- `experiments/circular_v2/r21_results/decks/yaosheng_r21_free.ydk`
- `experiments/circular_v2/r21_results/decks/zhanji_r21_free.ydk`
- Machine evidence: `r21_results/joint/*_joint_optimization.json`.
