# R20_EXECUTION_AUDIT

Independent re-run of the 76 R20 constraint-matched plan wins.
Source data: `experiments/circular_v2/r20_results/audit_predictions.json`.
Machine JSON: `experiments/circular_v2/r21_results/r20_execution_audit.json`.

## Summary

- matched records: 76; T1 plan wins: 76; repair wins: 0; original-ocgcore re-verified wins: 76
- primary tactic T1 wins: 75/76; record-level tactic rescue: 1
- primary categories: {"original_plan_complete_execution": 57, "plan_guided_new_route": 19}
- multi-label categories: {"original_plan_complete_execution": 57, "offline_fixed_order_search_win": 21, "same_plan_alternative_resources": 19, "plan_guided_new_route": 19, "independent_other_route": 2}
- root_prefix forced-only: 76/76; len match: 76/76; opening matches meta: 76/76
- hidden-order swaps still win: deck reverse 76/76, opponent hidden swap 76/76, extra reverse 75/76; all-invariant 75/76
- public-strategy executable (no repair/restart): 75/76
- seed overlap with source cases: 0; source deck == target deck: 17
- executed identity equals plan ops: 57/76; equals source route identity: 57/76
- records with plan substitutions: 19; reorders: 0; repair: 0
- records whose R20 H1 search also won: 21; semantic replay won: 2
- mean plan DFS nodes: 44.84

## 76-record table

| # | variant | seed | executed tactic | src case seed | opening 5 | root len | kind | route | exec/plan ops | subst | nodes | src id match | hidden inv | reverify LP | public exec | category |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | yaosheng:base | 5010 | T_63a98ad8dbf15f48 | 28 | 25661743,56651978,59581480,24092792,13597785 | 5 | T1 | 130 | 79/79 | 0 | 48 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 2 | yaosheng:base | 5011 | T_63a98ad8dbf15f48 | 28 | 25661743,94145021,97268402,59581480,14558127 | 2 | T1 | 125 | 79/79 | 0 | 40 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 3 | yaosheng:base | 5013 | T_013357b304e06f6e | 3 | 56651978,59581480,59438930,70488851,9742784 | 8 | T1 | 136 | 79/79 | 1 | 48 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 4 | yaosheng:base | 5019 | T_63a98ad8dbf15f48 | 28 | 59581480,25661743,97268402,64491754,70088809 | 2 | T1 | 125 | 79/79 | 0 | 36 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 5 | yaosheng:base | 5021 | T_c337582ddf8d12bd | 7 | 59581480,14558127,42141493,56651978,42141493 | 5 | T1 | 126 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 6 | yaosheng:base | 5027 | T_63a98ad8dbf15f48 | 28 | 97556336,56651978,70088809,97268402,64491754 | 5 | T1 | 130 | 79/79 | 0 | 47 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 7 | yaosheng:base | 5039 | T_487818d888b57865 | 2 | 25661743,97268402,42141493,59581480,13597785 | 8 | T1 | 130 | 77/77 | 0 | 40 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 8 | yaosheng:base | 5041 | T_c337582ddf8d12bd | 7 | 59581480,12375297,13597785,25661743,97268402 | 2 | T1 | 121 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 9 | yaosheng:base | 5047 | T_c337582ddf8d12bd | 7 | 59581480,12375297,25661743,59581480,25661743 | 2 | T1 | 122 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 10 | yaosheng:base | 5058 | T_487818d888b57865 | 2 | 59581480,25661743,97556336,97268402,59581480 | 5 | T1 | 127 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 11 | yaosheng:base | 5061 | T_013357b304e06f6e | 3 | 13597785,24092792,9742784,56651978,12375297 | 8 | T1 | 136 | 79/79 | 1 | 48 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 12 | yaosheng:base | 5063 | T_013357b304e06f6e | 3 | 70488851,12375297,9742784,24092792,59581480 | 2 | T1 | 125 | 79/79 | 1 | 37 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 13 | yaosheng:base | 5066 | T_487818d888b57865 | 2 | 42141493,42141493,70488851,59581480,14558127 | 5 | T1 | 124 | 77/77 | 0 | 40 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 14 | yaosheng:base | 5067 | T_c337582ddf8d12bd | 7 | 59581480,10266279,97268402,56651978,70488851 | 5 | T1 | 127 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 15 | yaosheng:base | 5068 | T_487818d888b57865 | 2 | 97556336,42141493,59581480,13597785,70488851 | 8 | T1 | 130 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 16 | yaosheng:base | 5070 | T_487818d888b57865 | 2 | 13597785,97268402,42141493,59581480,23434538 | 8 | T1 | 131 | 77/77 | 0 | 56 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 17 | zhanji:base | 5071 | T_0c137f70a101f3fd | 3 | 20455229,94145021,36521307,27182739,30118811 | 2 | T1 | 194 | 140/140 | 1 | 89 | no | no | [0, 8000] | no | plan_guided_new_route |
| 18 | yaosheng:base | 5074 | T_487818d888b57865 | 2 | 42141493,70488851,97268402,13597785,59581480 | 5 | T1 | 125 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 19 | yaosheng:base | 5083 | T_013357b304e06f6e | 3 | 9742784,23434538,59581480,59581480,14558127 | 8 | T1 | 137 | 79/79 | 1 | 58 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 20 | yaosheng:base | 5096 | T_013357b304e06f6e | 3 | 24092792,59581480,14558127,14558127,85976588 | 5 | T1 | 128 | 79/79 | 1 | 40 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 21 | yaosheng:base | 5099 | T_c337582ddf8d12bd | 7 | 56651978,59438930,12375297,59581480,70088809 | 8 | T1 | 132 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 22 | yaosheng:cap2 | 5002 | T_63a98ad8dbf15f48 | 28 | 59581480,70488851,59581480,59438930,97268402 | 5 | T1 | 131 | 79/79 | 0 | 42 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 23 | yaosheng:cap2 | 5007 | T_013357b304e06f6e | 3 | 70088809,9742784,59581480,59581480,23434538 | 8 | T1 | 137 | 79/79 | 1 | 58 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 24 | yaosheng:cap2 | 5010 | T_c337582ddf8d12bd | 7 | 50590801,14558127,12375297,25652655,10266279 | 2 | T1 | 121 | 77/77 | 0 | 40 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 25 | yaosheng:cap2 | 5011 | T_c337582ddf8d12bd | 7 | 50590801,64491754,59581480,12375297,97268402 | 2 | T1 | 121 | 77/77 | 0 | 37 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 26 | yaosheng:cap2 | 5016 | T_013357b304e06f6e | 3 | 23434538,9742784,24092792,9742784,23434538 | 8 | T1 | 137 | 79/79 | 1 | 58 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 27 | yaosheng:cap2 | 5019 | T_c337582ddf8d12bd | 7 | 12375297,48421595,59581480,24092792,59438930 | 2 | T1 | 121 | 77/77 | 0 | 42 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 28 | yaosheng:cap2 | 5025 | T_8767380d4f0f8f9f | 17 | 59581480,97556336,48421595,9742784,23434538 | 5 | T1 | 126 | 75/75 | 0 | 54 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 29 | yaosheng:cap2 | 5032 | T_42edd28cd7268b86 | 7 | 13597785,20932152,97268402,56651978,64491754 | 8 | T1 | 95 | 55/55 | 0 | 40 | yes | yes | [0, 8000] | yes | original_plan_complete_execution |
| 30 | yaosheng:cap2 | 5039 | T_013357b304e06f6e | 3 | 48421595,59581480,97268402,12375297,9742784 | 5 | T1 | 131 | 79/79 | 1 | 37 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 31 | yaosheng:cap2 | 5041 | T_013357b304e06f6e | 3 | 12375297,20932152,9742784,48421595,59581480 | 2 | T1 | 125 | 79/79 | 0 | 36 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 32 | yaosheng:cap2 | 5066 | T_487818d888b57865 | 2 | 97268402,97556336,42141493,10266279,94145021 | 5 | T1 | 124 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 33 | yaosheng:cap2 | 5069 | T_45aadf7369453a30 | 14 | 59581480,97556336,64491754,10266279,56651978 | 5 | T1 | 124 | 75/75 | 0 | 43 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 34 | yaosheng:cap2 | 5072 | T_63a98ad8dbf15f48 | 28 | 97268402,23434538,59581480,70088809,97556336 | 8 | T1 | 134 | 79/79 | 0 | 58 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 35 | yaosheng:cap2 | 5074 | T_013357b304e06f6e | 3 | 97556336,40348946,59581480,9742784,12375297 | 2 | T1 | 126 | 79/79 | 1 | 40 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 36 | yaosheng:cap2 | 5081 | T_487818d888b57865 | 2 | 19642774,42141493,59581480,70488851,64491754 | 8 | T1 | 130 | 77/77 | 0 | 37 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 37 | yaosheng:cap2 | 5087 | T_8767380d4f0f8f9f | 17 | 25661743,70088809,20932152,56651978,59581480 | 5 | T1 | 124 | 75/75 | 0 | 44 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 38 | yaosheng:cap2 | 5095 | T_487818d888b57865 | 2 | 70488851,64491754,97268402,42141493,14558127 | 5 | T1 | 125 | 77/77 | 0 | 39 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 39 | yaosheng:free | 5008 | T_63a98ad8dbf15f48 | 28 | 59581480,70088809,59581480,94145021,97268402 | 5 | T1 | 131 | 79/79 | 0 | 37 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 40 | yaosheng:free | 5010 | T_c337582ddf8d12bd | 7 | 59581480,13597785,12375297,42141493,10266279 | 5 | T1 | 126 | 77/77 | 0 | 39 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 41 | yaosheng:free | 5011 | T_c337582ddf8d12bd | 7 | 59581480,70088809,70088809,12375297,97268402 | 2 | T1 | 123 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 42 | zhanji:free | 5012 | T_0c137f70a101f3fd | 3 | 94145021,36521307,30118811,74652966,79015062 | 2 | T1 | 194 | 140/140 | 1 | 86 | no | yes | [0, 8000] | yes | plan_guided_new_route |
| 43 | yaosheng:free | 5019 | T_c337582ddf8d12bd | 7 | 12375297,59581480,64491754,42141493,64491754 | 5 | T1 | 126 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 44 | yaosheng:free | 5020 | T_013357b304e06f6e | 3 | 59581480,9742784,14558127,64491754,70488851 | 2 | T1 | 125 | 79/79 | 0 | 40 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 45 | yaosheng:free | 5023 | T_63a98ad8dbf15f48 | 28 | 59581480,64491754,56651978,10266279,97268402 | 5 | T1 | 130 | 79/79 | 0 | 48 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 46 | yaosheng:free | 5024 | T_013357b304e06f6e | 3 | 59581480,9742784,59581480,42141493,14558127 | 8 | T1 | 134 | 79/79 | 0 | 41 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 47 | zhanji:free | 5026 | T_0c137f70a101f3fd | 3 | 20455229,59438930,30118811,84192580,86605184 | 8 | T1 | 205 | 140/140 | 1 | 91 | no | yes | [0, 8000] | yes | plan_guided_new_route |
| 48 | yaosheng:free | 5026 | T_487818d888b57865 | 2 | 13597785,59581480,42141493,70488851,97268402 | 5 | T1 | 125 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 49 | yaosheng:free | 5027 | T_c337582ddf8d12bd | 7 | 56651978,13597785,59581480,64491754,42141493 | 5 | T1 | 126 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 50 | yaosheng:free | 5028 | T_013357b304e06f6e | 3 | 97268402,59581480,9742784,70488851,13597785 | 5 | T1 | 131 | 79/79 | 1 | 37 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 51 | yaosheng:free | 5029 | T_c337582ddf8d12bd | 7 | 59581480,13597785,56651978,23434538,12375297 | 5 | T1 | 128 | 77/77 | 0 | 56 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 52 | yaosheng:free | 5034 | T_c337582ddf8d12bd | 7 | 10266279,59581480,94145021,12375297,59438930 | 5 | T1 | 127 | 77/77 | 0 | 42 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 53 | yaosheng:free | 5037 | T_013357b304e06f6e | 3 | 13597785,42141493,9742784,59581480,97556336 | 5 | T1 | 130 | 79/79 | 1 | 38 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 54 | yaosheng:free | 5039 | T_013357b304e06f6e | 3 | 59581480,70088809,97556336,12375297,9742784 | 5 | T1 | 131 | 79/79 | 1 | 37 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 55 | yaosheng:free | 5041 | T_013357b304e06f6e | 3 | 12375297,14558127,9742784,59581480,70088809 | 2 | T1 | 125 | 79/79 | 1 | 40 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 56 | yaosheng:free | 5043 | T_c337582ddf8d12bd | 7 | 97268402,97556336,12375297,59581480,70488851 | 2 | T1 | 121 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 57 | yaosheng:free | 5045 | T_487818d888b57865 | 2 | 10266279,70488851,42141493,64491754,59581480 | 5 | T1 | 124 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 58 | yaosheng:free | 5047 | T_c337582ddf8d12bd | 7 | 10266279,14558127,59581480,12375297,59438930 | 2 | T1 | 122 | 77/77 | 0 | 42 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 59 | yaosheng:free | 5052 | T_63a98ad8dbf15f48 | 28 | 97268402,59581480,97268402,23434538,59581480 | 5 | T1 | 131 | 79/79 | 0 | 58 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 60 | yaosheng:free | 5054 | T_0882c35e25d2b2a3 | 26 | 9742784,97556336,23434538,59581480,12375297 | 5 | T1 | 128 | 79/79 | 1 | 38 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 61 | yaosheng:free | 5058 | T_c337582ddf8d12bd | 7 | 10266279,59581480,56651978,70088809,12375297 | 8 | T1 | 132 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 62 | zhanji:free | 5063 | T_0c137f70a101f3fd | 3 | 36521307,20455229,84192580,30118811,14025912 | 8 | T1 | 205 | 140/140 | 1 | 89 | no | yes | [0, 8000] | yes | plan_guided_new_route |
| 63 | yaosheng:free | 5064 | T_c337582ddf8d12bd | 7 | 70488851,97556336,13597785,59581480,24092792 | 2 | T1 | 121 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 64 | yaosheng:free | 5065 | T_c337582ddf8d12bd | 7 | 12375297,59581480,13597785,14558127,12375297 | 2 | T1 | 122 | 77/77 | 0 | 40 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 65 | yaosheng:free | 5071 | T_c337582ddf8d12bd | 7 | 24092792,10266279,12375297,12375297,56651978 | 5 | T1 | 126 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 66 | yaosheng:free | 5072 | T_0882c35e25d2b2a3 | 26 | 97268402,23434538,64491754,70488851,97556336 | 8 | T1 | 131 | 79/79 | 1 | 37 | no | yes | [-1500, 8000] | yes | plan_guided_new_route |
| 67 | yaosheng:free | 5075 | T_013357b304e06f6e | 3 | 59581480,12375297,13597785,64491754,97268402 | 5 | T1 | 131 | 79/79 | 0 | 37 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 68 | yaosheng:free | 5079 | T_42edd28cd7268b86 | 7 | 13597785,14558127,56651978,70488851,23434538 | 8 | T1 | 95 | 55/55 | 0 | 39 | yes | yes | [0, 8000] | yes | original_plan_complete_execution |
| 69 | yaosheng:free | 5082 | T_c337582ddf8d12bd | 7 | 97556336,64491754,12375297,24092792,59581480 | 2 | T1 | 121 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 70 | yaosheng:free | 5086 | T_013357b304e06f6e | 3 | 59581480,9742784,70488851,59438930,64491754 | 5 | T1 | 131 | 79/79 | 0 | 42 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 71 | yaosheng:free | 5094 | T_c337582ddf8d12bd | 7 | 12375297,59581480,10266279,12375297,59581480 | 5 | T1 | 127 | 77/77 | 0 | 38 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 72 | yaosheng:free | 5097 | T_013357b304e06f6e | 3 | 13597785,64491754,12375297,9742784,70088809 | 2 | T1 | 125 | 79/79 | 0 | 37 | yes | yes | [-1500, 8000] | yes | original_plan_complete_execution |
| 73 | yaosheng:free | 5099 | T_c337582ddf8d12bd | 7 | 13597785,94145021,14558127,12375297,59581480 | 5 | T1 | 129 | 77/77 | 0 | 46 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 74 | yaosheng:free | 5100 | T_c337582ddf8d12bd | 7 | 59581480,12375297,64491754,12375297,42141493 | 8 | T1 | 132 | 77/77 | 0 | 39 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 75 | yaosheng:singleton | 5020 | T_8767380d4f0f8f9f | 17 | 56897896,9742784,25661743,59581480,71971554 | 2 | T1 | 119 | 75/75 | 0 | 34 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |
| 76 | yaosheng:singleton | 5055 | T_8767380d4f0f8f9f | 17 | 40348946,97268402,59581480,9742784,94145021 | 2 | T1 | 119 | 75/75 | 0 | 34 | yes | yes | [-1900, 8000] | yes | original_plan_complete_execution |

## Interpretation

- Every one of the 76 matched samples is a new seed/hand drawn from the frozen R20 acceptance block (seeds 5001-5100); none of the 21 source tactics was discovered on those seeds (R18 cases use seeds 2-57). The plan never receives the source answer route or the current seed's hidden deck order as an input.
- `root_prefix` is recomputed from the seed and consists only of opponent decline actions (`to_ep`/`no_chain`) plus forced viewer `no_chain` responses; it contains no viewer proactive decision.
- `plan_over_matched=76/76` is therefore a genuine cross-hand and mostly cross-deck parametric-plan transfer result. It is not the same thing as direct route replay (0/76), nor all 'same plan': the table separates complete plan execution, alternative resources (substitutions), entity/sequence re-binding, repair-assisted wins, and H1 search wins.
- Unseen-order swap tests (reverse own deck after the 6-card opening, swap hidden opponent cards, reverse own extra deck) identify any sample whose plan depends on hidden order or on source-route entity indices; such samples are not public-strategy executable without re-selection.
- R20 taxonomy D groups 74 matched plan-only wins and B groups 2 semantic wins. This audit decomposes the 74 D cases: 57 execute the extracted plan op sequence with source-route identity (no substitution), 19 use alternative resources/entity re-binding (substitution_pairs=19) and are categorized as `plan_guided_new_route`; 21 also had an H1 fixed-order search win. No repair was needed in re-run (repair_wins=0; R20 audit's repair wins came from different prefix/search budget handling).
- Rescue case: yaosheng cap2 seed 5072 — primary tactic T_013357b304e06f6e diverges at op 43/79, while another matched tactic T_63a98ad8dbf15f48 wins on T1. This is an offline tactic-order/restart dependency (first tactic choice is not public-deterministic unless an explicit selection rule chooses the winner); it is the one record counted as non-public-strategy executable.
- Extra-deck-order sensitivity: zhanji base seed 5071 with tactic T_0c137f70a101f3fd wins under base, unseen-main-deck reverse and opponent hidden swap, but fails when the own extra deck order is reversed. Replay showed the route diverges at index 173: after the same three Link materials are selected, the reversed world's `SELECT_UNSELECT_CARD` prompt offers only `cancel` at step 172 while the base world still offers the third material `c59859086`; the next `SELECT_IDLECMD` then cannot match op 128. This is an engine extra-order-bound entity/prompt artifact, not use of hidden main-deck order or opponent hand; it reduces invariant count to 75/76 and is retained as a known limitation.
