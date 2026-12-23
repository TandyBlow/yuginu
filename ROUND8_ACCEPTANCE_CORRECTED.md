# ROUND8 验收修正报告（R9 P0）

原 R8 冻结文件与原始验收结果未修改、未覆盖；本报告由 `experiments/circular_v2/r9/acceptance_corrected.py` 生成，结果保存在 `experiments/circular_v2/r9_results/r8_acceptance_corrected/targeted.json`。

## 1. 发现的 R8 验收 bug

- `r8/acceptance_runner.py:114` 对所有 elf 目标复用 `elf_spec = core.starter_spec(core.ELF_CAND, 13597785)`；`case_59581480_*`、`case_56651978_*`、`case_64491754_*`、`case_97556336_variant`、`case_70488851_variant`、`case_25661743_variant` 共 9 项因此用了 13597785 起手，而不是目标声明的 starter。
- `r8/acceptance.py:case_condition_check` 不检查 `grave_contains`，`math_optional_0_link` 的原始条件缺少 `grave_contains=74652966`，旧 full 条件不完整。
- R8 `starter_spec` 的 `forbidden_action_only=True` 允许 filler 被当 cost；R9 严格 spec 改为 `forbidden_action_only=False` 并在 `r9/patches.py` 从所有 step 角色屏蔽 filler。
- R8 `events_after` 漏 `EVENT_SPSUMMON_SUCCESS`（self_summon），导致 56651978 风诗触发不在抽象模型；R9 在 `r9/patches.py` 内存中补上，未改 R8 源文件。
- `r9/solver.py:audit_initial` / `r9/specs.py:audit_spec` 现在记录 declared hand、actual hand、engine initial hand、remaining main deck、extra deck、deck hash、config hash、seed、script source、goal 和真实结果；declared/actual hand 不一致会抛错。

## 2. 其他 R8 实验审计（详见 `r9_results/r8_acceptance_corrected/experiment_audit.json`）

- `experiment_starters.py`：逐 starter `starter_spec` 正确；存在 `initial_actions` 把原始 spec 传给 `p0_legal_choices` 的小参数不一致（同一手牌，不影响结论）。
- `experiment_compare.py`：每个 case 新建 `SemanticSource`，每模式新建 source，没有跨模式污染。
- `experiment_routes.py`、`experiment_extension.py`、`experiment_extension_pairs.py`、`experiment_perf.py`：显式 starter/deck，无复用错误 starter。
- `experiment_tactics.py`：目录到 starter 的映射正确；缓存键 `(spec name, extra)` 因 hand_spec 默认 name 都是 `r5` 而偏粗，但 facts 只读，未发现跨语义模式污染。
- `experiment_migration.py`：original_deck 显式用 `ELF_ORIG`；但模板路径存在“47/47 条目消费完仍缺 50954680”的不可靠复用，R9 不采用该路径，改为固定路线引擎重放 + 独立重规划。
- 冻结 manifest 未改；R8 源文件 SHA 未变。

## 3. 修正后 26 项验收状态

修正后统计：`{'engine_verified': 14, 'budget_exhausted': 5, 'abstract_model_not_found': 6, 'partial_condition': 1}`；旧结果对照：`{'consistent_valid': 15, 'old_invalid_wrong_starter': 9, 'old_incomplete_condition': 1, 'changed_after_rerun': 1}`。

| 验收项 | 声明 starter | 旧状态 | 新状态 | 判定 | 新步骤/失败原因 |
|---|---:|---|---|---|---|
| elf_base | 13597785 | full | engine_verified | consistent_valid | 15 |
| elf_lucina_full | 13597785 | full | engine_verified | consistent_valid | 16 |
| elf_hana | 13597785 | full | engine_verified | consistent_valid | 8 |
| elf_crystal | 13597785 | full | engine_verified | consistent_valid | 6 |
| elf_both | 13597785 | full | engine_verified | consistent_valid | 13 |
| elf_both_red | 13597785 | full | engine_verified | consistent_valid | 15 |
| elf_both_red_green_greenhand | 13597785 | full | engine_verified | consistent_valid | 16 |
| elf_hongguang | 13597785 | budget_exhausted | budget_exhausted | consistent_valid | budget_exhausted |
| elf_equation | 13597785 | full | engine_verified | consistent_valid | 4 |
| case_elf_base | 13597785 | full | engine_verified | consistent_valid | 15 |
| case_13597785_unprotected | 13597785 | budget_exhausted | budget_exhausted | consistent_valid | budget_exhausted |
| case_13597785_play_around | 13597785 | full | engine_verified | consistent_valid | 2 |
| case_59581480_unprotected | 59581480 | budget_exhausted | budget_exhausted | old_invalid_wrong_starter | budget_exhausted |
| case_59581480_play_around | 59581480 | full | engine_verified | old_invalid_wrong_starter | 4 |
| case_56651978_unprotected | 56651978 | budget_exhausted | abstract_model_not_found | old_invalid_wrong_starter | abstract_model_not_found |
| case_56651978_play_around | 56651978 | full | engine_verified | old_invalid_wrong_starter | 0 |
| case_64491754_unprotected | 64491754 | budget_exhausted | abstract_model_not_found | old_invalid_wrong_starter | abstract_model_not_found |
| case_64491754_play_around | 64491754 | full | abstract_model_not_found | old_invalid_wrong_starter | abstract_model_not_found |
| case_97556336_variant | 97556336 | full | abstract_model_not_found | old_invalid_wrong_starter | abstract_model_not_found |
| case_70488851_variant | 70488851 | full | abstract_model_not_found | old_invalid_wrong_starter | abstract_model_not_found |
| case_25661743_variant | 25661743 | full | abstract_model_not_found | old_invalid_wrong_starter | abstract_model_not_found |
| math_field | 36521307 | budget_exhausted | budget_exhausted | consistent_valid | budget_exhausted |
| math_set | 36521307 | full | engine_verified | consistent_valid | 4 |
| math_opponent_xyz | 36521307 | full | engine_verified | consistent_valid | 8 |
| math_optional_0_link | 36521307 | full | partial_condition | old_incomplete_condition | partial_condition |
| math_optional_1_field | 36521307 | full | budget_exhausted | changed_after_rerun | budget_exhausted |

## 4. 旧 20/26 结果的保留与撤回

- 旧 full 20 项：**保留 12 项**：elf_base, elf_lucina_full, elf_hana, elf_crystal, elf_both, elf_both_red, elf_both_red_green_greenhand, elf_equation, case_elf_base, case_13597785_play_around, math_set, math_opponent_xyz。
- 旧 full 20 项：**撤回/改写 8 项**：
  - `case_59581480_play_around`：old_invalid_wrong_starter；旧 full 基于 starter 13597785，目标 starter 59581480；修正后 `engine_verified`
  - `case_56651978_play_around`：old_invalid_wrong_starter；旧 full 基于 starter 13597785，目标 starter 56651978；修正后 `engine_verified`
  - `case_64491754_play_around`：old_invalid_wrong_starter；旧 full 基于 starter 13597785，目标 starter 64491754；修正后 `abstract_model_not_found`
  - `case_97556336_variant`：old_invalid_wrong_starter；旧 full 基于 starter 13597785，目标 starter 97556336；修正后 `abstract_model_not_found`
  - `case_70488851_variant`：old_invalid_wrong_starter；旧 full 基于 starter 13597785，目标 starter 70488851；修正后 `abstract_model_not_found`
  - `case_25661743_variant`：old_invalid_wrong_starter；旧 full 基于 starter 13597785，目标 starter 25661743；修正后 `abstract_model_not_found`
  - `math_optional_0_link`：old_incomplete_condition；旧 full 基于 starter 36521307，目标 starter 36521307；修正后 `partial_condition`
  - `math_optional_1_field`：changed_after_rerun；旧 full 基于 starter 36521307，目标 starter 36521307；修正后 `budget_exhausted`
- 旧 budget_exhausted 6 项：**保留 3 项**：elf_hongguang, case_13597785_unprotected, math_field；**撤回 3 项**：case_59581480_unprotected, case_56651978_unprotected, case_64491754_unprotected（均因旧 starter 错误）。
- 特别说明：`math_optional_1_field` 修正后 2500 exp / 20s 为 `budget_exhausted`；提高预算到 5000 exp / 30s 可找到 9 步真实引擎路线（该路线使用修正后的 self_summon 事件），因此不是不可达证明。
- `math_optional_0_link` 修正后为 `partial_condition`：引擎确实到达 `[13203964]`，但缺少 `grave_contains=74652966`，因此不再算 full。

## 5. 复现命令

```bash
cd D:/others/yuginu/build/circular-v2-solver
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.acceptance_corrected
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m unittest experiments.circular_v2.tests.test_r9_core experiments.circular_v2.tests.test_r9_math
```

