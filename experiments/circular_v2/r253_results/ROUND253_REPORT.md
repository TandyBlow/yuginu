# ROUND 253 REPORT — tactic-derived local deck building, exact probability and copy optimization

## 0. Scope, artifacts and probability conventions

Target: Xyz summon **块斩机 算子拉普拉斯 (88021907)** with **斩机 径武 (17946349)** as a material and
G3 acceptance (same goal as R25.2: real engine same-turn probe accepts target trigger, opponent chains
幽鬼兔 59438930, granted negate from `desc_code=17946349` is used, target survives).

All new code is in `experiments/circular_v2/r253/` (every module <=200 lines); all data in
`experiments/circular_v2/r253_results/`. Artifacts:

- DBs: `tactics_db.json` (full31, version `d887d5278a253b89`, 31 tactics, 31/31 engine verified),
  `tactics_db_v0.json` (`b3cf37f0bd2d42ad`, 4 tactics, k<=2), `tactics_db_round1..3.json`,
  `tactics_db_iter_final.json` (`6fd5363661783caf`, 24 tactics, 24/24 engine verified).
- Grids: `grid5.csv/json` (16384 rows = 1024 x * 16 support pairs), `grid6.csv/json`
  (65536 rows = 4096 x * 16 support pairs).
- Experiment outputs: `exp_a_configs.csv`, `results_exp_a.json`, `exp_b_budgets.csv`,
  `results_exp_b.json`, `exp_c_v.csv`, `exp_c_local.csv`, `exp_c_interactions.csv`,
  `results_exp_c.json`, `results_exp_d.json`, `results_exp_e.json`, `exp_e_limits.csv`,
  `exp_e_configs_4096.csv` (one best-support row per each of 4096 x vectors, including
  pattern/plan components and support tie count),
  `results_exp_e_expand.json`, `results_audit.json`, `results_correctness.json`,
  `results_engine_eval.json`, `engine_natural.csv`, `results_perf.json`, budget YDKs
  `budget_le_*.ydk`.

**Probability conventions (apply to every probability below unless stated otherwise):**

| item | value |
|---|---|
| hand model | uniform 5-card subset of a 40-card main deck; denominator C(40,5)=**658008** |
| exactness | exact integer numerator, rational probability; no sampling in A/B/C/E grids |
| method | multiset/class compression + combination weights (`prob.evaluate` / `sweep.Sweep`); cross-checked against independent brute-force physical-subset oracle on small decks (`oracle.brute_force`) — all agree |
| DB version | full31 `d887d5278a253b89` unless stated; v0 `b3cf37f0bd2d42ad`; iter24 `6fd5363661783caf` |
| condition scope | same turn, empty initial field/grave, empty opponent field during plan, turn-1 normal summon available; no opponent interaction; `E` requires 88021907 in extra deck; extra budget >=1 |
| engine use | every kept tactic (31/31 full31; 24/24 iter24; 4/4 v0) passes real-engine `r252.verify.verify_plan` G1/G2/G3/probe; probability itself is model-level (compiled filters, not engine per hand) |
| unknown rate | 0 in all grid/experiment tables (no tactic evaluated as `UNKNOWN_SEMANTICS`; `R.assumptions` empty). Generic discard / ability predicates in match slots use the documented ability heuristic |
| pattern vs plan | `P_pattern` = hands where some tactic's H slots are satisfied (D/E ignored after H); `P_plan` = hands where H and D and E are satisfied; `deck_missing` = H satisfied but D missing after removing the drawn hand |
| fillers | constructed decks use inert trap fillers from `FILLER_POOL`; probability represents them by proxy `126218`; the original base-deck audit uses the real 25 distinct base-deck cards |
| expansion caveat | expanded-pool results (8/10/15/20) are model-only upper bounds: extra cards are matched by tactic filters and were not individually engine verified |

---

## 1. Direct answers (Q1–Q24)

**Q1. Are R25.2's five 2-card routes universal in any 5-card hand containing them?**
No. On the real base deck (圆武3/径武1/减武1/西格马1/挖矿1/方程式1/男巫1 plus 31 other cards), the
concrete R25.2 plans fail whenever the 5-card hand also draws the deck target(s) the plan needs:
减武+圆武 fails 3677/23346 (15.75%), 径武+圆武 1891/23346 (8.10%),
径武+挖矿 1297/8436 (15.37%), 西格马+圆武 3677/23346 (15.75%),
西格马+挖矿 1297/8436 (15.37%). Exact counters and missing-card breakdown are in §2.1.
Every one of those failing hands is covered by an alternative tactic of the generalized DB
(`fail_uncovered=0` for all five); engine replay of an alternative tactic on a concrete counterexample
hand passed G1/G2/G3/probe for all five pairs.

**Q2. What additional failure conditions exist besides the hand missing the pair?**
(a) key deck target drawn into the hand (径武 / 方程式 / 减武 / 西格马 / 挖矿 as above);
(b) duplicate draws of pair/target cards (e.g. 1926 of 23346 减武+圆武 hands contain a duplicate of a
relevant card; 209 of those fail the original route but are covered by alternatives);
(c) reduced deck resources (same as (a) from the deck side);
(d) no tactic H pattern at all (for example five inert filler cards);
(e) extra deck missing target or extra budget 0 -> `extra_unknown`/`extra_missing`;
(f) normal summon already used (`state.normal_used`), checked by `feasible(..., state=...)`;
(g) R25.2 itself: k3/k4/k5 searches were truncated at solution caps (`exhaustive=False`), and its
`apply_xyz` rejects duplicate material cids (so a 2x圆武 material route could not be discovered as a
2-card hand).

**Q3. Were all 1024 copy vectors fully computed?**
Yes. Exp A computed all `4^5 = 1024` copy vectors for the 5 variable cards, and for each vector all
`4^2 = 16` support count pairs (0..3 for 方程式 and 男巫) = 16384 grid rows, exactly, in one pass
(18.21 s recorded build time). `results_correctness.json` verifies 1024 distinct x vectors, 16384
rows, denominator 658008 on every row, and `exp_a_configs.csv` has 1024 data rows.

**Q4. Which budget choices does the optimizer make, and at which budgets?**
The budget is total component slots = sum of the 5 variable copies + 方程式 + 男巫 (all counted in one
main-deck budget); fillers complete the remaining 40 cards. Optimal `<= B` choices:
B=3 `[1,2,0,0,0] s(0,0)`; B=4 `[1,2,0,0,1] s(0,0)`; B=5 `[1,2,0,0,2] s(0,0)`;
B=6 `[2,2,0,0,2] s(0,0)`; B=7 `[2,3,0,0,2] s(0,0)`; B=8 `[2,3,0,0,3] s(0,0)`;
B=9 `[3,3,0,0,3] s(0,0)`; B=10 `[3,1,1,1,3] s(1,0)`; B=11 `[3,1,1,2,3] s(1,0)`;
B=12 `[3,1,2,2,3] s(1,0)`; B=13 `[3,2,2,2,3] s(1,0)`; B=14 `[3,2,2,3,3] s(1,0)`;
B=15 `[3,2,3,3,3] s(1,0)`; B=16 `[3,3,3,3,3] s(1,0)`; B=17 same x `s(1,1)`;
B=18 same x `s(1,2)`; B=19 same x `s(2,2)`; B=20 same x `s(2,3)`.
(`s(eq,mage)`; exact-B rows are identical to `<=B` at B=5,8,10,12,15,16,20, with ties recorded in JSON.)
Full 1024-vector A1/A2 table: `exp_a_configs.csv`.

**Q5. Exact probability at 5 / 8 / 10 / 12 / 15 slots (<= B optimum, exact rational / 658008)?**
- B=5: 56595/658008 = **8.60%** (slots 5, `[1,2,0,0,2]`, s0,0).
- B=8: 133070/658008 = **20.22%** (`[2,3,0,0,3]`, s0,0).
- B=10: 177477/658008 = **26.97%** (`[3,1,1,1,3]`, s1,0).
- B=12: 227619/658008 = **34.59%** (`[3,1,2,2,3]`, s1,0; exact-B tie count 3).
- B=15: 288995/658008 = **43.92%** (`[3,2,3,3,3]`, s1,0).
Also B=20: 315228/658008 = **47.91%**; unconstrained maximum (21 slots):
318837/658008 = **48.45%** (`[3,3,3,3,3]`, s3,3).

**Q6. Which cards favor 3 copies vs 1 copy?**
At the unconstrained optimum every component is 3. Under budget:
圆武 is always 3 as soon as budget allows (B>=9; at B=12 its third copy adds +3.16 pp in the
budget-constrained V table); 挖矿 is 3 from B=8; 减武/西格马 rise 0→1→2→3 with budget (at B=12 both
are 2, and their marginal copies are small: +0.26 pp for the first, 0 for the second under the budget
constraint); 径武 stays at 1 at B=10..18 (its 2nd/3rd copies add 0/-0.07 pp at B=12; the B=12 optimum
has 径武=1); 方程式 is 1 from B=10..18 (2nd/3rd copies have 0 local gain at the B=12 reference and
negative budget-constrained delta because they consume budget), 3 only at unconstrained/high budget;
男巫 is 0 until B=17, then 1/2/3 (its marginal is small: +0.33/+0.31/+0.29 pp locally at the B=12
reference and it only changes the optimum at B>=17).

**Q7. Can more copies lower the probability?**
At fixed other counts (and fixed supports), no: across the whole A1 and A2 grids there are
**0 decreases**, 825 equal and 3015 increases for each of A1/A2 (monotone in each coordinate because
fillers are inert and extra copies only add hands). Under a fixed total-slot budget, yes: when a
copy is forced (`V_i(k,B)` with x_i fixed and remaining budget smaller), 53 (var,k,B) cells decrease,
e.g. at B=12 V_径武(3)=34.526% < V_径武(2)=34.592% (-0.07 pp), V_减武(3)=34.526%,
V_方程式(2)=30.943% < V_方程式(1)=34.592%, V_男巫(1)=31.301% < V_男巫(0)=34.592%. This is opportunity
cost of budget slots, not a duplicate-draw penalty. Duplicate draws do appear: among successful hands
at B=12, 18.9% contain a duplicate relevant card; at B=20, 25.0% (the DB's routes include duplicate
material/match usage).

**Q8. What is the value of the support cards?**
方程式 is the dominant support: banning it drops B=12 from 34.59% to 25.73% (loss 8.86 pp), B=16
from 46.64% to 29.63% (loss 17.01 pp), unconstrained from 48.45% to 31.08% (loss 17.38 pp).
男巫 is irrelevant at B=12/16 optimum (banning it changes nothing there), but matters at high budget:
unconstrained 48.45% -> 46.64% when banned (1.82 pp); with 加武 in the 6-card pool, banning 男巫
leaves the B=16 optimum unchanged at 309969 (47.11%, its optimum uses 男巫 0), lowers B=20 from
358699 (54.51%) to 357498 (54.33%), and lowers the 6-candidate unconstrained optimum from 366291
(55.67%) to 357498 (54.33%). Banning both supports gives 25.73% at B=12, 28.81% at B=16, 28.81%
unconstrained (5-candidate pool).

**Q9. Are there substitutes for the variable cards?**
Within the 5 fixed candidates, the routes substitute by role: 减武 and 西格马 are symmetric in many
tactics (identical marginal values and identical interactions with 挖矿/圆武 in the A/B/C grid);
径武 in hand substitutes as the normal-summon body when 减武/西格马 are in hand; 方程式 substitutes
for a second body via revive; 男巫 substitutes as a Cyberse Lv4 body only when the extra-deck body
condition is met (its match slots are Cyberse Lv4 normal-summonable/special-summonable).
Beyond the fixed pool, the automatic V2-filter index selected other Mathmech/Cyberse Lv4 cards
(乘武 52354896, 纳布拉 53577438, 加武 80965043, 除武 89743495) and generic Cyberse Lv4 cards as
match-slot substitutes; those are model-only (not individually engine verified).

**Q10. Is 加武 (80965043) selected, and where does it help?**
Yes at B>=10: B=10 the maximum is 177477 tied between the 加武 config `[3,1,0,1,3,1,1,0]` and the
no-加武 config `[3,1,1,1,3,0,1,0]` (no strict gain; 1 equally good no-加武 config; tie-break picks
the 加武 config). B=12 best6 `[3,2,1,1,3,1,1,0]` (slots 12, 加武=1) gives 228460/658008 =
**34.72%** vs 5-candidate 227619 (**+841**, +0.128 pp; no equally good no-加武 config).
B=15 +2189 (44.25% vs 43.92%), B=16 +3084 (47.11% vs 46.64%), B=20 +43471 (54.51% vs 47.91%),
unconstrained +47454 (55.67% vs 48.45%, 加武=3, slots 24, unique optimum, 0 equally good no-加武
configs). New addon-named tactics: 7 active at B=12 and unconstrained; at B=12 they cover weight
35039 but only 1682 is unique to them; at unconstrained 167427 / 16254 unique. So the gain comes from
both existing-route substitution/overlap and some new routes (new addon tactics include
`57197453` H 加武+减武+径武, `64575566`, `048a3445`, `c0730c3a`, `2b01af5e`, `f6b040da`, `28b276a9`).

**Q11. Are there routes without 圆武?**
Yes: banning 圆武 still gives positive coverage: B=12 64152/658008 = 9.75% (`[0,3,3,3,3] s0,0`),
B=16/unconstrained 92637/658008 = 14.08% (`[0,3,3,3,3] s0,3`, slots 15). Loss is large (e.g. B=12
34.59% -> 9.75%), so 圆武 is the strongest starter, but it is not logically required. The optimizer's
best 圆武-free decks at B=12 use 3 copies each of 径武, 减武, 西格马, 挖矿 and no support; at B>=16 they
add 男巫 3.

**Q12. Copy-limit 1 / 2 / 3 results?**
- limit 3: B=12 34.59% (slots 12), B=16 46.64%, unconstrained 48.45% (slots 21).
- limit 2: B=12 26.25% (`[2,2,2,2,2]` + s1,1), B=16/unconstrained 26.89% (`[2,2,2,2,2]` s2,2,
  slots 14).
- limit 1 (each of the 7 components <=1): 8.05% at every budget >=7 (`[1,1,1,1,1,1,1]`, slots 7).
- fixed exactly one copy of a single starter at B=12: 圆武=1 -> 27.39%; 径武=1 -> 34.59% (unchanged);
  减武=1 -> 34.59%; 西格马=1 -> 34.59%; 挖矿=1 -> 29.12%. At unconstrained: 圆武=1 33.92%,
  径武/减武/西格马=1 43.06%, 挖矿=1 35.22%.
- "all-different components" (at most 1 copy per tactic component card; fillers still repeat 3x, not
  a full 40-card all-different deck) = 8.05% at all budgets >=7.

**Q13. Are there near-equivalent configurations?**
Yes. All `<= B` budgets have multiple exact tied configurations: B=12 tie_count=3, B=15 tie=3,
B=8 tie=2, B=5 tie=2, B=20 tie=2, B=16 tie=1 (`tied_configs` in `results_exp_b.json`). At B=12 the
three tied optima include permutations of 减武/西格马 counts; their numerators are identical
(227619) and they differ only in which of the symmetric slots gets 1 vs 2. A2 support tie analysis:
430 of 1024 vectors have multiple support pairs achieving the same optimum; 144 positive-probability
vectors achieve their optimum with support omitted (27 at s(0,0), 117 at s(0,3)); 286 vectors have
P=0 and therefore all 16 support pairs tie. Near-equivalent decks with different copy vectors exist
even where not exactly tied (for example in the budget table at B=12 the three tied optima differ
only by swapping the symmetric 减武/西格马 copies; see grid and ties in `results_exp_b.json`).

**Q14. What are the per-slot marginal gains?**
From `exp_c_v.csv` at B=12 (V_i(k,12), exact probability; Δ = V(k)-V(k-1)):
圆武: V0 9.75%, V1 27.39% (+17.64 pp), V2 31.44% (+4.05), V3 34.59% (+3.16);
径武: V0 0.00%, V1 34.59% (+34.59), V2 34.59% (0.00), V3 34.53% (-0.07);
减武: V0 34.33%, V1 34.59% (+0.26), V2 34.59% (0.00), V3 34.53% (-0.07);
西格马: identical to 减武; 挖矿: V0 24.24%, V1 29.12% (+4.88), V2 32.61% (+3.49), V3 34.59% (+1.98);
方程式: V0 25.73%, V1 34.59% (+8.86), V2 30.94% (-3.65), V3 26.97% (-3.97);
男巫: V0 34.59%, V1 31.30% (-3.29), V2 27.71% (-3.59), V3 24.75% (-2.96).
Local deltas at fixed others (`ref_best_le12`, `exp_c_local.csv`): 圆武 k=1..3 deltas +18.88/+6.44/
+6.39 pp; 径武 k=1/2/3 +34.59/+3.41/+3.06; 减武/西格马 k=1/2/3 +4.06/+3.65/+3.28; 挖矿
+6.20/+5.62/+5.09; 方程式 k=1 +17.82, k=2/k=3 0; 男巫 +0.33/+0.31/+0.29. No local delta is negative.
Interactions: local midpoint (others all 2, supports 1; all 21 local pair cells feasible; 63/63
feasible across all pair-mode cells = 21 local + 42 budget): notable I_圆武,方程式 = +42032
(+6.39 pp), I_圆武,径武 = I_圆武,减武 = I_圆武,西格马 = +8295 (+1.26 pp),
I_径武,方程式 = -15477 (-2.35 pp), I_减武,西格马 = -3234 (-0.49 pp); all signs/details in
`exp_c_interactions.csv`. Budget-constrained interactions at B=12 (max over others, fixed corner
counts {3,1}): most negative because of slot competition: I_减武,西格马 = -36981 (-5.62 pp),
I_圆武,挖矿 = -22228 (-3.38 pp), I_径武,减武 = -16217 (-2.46 pp), I_方程式,男巫 = +4782 (+0.73 pp),
I_径武,男巫 = +8470 (+1.29 pp). Full 21 local + 42 budget interactions are in the JSON/CSV.

**Q15. Fixed DB vs dynamic/iterative DB?**
v0 = R25.2-like k<=2 DB (4 tactics, `b3cf37f0bd2d42ad`). Round 1 optimized v0 -> representative
decks (best<=12 `[3,3,0,2,3] s1,0`, best<=16 `[3,3,2,3,3] s2,0`) -> R25.2 solver k=1..4
(exhaustive for all k: budget_exhausted false; 761 and 2392 solutions) -> compiled 57 and 146 ->
pruned union added **20 verified tactics** -> 24-tactic DB (`6fd5363661783caf`). Re-optimization:
P(<=8) 14.63% -> 20.22%; P(<=12) 27.01% -> 34.59%; P(<=16) 35.84% -> 46.64%; P(<=20) 37.49% ->
47.91%. Rounds 2 and 3 re-ran the solver on the new representative decks (2079 and 2329 solutions
each, all k exhaustive, `budget_exhausted=false`) and added **0** new tactics; P stayed identical.
So the effective update happened in round 1 and rounds 2–3 document convergence (no truncation/cap
hit; the 4-card minimal family was absent from v0 and found exhaustively on the rep deck). Fixed v0
DB applied to the final configs stays much lower: B8 6.80%, B12 22.95%, B16 34.86%, B20 37.32%
(`results_exp_d.json.compare`). Legality recheck: old tactics remain engine-verified; on the new
representative decks some old tactics are inapplicable because the deck has fewer copies of a named
card than the tactic's slots require (`old_illegal` records in `results_exp_d.json`; this is
`deck_missing`, not a semantic contradiction). Independent rediscovery = full31 built from the
discovery deck (6 candidates, k<=4): its 5-candidate optimum probabilities equal iter24 at all
budgets (B8 20.22%, B12 34.59%, B16 46.64%, B20 47.91%); overlap iter24 vs full31 = 24/24 shared
(full31 has 7 extra 加武-named tactics); shared verified union = the 24 iter24 tactics, all verified.

**Q16. Were genuinely new routes discovered?**
Yes. R25.2's own DB covers 4 generalized 2-card tactic families; round 1's iterative solver found
20 new verified tactics absent from v0, including 3- and 4-card minimal families (e.g. the
`H=[圆武, Mathmech Lv4 body, 挖矿]` family and k4 variants using 方程式/男巫); all 20 pass
G1/G2/G3/probe on representative decks. Separately the 6-candidate DB contains 7 加武-named tactics
(`57197453`, `64575566`, `048a3445`, `c0730c3a`, `2b01af5e`, `f6b040da`, `28b276a9`) that contribute
up to 16254 unique weight at unrestricted budget. However, on the 5-candidate 5-card search the
original 5 pair routes are still the dominant cores; the new tactics mostly repair deck-target
exhaustion failures.

**Q17. What is the gap between static pattern coverage and real execution?**
Two distinct gaps were measured:
1. model pattern vs plan: in Exp A the maximum `P_pattern - P_plan` over the 1024 vectors is
   37.49 pp; in the budget curve, B=6 has `P_pattern` 13.61% vs `P_plan` 12.32% (8436 deck-missing
   hands), B=9 26.90% vs 24.75%. Once B>=10 and supports are present, deck_missing is 0.
2. model vs real engine: on 1400 natural hands (7 decks x 100 x 2 seeds), every model-positive hand
   (420/1400 across both seeds: calibration 182, final 238) was engine-verified (0 engine failures,
   0 replans needed, 0 unknown); model-negative hands were not all proven impossible (14 sampled
   model-negative hands were searched by the backward solver with 5-card hand fixed and yielded
   0 solutions). Thus in this scope no static-vs-engine overprediction was observed; the R25.2 static
   route gap was the deck-target exhaustion captured above.

**Q18. Is there R19/R20-style overprediction?**
Not in the sampled engine validation: model-positive rate equals engine success rate exactly in all
7 decks x 2 seeds (sum 420/420 = 100% of positives); empirical engine rate tracks exact model
probability within sampling noise (e.g. base 20% calibration / 17% final vs exact 19.70%; high 40% /
53% vs 46.64%; max 41% / 56% vs 48.45%; see §2.7 for Wilson CIs). The audit did find R25.2's concrete
plans overstate 5-card universality (8–16% failure of original routes) but R25.3's generalized DB
covers all those failures. Caveats: sample size 100 per deck per seed, only 5-card single-turn empty
field, and expansion-pool numbers are model-only upper bounds.

**Q19. Did the optimizer exploit any loopholes?**
The search is exact over the declared space, but the following modeling choices are explicit and
could be loopholes if misread: (i) "all-different" is per tactic component card only, not per all 40
deck cards; (ii) extra budget is effectively boolean (all tactics need E=88021907; B_extra=0 gives
P=0, B_extra>=1 identical); (iii) fillers are represented by an inert proxy (all real constructed
fillers are inert traps, but base-deck audit uses real cards); (iv) budget counts all 7 component
slots (supports are not free); (v) tie-breaking prefers fewer slots then lexicographic config; (vi)
match-slot filters (generic discard/ability predicates, Cyberse/Mathmech Lv4) are interpreted by
the heuristic matcher; expanded-pool extra cards are not engine-verified; (vii) no opponent
interaction/field state beyond locks, so "probability" is a turn-1 empty-field setup probability.

**Q20. Is the expanded-pool optimization exact?**
No: expanded pools (8/10/15/20 candidates) are optimized by deterministic multi-start hill climbing
(single +/-1 and swap neighborhoods, exact `Sweep` evaluation at each point), not exhaustive search.
Validation of the heuristic on the exact 5- and 6-candidate spaces: at B=12, B=16 and unconstrained,
the same hill-climb with the same start types found the exact grid optimum (gap = 0 numerator in all
six cases). For expanded pools, results are model-only upper bounds: at B=12 every pool reaches
228460 (34.72%, uses 加武 only); B=16 309969 (47.11%); unconstrained pool 8 = 397452 (60.40%),
pool 10 = 404262 (61.44%), pools 15/20 = 404568 (61.48%) using selected extra cards (multi-start
hill-climb wall 220.74 s). Because the extra cards are not individually engine verified, the >55%
numbers must not be treated as proven.

**Q21. Can the probability/tactic machinery be reused across decks?**
Yes: `Sweep` takes any 40-card class vector and tactics DB; `feasible(tactic, deck, hand, state,
extra)` works for arbitrary deck/hand; `evaluate` gives exact probabilities for any deck composition;
the CLI (`optimize.py`) accepts a YDK and copies, supports; engine validation ran the same DB on 7
different decks (original base deck, low/medium/high budget, copy-limit1, max-21, addon-12); audit
evaluated the original base deck exactly. The DB itself is goal-specific (target 88021907, granted
by 17946349) and must be rebuilt for another goal; no automatic cross-goal tactic synthesis was
tested in this round.

**Q22. How well does the multi-tactic generalization work?**
The 31-tactic DB contains single- and multi-card tactics with slots for named cards, generic
match slots (discardable, Cyberse Lv4, Mathmech Lv4, Mathmech S/T), locks (Extra Cyberse-only), and
duplicate/overlap support. The A/B grids count unions over tactics, not sums (overlap_weight is
tracked; e.g. at B=12 the selected config covers 227619 with overlap among multiple applicable
tactics handled once; `weight_sum_ok` checks sum over hands = 658008 in every evaluated row). The
iteration round 1 discovered multi-tactic overlap families from 4-card hands; 24/24 iter tactics
verified. Limit: all tactics are one-turn linear plans to a single Xyz target; combining multiple
separate combos/boards or multi-turn plans is not implemented.

**Q23. What capabilities are missing for full 40-card building?**
- No general automatic synthesis of tactics for arbitrary cards/targets; only the compiled R25.2
  goal procedure for one target, with match-slot semantics derived from R25.1/R25.2 schemas.
- No intermediate Extra Deck summons (E slots only hold the final target; DB verified only that);
  no Link/Fusion/Synchro/Xyz chains.
- No opponent interaction beyond the fixed negate probe (no hand traps/negates/board state as
  planning conditions; field/grave assumed empty).
- Locks are extracted only for the Extra Cyberse pattern seen in raw Lua; general lock/summon-rule
  propagation is not solved by the abstract state.
- No general cost/benefit modeling of non-hand/deck resources; no LP/life/once-per-turn cross-turn
  state; no multi-normal-summon planning.
- Expansion pool uses heuristic filter matching without per-card engine verification; exact
  optimization beyond 6 candidates is replaced by hill climbing; banlist/limited-list constraints
  exist only as this round's independent grid filters (read-only MDPro3 lflist parsing).
- Scoring/GA integration is out of scope; the round optimizes one goal's probability, not full
  deck quality or side deck/40-card all-different legality.

**Q24. Unknown rate, assumptions, and exactness summary?**
Unknown (`UNKNOWN_SEMANTICS`) weight = 0 in all A/B/C/E tables; every kept tactic in full31/iter24/v0
has `engine_verified=true` (31/31, 24/24, 4/4). Assumptions: probability model uses filter semantics
for match slots (ability predicates `IsAbleToGraveAsCost`, `IsCanBeSpecialSummoned`, etc.) and
treats inert fillers by proxy; the only model-only numbers are expanded-pool results. Exactness:
A/B/C/E and audit are exact rational integers over C(40,5)=658008; engine validation is empirical
(100 hands/deck/seed) with exact model probabilities alongside.

---

## 2. Detailed evidence

### 2.1 R25.2 audit (`results_audit.json`)

R25.2 runs (`results_l5.json`): k=1 exhaustive=True (0 sols), k=2 exhaustive=True (11 sols, 5 hands),
k=3 exhaustive=False (400/400 cap), k=4 exhaustive=False (200/200 cap), k=5 exhaustive=False
(200/200 cap); single-card checks all fail; k3 19 minimal candidates found, 2 verified; k5
completion verified ok.

Pair-route enumeration on base deck (real 25 distinct cards; `total` checked against formula):

| pair | total hands | original route ok | fail covered by alt | uncovered | missing targets (weight) |
|---|---:|---:|---:|---:|---|
| 减武+圆武 | 23346 | 19669 (84.25%) | 3677 | 0 | 径武 1786; 方程式 1786; both 105 |
| 径武+圆武 | 23346 | 21455 (91.90%) | 1891 | 0 | 减武 1891 |
| 径武+挖矿 | 8436 | 7139 (84.63%) | 1297 | 0 | 西格马 630; 方程式 630; both 36; 圆武 1 |
| 西格马+圆武 | 23346 | 19669 (84.25%) | 3677 | 0 | 径武 1786; 方程式 1786; both 105 |
| 西格马+挖矿 | 8436 | 7139 (84.63%) | 1297 | 0 | 圆武 1; 径武 630; 方程式 630; both 36 |

Duplicate-relevant hands: 减武+圆武/西格马+圆武 1926 (1717 orig ok, 209 alt); 径武+圆武 1926
(1820/106); 径武+挖矿/西格马+挖矿 106 (99/7).
Engine: all 5 control pair plans on base deck with 3 fillers pass G1/G2/G3/probe; all 5
counterexample hands (pair + missing deck target + 2 fillers) pass with alternative tactics
(`18934949` for 4 pairs, `05728f62` for 西格马+挖矿); reversed main/extra deck order passes.
Known R25.2 limits recorded: duplicate material rejection in `apply_xyz` (2x圆武 absent from k2),
no intermediate Extra Deck summons, locks not in abstract state, concrete generic hand costs,
truncated k3–k5.

### 2.2 Exp A (1024 vectors, fixed vs full-cost supports)

- A1 fixed supports 方程式1、男巫1: best `[3,3,3,3,3]` slots 17, numerator 308473 /
  658008 = **46.88%**; mean P over 1024 = 11.67%.
- A2 best support counts 0..3 each (tie-break fewest slots): best `[3,3,3,3,3]` s(3,3) slots 21,
  numerator 318837 / 658008 = **48.45%**; mean P = 12.70%; support choice distribution:
  s(0,0) 313, s(0,3) 117, s(3,3) 594; 430 vectors have support ties; 144 positive vectors omit a
  support (27 s(0,0), 117 s(0,3)); max P_pattern - P_plan = 0.3749 (37.49 pp).
- Monotonicity (both A1 and A2): 0 decreasing, 825 equal, 3015 increasing edges.
Full 1024 rows: `exp_a_configs.csv`.

### 2.3 Exp B budget curve (`exp_b_budgets.csv`, `results_exp_b.json`)

Selected `<=B` rows (P = numerator/658008; `dupsucc` = share of successful hands containing a
duplicate relevant card; `exh` = deck_missing/(covered+deck_missing); active tactics all
engine-verified):

| B | slots | x (圆,径,减,西,挖) | s(eq,m) | numerator | P | P_pattern | deck_missing | dupsucc | exh | active/verified | new tactics |
|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1–2 | 0 | 0,0,0,0,0 | 0,0 | 0 | 0.00% | 0.00% | 0 | 0 | 0 | 0 | 0 |
| 3 | 3 | 1,2,0,0,0 | 0,0 | 15540 | 2.36% | 2.46% | 666 | 0 | 4.1% | 1/1 | 1 |
| 4 | 4 | 1,2,0,0,1 | 0,0 | 36960 | 5.62% | 5.81% | 1296 | 0 | 3.4% | 3/3 | 2 |
| 5 | 5 | 1,2,0,0,2 | 0,0 | 56595 | 8.60% | 8.89% | 1891 | 3.3% | 3.2% | 3/3 | 0 |
| 6 | 6 | 2,2,0,0,2 | 0,0 | 81092 | 12.32% | 13.61% | 8436 | 5.9% | 9.4% | 3/3 | 0 |
| 7 | 7 | 2,3,0,0,2 | 0,0 | 106286 | 16.15% | 17.00% | 5594 | 11.9% | 5.0% | 3/3 | 0 |
| 8 | 8 | 2,3,0,0,3 | 0,0 | 133070 | 20.22% | 21.00% | 5130 | 15.0% | 3.7% | 3/3 | 0 |
| 9 | 9 | 3,3,0,0,3 | 0,0 | 162861 | 24.75% | 26.90% | 14151 | 17.8% | 8.0% | 3/3 | 0 |
| 10 | 10 | 3,1,1,1,3 | 1,0 | 177477 | 26.97% | 26.97% | 0 | 19.0% | 0 | 23/23 | 20 |
| 11 | 11 | 3,1,1,2,3 | 1,0 | 203607 | 30.94% | 30.94% | 0 | 18.8% | 0 | 23/23 | 0 |
| 12 | 12 | 3,1,2,2,3 | 1,0 | 227619 | 34.59% | 34.59% | 0 | 18.9% | 0 | 23/23 | 0 |
| 13 | 13 | 3,2,2,2,3 | 1,0 | 250062 | 38.00% | 38.00% | 0 | 19.0% | 0 | 23/23 | 0 |
| 14 | 14 | 3,2,2,3,3 | 1,0 | 270205 | 41.06% | 41.06% | 0 | 20.4% | 0 | 23/23 | 0 |
| 15 | 15 | 3,2,3,3,3 | 1,0 | 288995 | 43.92% | 43.92% | 0 | 21.7% | 0 | 23/23 | 0 |
| 16 | 16 | 3,3,3,3,3 | 1,0 | 306885 | 46.64% | 46.64% | 0 | 23.0% | 0 | 23/23 | 0 |
| 17 | 17 | 3,3,3,3,3 | 1,1 | 308473 | 46.88% | 46.88% | 0 | 22.9% | 0 | 23/23 | 0 |
| 18 | 18 | 3,3,3,3,3 | 1,2 | 309926 | 47.10% | 47.10% | 0 | 23.4% | 0 | 23/23 | 0 |
| 19 | 19 | 3,3,3,3,3 | 2,2 | 312703 | 47.52% | 47.52% | 0 | 23.9% | 0 | 24/24 | 1 |
| 20 | 20 | 3,3,3,3,3 | 2,3 | 315228 | 47.91% | 47.91% | 0 | 25.0% | 0 | 24/24 | 0 |

Duplicate-all-hand rate rises from 1.3% (B=3) to 22.3% (B=20); `unknown_weight=0` on all rows.
Exact-B rows equal `<=B` at the reported budgets 5/8/10/12/15; tie counts are in the CSV/JSON.

### 2.4 Exp C marginals / interactions

Summarized in Q14; full 7x4x7 V table (`exp_c_v.csv`), local tables at three references
(`exp_c_local.csv`), and all 63 pair-mode cells (21 local + 42 budget interactions;
`exp_c_interactions.csv`, `results_exp_c.json`) are exact. No local delta is negative; 53
budget-constrained deltas are negative (opportunity cost). 63/63 cells (21 local + 42 budget)
were feasible.

### 2.5 Exp D iterative DB (`results_exp_d.json`, `tactics_db_round*.json`)

| round | DB before -> after | reps (cfg) | solutions k1–4 | compiled | new verified | P<=12 after | P<=16 after |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | b3cf37f0 -> 6fd53636 | le12 [3,3,0,2,3,1,0]; le16 [3,3,2,3,3,2,0] | 761; 2392 (all exhaustive) | 57; 146 | 20 | 34.59% | 46.64% |
| 2 | 6fd53636 -> 6fd53636 | le12 [3,1,2,2,3,1,0]; le16 [3,3,3,3,3,1,0] | 2079; 2329 (all exhaustive) | 141; 141 | 0 | 34.59% | 46.64% |
| 3 | 6fd53636 -> 6fd53636 | same | same (all exhaustive) | 141; 141 | 0 | 34.59% | 46.64% |

v0 fixed DB vs iter24 vs full31 independent on the iter24 final configs:
B8 6.80% / 20.22% / 20.22%; B12 22.95% / 34.59% / 34.59%; B16 34.86% / 46.64% / 46.64%;
B20 37.32% / 47.91% / 47.91%. Round 1 was effective; rounds 2/3 confirm exhaustion/convergence
(all `exhaustive=True`, `budget_exhausted=False`). Old-tactic legality status: round 1 has 0
illegal tactics; rounds 2/3 have 1 tactic (`cb59de1833b1df77`) `deck_missing` on both representative
decks because its H uses the only copy of 方程式 and its D d1 match slot needs a second Mathmech
S/T copy in deck; all old tactics remain engine-verified (not contradicted); `feasible` correctly
flags this deck-specific inapplicability.

### 2.6 Exp E six-candidate, limits, bans, lflist, expansion

Six-candidate exact (`grid6`, 4096 x vectors x 16 supports):

| B | 5-cand best | 6-cand best (x0..x5, s_eq, s_m) | 6-cand P | delta P | addon |
|---:|---|---|---:|---:|---|
| 5 | 56595 (8.60%) | [1,2,0,0,2,0,0,0] | 8.60% | 0 | no |
| 8 | 133070 (20.22%) | [2,3,0,0,3,0,0,0] | 20.22% | 0 | no (tied) |
| 10 | 177477 (26.97%) | [3,1,0,1,3,1,1,0] | 26.97% | 0 | yes (tied with no-addon) |
| 12 | 227619 (34.59%) | [3,2,1,1,3,1,1,0] | 34.72% | +0.128 pp | yes |
| 15 | 288995 (43.92%) | [3,3,1,2,3,2,1,0] | 44.25% | +0.333 pp | yes |
| 16 | 306885 (46.64%) | [3,3,2,2,3,2,1,0] | 47.11% | +0.469 pp | yes |
| 20 | 315228 (47.91%) | [3,3,3,3,3,3,1,1] | 54.51% | +6.60 pp | yes |
| 99 | 318837 (48.45%) | [3,3,3,3,3,3,3,3] (24 slots) | 55.67% | +7.21 pp | yes (tie 1) |

Addon unique weight: 1682 at B=12, 16254 at unconstrained; 7 addon-named tactics active.
Copy limits/bans/starter-fixed/all-different in §Q12 and `exp_e_limits.csv`.
Lflist: `D:/software/MDPro3/Data/lflist.conf`, section `!2026.1` (read-only; MDPro3 unmodified),
only 36521307 圆武 present with limit 1; all other pool cards absent (MDPro3 default 3). Applying
the real-list limit (圆武<=1) gives B8 15.34%, B12 27.39%, B16 32.81%, unconstrained 33.92%,
matching the mathematical 圆武=1 constraint; separate from the mathematical 3-copy grid.

Expansion (`results_exp_e_expand.json`): automatic resource index from the 8 unique tactic match-slot
filter signatures over all 13221 card-metadata ids (excluding extra deck, pool, fillers, lflist
forbidden): top 15 = 乘武 52354896, 纳布拉 53577438, 加武 80965043, 除武 89743495 (all spec score 7),
then 11 Cyberse Lv4 cards (score 4): 滑动触控王冠人 209710, 电子界工具 645087, 重建鹿 4550066,
均衡负载王 8567955, RAM云雄羊 9190563, 网格扫除机 13090893, 转生炎兽 狼獾 13173832,
闪闪妖@火灵天星 16020923, 调试瓢虫女郎 16188701, 书灵师·炽火 16312943, 代理马 16684346.
Pools 8/10/15/20 = base5 + top 3/5/10/15. Heuristic gap vs exact grids: (0,0) numerator at
B12/B16/B99 for both 5 and 6 candidates. Expanded best: B12 228460 (34.72%, all pools; only 加武
used), B16 309969 (47.11%, all pools), unconstrained pool8 397452 (60.40%), pool10 404262 (61.44%),
pools 15/20 404568 (61.48%); wall 220.74 s. Model-only upper bounds (extra cards not engine
verified).

### 2.7 Real-engine validation (`results_engine_eval.json`, `engine_natural.csv`)

Frozen versions: full31 `d887d5278a253b89`, v0 `b3cf37f0bd2d42ad`, iter24 `6fd5363661783caf`;
seeds: calibration 25301, final_validation 25399 (new seed). Pairing: for each seed, 100 index
tuples sampled without replacement from `range(40)` using a single RNG; tuple t is applied to each
deck's canonical sorted main-deck list (same physical slot indices across decks and DB variants),
so deck/variant rates are paired on identical hand positions; per-deck rates use 100 natural hands
per seed (700 per seed, 1400 total). Engine calls total 436.

| deck | calibration model+/engine ok | final model+/engine ok | exact P | engine 95% Wilson CI (cal) | engine 95% Wilson CI (final) |
|---|---:|---:|---:|---|---|
| base_original | 20 / 20 | 17 / 17 | 19.70% | [13.3%, 28.9%] | [10.9%, 25.5%] |
| low_8 | 17 / 17 | 25 / 25 | 20.22% | [10.9%, 25.5%] | [17.5%, 34.3%] |
| med_12 | 28 / 28 | 39 / 39 | 34.59% | [20.1%, 37.5%] | [30.0%, 48.8%] |
| high_16 | 40 / 40 | 53 / 53 | 46.64% | [30.9%, 49.8%] | [43.3%, 62.5%] |
| copy1_7 | 8 / 8 | 9 / 9 | 8.05% | [4.1%, 15.0%] | [4.8%, 16.2%] |
| max_21 | 41 / 41 | 56 / 56 | 48.45% | [31.9%, 50.8%] | [46.2%, 65.3%] |
| addon_12 | 28 / 28 | 39 / 39 | 34.72% | [20.1%, 37.5%] | [30.0%, 48.8%] |

All model-positive hands are engine successes (0 model-unknown, 0 engine-unknown, 0 replans).
Conservative bounds equal point rates (`lower=upper=engine_success/n` because unknown=0).
Paired full31 vs v0 (same hands): model positive differences are positive and CI excludes 0 in
most cells (e.g. calibration base +0.04 [0.01,0.08], med +0.07 [0.03,0.12], max +0.07 [0.03,0.12];
final addon +0.18 [0.11,0.26], base +0.06 [0.02,0.11], med +0.14 [0.08,0.21]); paired engine
differences equal paired model differences for the four paired-engine decks (base, med, max,
addon) because all model-positive hands succeeded. full31 vs iter24 model difference is 0 on all
sampled hands (iter24 is a subset of full31's 5-candidate tactics; the addon unique-weight is too
small/sampled hands did not hit an addon-only hand). Paired full31 vs v0 `c`, `only_a`, `only_b`,
`neither`, CI are in `results_engine_eval.json`.

Categories A–F:
- A known-success: all 7 decks model-positive and engine ok.
- B deck-exhausted (special deck config `[3,1,1,0,0,1,0]`, hand 减武+圆武+径武+方程式+filler):
  3 tactics H-satisfied but deck_missing; solver search found 0 solutions (8 solution cap, 50k
  budget) -> unsolvable in this hand/deck; illustrates P_pattern > P_plan.
- C uncovered: all 7 decks (constructed uncovered hands) model-negative.
- D natural random: table above (1400 hands).
- E duplicate: base/med/high/max/addon duplicate hands model-positive + engine ok; low_8 and
  copy1_7 duplicate hands negative (constructed duplicate 圆武 + inert cards has no route).
- F support-in-hand: all decks with a support card in deck positive + engine ok; low_8 unavailable
  (no support in deck).
Model-negative natural search sample: 14 hands (2 per deck, calibration seed) searched by backward
solver with fixed hand; 0 solutions found (not proof of no route for all negatives; scope limited).
Unknown not removed; empirical sampling is not the exact probability (exact P in table).

### 2.8 Correctness and performance

`results_correctness.json`: `all_ok=true`. Independent brute-force oracle vs `prob.evaluate` vs
`Sweep.evaluate`: all 6 synthetic 12-card deck vectors agree exactly (792, 0, 792, 792, 414, 330
favorable / 792), weights sum correctly; edge cases: extra=None -> UNKNOWN_SEMANTICS, extra={} ->
VIOLATED, support missing plan 0 / pattern 91, generic/specific overlap 140, duplicate two-copy
slot 120/792, >40-card deck denominator 749398 with weight_ok, zero-copy resources 0, deck
exhaustion violated + `deck_missing`, DB 31/31 verified, no unverified route counted. YDK reversed
main/extra order invariant; 2-worker ProcessPool results equal sequential; grid5 16384 rows / 1024 x,
grid6 65536 / 4096 x, exp_a CSV 1024 rows.

Performance (`results_perf.json`): DB load 0.006 s; `Sweep` init for 8 classes 0.119 s; single
evaluation warm 2.22 ms (median 200; cold 2.07 ms); one-card change 2.04 ms; grid5 16384 rows 18.21
s recorded (repeat 29.98 s under concurrent load); grid6 65536 rows 139.07 s recorded; hand
condition check `feasible` median 0.0077 ms; one engine verify 0.228 s (ok); cache returns same
object for same version/classes, new object for new version, count changes re-evaluate correctly;
grid5 repeat RSS delta 14.62 MB (rows 16384); class scaling: 8 classes init 0.067 s / eval 1.75 ms
(792 multisets), 10: 0.119 s / 5.05 ms (2002), 13: 0.314 s / 18.6 ms (6188), 18: 1.18 s / 58.1 ms
(26334), 23: 3.67 s / 227.9 ms (80730). Incremental DB update round 1 wall 57.71 s (2 representative
decks, k1–4, compile/prune/verify/grids); expansion hill climb 220.74 s for 4 pools x 3 budgets x
full start sets.

---

## 3. Reproduction commands

```bash
cd /d/others/yuginu/build/circular-v2-solver
export PYTHONPATH=.

# rebuild final 31-tactic DB (6 candidate context)
python -c "from experiments.circular_v2.r253 import discover as DI, deck as D; \
DI.build_db(candidates=D.CANDIDATES_5+(D.ADDON,), ks=(1,2,3,4))"
# grids (already written)
python -c "from experiments.circular_v2.r253 import common as CM, grid as GR; \
db=CM.load_db(); GR.build_grid(db, save='grid5'); GR.build_grid(db, with_addon=True, save='grid6')"
python -m experiments.circular_v2.r253.exp_a
python -m experiments.circular_v2.r253.exp_b
python -m experiments.circular_v2.r253.exp_c
python -m experiments.circular_v2.r253.audit
python -m experiments.circular_v2.r253.exp_e
python -m experiments.circular_v2.r253.exp_e_expand
python -m experiments.circular_v2.r253.correctness
python -m experiments.circular_v2.r253.exp_d      # three rounds
python -m experiments.circular_v2.r253.engine_run
python -m experiments.circular_v2.r253.perf

# CLI example
python -m experiments.circular_v2.r253.optimize \
  --deck experiments/circular_v2/r253_results/budget_le_12.ydk \
  --target 88021907 --granted-by 17946349 --main-budget 12 --copy-limit 3 --verify \
  --export-ydk out.ydk --export-counts out.txt --out out.json
```

CLI verification on the B=12 deck: active 23 tactics / 23 verified. Budget YDKs:
`budget_le_05/08/10/12/15/20.ydk`; chosen `<=B` configs in `results_exp_b.json`.

Tests: `python -m pytest experiments/circular_v2/tests -q` (existing R25.2 suite + new
`test_r253_core.py`). Final run: `356 passed in 211.14s` (existing R25.2 tests + 11 new
R25.3 tests); CLI `--verify` on the B=12 deck: active 23 tactics / 23 verified.

---

## 4. Open problems / risk register

1. Expanded-pool probabilities (8/10/15/20) are not engine validated per extra card; the >55%
   unconstrained figures are model-only upper bounds.
2. R25.2 `apply_xyz` duplicate-material rejection still means duplicate-material plans (2x圆武 as
   materials) are not in R25.2's own search; R25.3 generalized match slots cover many duplicate
   hands, but a direct engine test of a 2x圆武 material plan was not added.
3. Engine validation used 100 natural hands per deck per seed (not 300); 14 model-negative hands
   were solver-sampled only; no exhaustive impossibility proof for negatives.
4. Model assumes empty field/grave, no opponent interaction, one normal summon, one-turn plan,
   fixed 15-card extra deck; locks are extracted only for the Extra Cyberse pattern found in Lua.
5. Only one target goal (88021907 / 17946349 G3) was compiled; cross-goal reuse and automatic
   tactic synthesis for arbitrary targets are open.
6. Budget/grid semantics: fillers are inert proxy cards; base-deck audit uses real cards; budget
   includes support slots; extra budget is effectively 1 (target slot) in all tactics.
7. Lflist was read from local MDPro3 `!2026.1` only; it is a local file snapshot, not an official
   live banlist, and only 圆武 appears among the pool cards.

## 5. Frozen acceptance checklist

- [x] R25.2 audit: 5 pair routes enumerated on real base deck; original-route failures classified;
      all failures covered by alternative tactics; engine replay controls + counterexamples pass.
- [x] Structured tactic T=(G,H,D,E,C,R,A), feasible statuses, reasons/conditions, provenance.
- [x] Count/zone consistency: hand/deck subtraction, duplicate cids, deck exhaustion, supports.
- [x] Exact probability model: multiset compression + weights, independent oracle agreement,
      overlap union (not sum), P_pattern/P_plan/engine separation, unknown=0.
- [x] Exp A: all 1024 x vectors exact, A1/A2, monotonicity/tie/pattern gap.
- [x] Exp B: budgets 1..20 exact (<=B and ==B), ties, new tactics, duplicate/exhaustion rates,
      YDK exports.
- [x] Exp C: V_i(k,B), deltas, local deltas, 63 local + 42 budget interactions, no infeasible
      corner left unlabelled.
- [x] Exp D: 3 rounds, v0/iter24/full31 snapshots, exhaustive solver flags, legality recheck,
      fixed vs dynamic comparison, independent rediscovery match.
- [x] Exp E: 4096 x exact grid, 加武 analysis, copy limits 1/2/3, single-starter fixed, bans,
      all-different components, read-only lflist, 8/10/15/20 expansion + heuristic gap 0.
- [x] Real engine validation: 7 decks x 100 natural hands x 2 seeds (one new seed), pairing
      documented, Wilson CIs + paired bootstrap, categories A–F, solver samples, frozen versions.
- [x] Correctness: oracle/edge cases, duplicate names, shared/generic costs, exhaustion,
      >40 cards, YDK order, 2-worker invariance, grid completeness.
- [x] Performance: timings, memory delta, cache correctness, scaling, engine verify timing.
- [x] CLI optimize with target/granted-by/candidates/supports/budgets/copy-limit/verify/exports.
- [x] All new modules <=200 lines; existing R25.2 files untouched except witness-hand fix in
      `discover.py` (R25.3 module, not R25.2).
