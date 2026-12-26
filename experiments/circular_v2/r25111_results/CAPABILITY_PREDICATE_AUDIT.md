# 185 个终场能力条件审计（R25.11.1 P1）

- 条件总数: 185；按结构分类计数: {"A_process_state": 1, "B_intermediate_resource": 18, "C_realized_resource_dep": 60, "D_counted_metric": 73, "D_legal_now": 12, "E_conditional_ability": 12, "F_win_condition": 1, "G_uncertain_or_meta": 8}；从未出现的死条件: 42；精确等价(概率向量全等)条件对: 1121。
- 分类是键名/结构映射（无权重）；原始信息全部保存在 `capability_predicates.json`。

## 分类说明

- A 搜索/过程状态: expand 等（已降级）。
- B 中间资源: normal_unused、hand_ge、field_ge、grave_lf_ge。
- C 已兑现资源/依赖手牌: hand_ge_reach/legal。
- D 当前可发动能力/计数: legal:*、total/legal_ge、joint_*。
- E 条件性后续能力: reach:* / normal_reach:*。
- F 胜利条件: lethal。
- G 不确定/元条件: 其余。

## 条件明细

| g | condition | class | pos | maxU | maxL |
|---|---|---|---|---|---|
| 0 | expand | A_process_state | 16356 | 0.9600 | 0.9600 |
| 1 | normal_unused | B_intermediate_resource | 16384 | 1.0000 | 1.0000 |
| 2 | lethal | F_win_condition | 0 | 0.0000 | 0.0000 |
| 3 | reach:grave:bounce | E_conditional_ability | 12221 | 0.9193 | 0.9193 |
| 4 | legal:grave:bounce | D_legal_now | 0 | 0.0000 | 0.0000 |
| 5 | normal_reach:grave:bounce | E_conditional_ability | 9162 | 0.5771 | 0.5771 |
| 6 | normal_legal:grave:bounce | D_legal_now | 0 | 0.0000 | 0.0000 |
| 7 | reach:lock:continuous | E_conditional_ability | 16024 | 0.9193 | 0.9193 |
| 8 | legal:lock:continuous | D_legal_now | 0 | 0.0000 | 0.0000 |
| 9 | normal_reach:lock:continuous | E_conditional_ability | 12076 | 0.5771 | 0.5771 |
| 10 | normal_legal:lock:continuous | D_legal_now | 0 | 0.0000 | 0.0000 |
| 11 | reach:protect:destroy | E_conditional_ability | 12288 | 0.3376 | 0.3376 |
| 12 | legal:protect:destroy | D_legal_now | 0 | 0.0000 | 0.0000 |
| 13 | normal_reach:protect:destroy | E_conditional_ability | 9068 | 0.1729 | 0.1729 |
| 14 | normal_legal:protect:destroy | D_legal_now | 0 | 0.0000 | 0.0000 |
| 15 | reach:value:followup | E_conditional_ability | 16272 | 0.9193 | 0.9193 |
| 16 | legal:value:followup | D_legal_now | 16272 | 0.9193 | 0.9193 |
| 17 | normal_reach:value:followup | E_conditional_ability | 12141 | 0.5771 | 0.5771 |
| 18 | normal_legal:value:followup | D_legal_now | 12141 | 0.5771 | 0.5771 |
| 19 | total_ge:value:followup:2 | D_counted_metric | 15401 | 0.8839 | 0.8486 |
| 20 | total_ge:value:followup:3 | D_counted_metric | 11177 | 0.7411 | 0.3145 |
| 21 | total_ge:value:followup:4 | D_counted_metric | 5760 | 0.0396 | 0.0000 |
| 22 | legal_ge:value:followup:2 | D_counted_metric | 14594 | 0.8442 | 0.6222 |
| 23 | legal_ge:value:followup:3 | D_counted_metric | 10031 | 0.3423 | 0.0000 |
| 24 | reach:value:next_turn | E_conditional_ability | 16087 | 0.9193 | 0.9193 |
| 25 | legal:value:next_turn | D_legal_now | 16087 | 0.9193 | 0.9193 |
| 26 | normal_reach:value:next_turn | E_conditional_ability | 12195 | 0.5771 | 0.5771 |
| 27 | normal_legal:value:next_turn | D_legal_now | 12195 | 0.5771 | 0.5771 |
| 28 | total_ge:value:next_turn:2 | D_counted_metric | 14782 | 0.8262 | 0.8262 |
| 29 | total_ge:value:next_turn:3 | D_counted_metric | 9144 | 0.2968 | 0.2968 |
| 30 | legal_ge:value:next_turn:2 | D_counted_metric | 14782 | 0.8262 | 0.8262 |
| 31 | legal_ge:value:next_turn:3 | D_counted_metric | 9144 | 0.2968 | 0.2968 |
| 32 | reach:value:recycle | E_conditional_ability | 16087 | 0.9193 | 0.9193 |
| 33 | legal:value:recycle | D_legal_now | 16087 | 0.9193 | 0.9193 |
| 34 | normal_reach:value:recycle | E_conditional_ability | 12195 | 0.5771 | 0.5771 |
| 35 | normal_legal:value:recycle | D_legal_now | 12195 | 0.5771 | 0.5771 |
| 36 | total_ge:value:recycle:2 | D_counted_metric | 14782 | 0.8262 | 0.8262 |
| 37 | total_ge:value:recycle:3 | D_counted_metric | 9144 | 0.2968 | 0.2968 |
| 38 | legal_ge:value:recycle:2 | D_counted_metric | 14782 | 0.8262 | 0.8262 |
| 39 | legal_ge:value:recycle:3 | D_counted_metric | 9144 | 0.2968 | 0.2968 |
| 40 | joint_reach:grave:bounce+lock:continuous | D_counted_metric | 12072 | 0.9193 | 0.9193 |
| 41 | joint_legal:grave:bounce+lock:continuous | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 42 | joint_reach:grave:bounce+protect:destroy | D_counted_metric | 9015 | 0.2836 | 0.2836 |
| 43 | joint_legal:grave:bounce+protect:destroy | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 44 | joint_reach:grave:bounce+value:followup | D_counted_metric | 12221 | 0.9193 | 0.9193 |
| 45 | joint_legal:grave:bounce+value:followup | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 46 | joint_reach:grave:bounce+value:next_turn | D_counted_metric | 12089 | 0.9193 | 0.9193 |
| 47 | joint_legal:grave:bounce+value:next_turn | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 48 | joint_reach:grave:bounce+value:recycle | D_counted_metric | 12089 | 0.9193 | 0.9193 |
| 49 | joint_legal:grave:bounce+value:recycle | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 50 | joint_reach:lock:continuous+protect:destroy | D_counted_metric | 11191 | 0.2968 | 0.2968 |
| 51 | joint_legal:lock:continuous+protect:destroy | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 52 | joint_reach:lock:continuous+value:followup | D_counted_metric | 15742 | 0.9193 | 0.9193 |
| 53 | joint_legal:lock:continuous+value:followup | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 54 | joint_reach:lock:continuous+value:next_turn | D_counted_metric | 16024 | 0.9193 | 0.9193 |
| 55 | joint_legal:lock:continuous+value:next_turn | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 56 | joint_reach:lock:continuous+value:recycle | D_counted_metric | 16024 | 0.9193 | 0.9193 |
| 57 | joint_legal:lock:continuous+value:recycle | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 58 | joint_reach:protect:destroy+value:followup | D_counted_metric | 12204 | 0.2968 | 0.2968 |
| 59 | joint_legal:protect:destroy+value:followup | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 60 | joint_reach:protect:destroy+value:next_turn | D_counted_metric | 11686 | 0.2968 | 0.2968 |
| 61 | joint_legal:protect:destroy+value:next_turn | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 62 | joint_reach:protect:destroy+value:recycle | D_counted_metric | 11686 | 0.2968 | 0.2968 |
| 63 | joint_legal:protect:destroy+value:recycle | D_counted_metric | 0 | 0.0000 | 0.0000 |
| 64 | joint_reach:value:followup+value:next_turn | D_counted_metric | 15839 | 0.9193 | 0.9193 |
| 65 | joint_legal:value:followup+value:next_turn | D_counted_metric | 15677 | 0.9193 | 0.9193 |
| 66 | joint_reach:value:followup+value:recycle | D_counted_metric | 15839 | 0.9193 | 0.9193 |
| 67 | joint_legal:value:followup+value:recycle | D_counted_metric | 15677 | 0.9193 | 0.9193 |
| 68 | joint_reach:value:next_turn+value:recycle | D_counted_metric | 16087 | 0.9193 | 0.9193 |
| 69 | joint_legal:value:next_turn+value:recycle | D_counted_metric | 16087 | 0.9193 | 0.9193 |
| 70 | hand_ge:1 | B_intermediate_resource | 16384 | 1.0000 | 1.0000 |
| 71 | hand_ge:2 | B_intermediate_resource | 16384 | 1.0000 | 1.0000 |
| 72 | hand_ge:3 | B_intermediate_resource | 16384 | 1.0000 | 1.0000 |
| 73 | hand_ge:4 | B_intermediate_resource | 16384 | 1.0000 | 1.0000 |
| 74 | hand_ge:5 | B_intermediate_resource | 16384 | 1.0000 | 1.0000 |
| 75 | field_ge:1 | B_intermediate_resource | 16343 | 0.9600 | 0.9600 |
| 76 | field_ge:2 | B_intermediate_resource | 16104 | 0.9266 | 0.9266 |
| 77 | field_ge:3 | B_intermediate_resource | 15686 | 0.9193 | 0.9193 |
| 78 | field_ge:4 | B_intermediate_resource | 13601 | 0.3829 | 0.3829 |
| 79 | field_ge:5 | B_intermediate_resource | 6228 | 0.0011 | 0.0011 |
| 80 | grave_lf_ge:1 | B_intermediate_resource | 16272 | 0.9193 | 0.9193 |
| 81 | grave_lf_ge:2 | B_intermediate_resource | 16151 | 0.9193 | 0.9193 |
| 82 | grave_lf_ge:3 | B_intermediate_resource | 15660 | 0.9193 | 0.9193 |
| 83 | grave_lf_ge:4 | B_intermediate_resource | 14190 | 0.9193 | 0.9193 |
| 84 | grave_lf_ge:5 | B_intermediate_resource | 11700 | 0.7949 | 0.7949 |
| 85 | grave_lf_ge:6 | B_intermediate_resource | 10416 | 0.6419 | 0.6419 |
| 86 | grave_lf_ge:7 | B_intermediate_resource | 6768 | 0.0598 | 0.0598 |
| 87 | beh_legal_ge:1 | D_counted_metric | 16272 | 0.9193 | 0.9193 |
| 88 | beh_legal_ge:2 | D_counted_metric | 15812 | 0.8662 | 0.8262 |
| 89 | beh_legal_ge:3 | D_counted_metric | 13127 | 0.5874 | 0.2970 |
| 90 | beh_legal_ge:4 | D_counted_metric | 8952 | 0.2967 | 0.2967 |
| 91 | beh_conditional_ge:1 | D_counted_metric | 12221 | 0.9193 | 0.9193 |
| 92 | beh_conditional_ge:2 | D_counted_metric | 12221 | 0.9193 | 0.9193 |
| 93 | beh_static_ge:1 | D_counted_metric | 16144 | 0.9600 | 0.9600 |
| 94 | beh_static_ge:2 | D_counted_metric | 11191 | 0.2968 | 0.2968 |
| 95 | beh_total_ge:1 | D_counted_metric | 16356 | 0.9600 | 0.9600 |
| 96 | beh_total_ge:2 | D_counted_metric | 16134 | 0.9193 | 0.9193 |
| 97 | beh_total_ge:3 | D_counted_metric | 15852 | 0.9193 | 0.9193 |
| 98 | beh_total_ge:4 | D_counted_metric | 15155 | 0.9193 | 0.9193 |
| 99 | beh_total_ge:5 | D_counted_metric | 13491 | 0.8218 | 0.8218 |
| 100 | beh_total_ge:6 | D_counted_metric | 10961 | 0.3870 | 0.3697 |
| 101 | beh_total_ge:7 | D_counted_metric | 6204 | 0.2681 | 0.2681 |
| 102 | beh_total_ge:8 | D_counted_metric | 3240 | 0.0419 | 0.0419 |
| 103 | cat_grave_total_ge:1 | D_counted_metric | 12221 | 0.9193 | 0.9193 |
| 104 | cat_lock_total_ge:1 | D_counted_metric | 16024 | 0.9193 | 0.9193 |
| 105 | cat_protect_total_ge:1 | D_counted_metric | 12288 | 0.3376 | 0.3376 |
| 106 | cat_value_legal_ge:1 | D_counted_metric | 16272 | 0.9193 | 0.9193 |
| 107 | cat_value_legal_ge:2 | D_counted_metric | 15812 | 0.8662 | 0.8262 |
| 108 | cat_value_legal_ge:3 | D_counted_metric | 13127 | 0.5874 | 0.2970 |
| 109 | cat_value_legal_ge:4 | D_counted_metric | 8952 | 0.2967 | 0.2967 |
| 110 | cat_value_total_ge:1 | D_counted_metric | 16272 | 0.9193 | 0.9193 |
| 111 | cat_value_total_ge:2 | D_counted_metric | 15974 | 0.9193 | 0.9193 |
| 112 | cat_value_total_ge:3 | D_counted_metric | 13586 | 0.8218 | 0.8218 |
| 113 | cat_value_total_ge:4 | D_counted_metric | 11508 | 0.3233 | 0.2968 |
| 114 | cat_value_total_ge:5 | D_counted_metric | 4536 | 0.2678 | 0.2678 |
| 115 | cat_disruption_total_ge:1 | D_counted_metric | 16071 | 0.9193 | 0.9193 |
| 116 | cat_disruption_total_ge:2 | D_counted_metric | 12072 | 0.9193 | 0.9193 |
| 117 | hand_ge_reach:1:grave:bounce | C_realized_resource_dep | 12221 | 0.9193 | 0.9193 |
| 118 | hand_ge_legal:1:grave:bounce | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 119 | hand_ge_reach:1:lock:continuous | C_realized_resource_dep | 16024 | 0.9193 | 0.9193 |
| 120 | hand_ge_legal:1:lock:continuous | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 121 | hand_ge_reach:1:protect:destroy | C_realized_resource_dep | 12288 | 0.3376 | 0.3376 |
| 122 | hand_ge_legal:1:protect:destroy | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 123 | hand_ge_reach:1:value:followup | C_realized_resource_dep | 16272 | 0.9193 | 0.9193 |
| 124 | hand_ge_legal:1:value:followup | C_realized_resource_dep | 16272 | 0.9193 | 0.9193 |
| 125 | hand_ge_reach:1:value:next_turn | C_realized_resource_dep | 16087 | 0.9193 | 0.9193 |
| 126 | hand_ge_legal:1:value:next_turn | C_realized_resource_dep | 16087 | 0.9193 | 0.9193 |
| 127 | hand_ge_reach:1:value:recycle | C_realized_resource_dep | 16087 | 0.9193 | 0.9193 |
| 128 | hand_ge_legal:1:value:recycle | C_realized_resource_dep | 16087 | 0.9193 | 0.9193 |
| 129 | hand_ge_reach:2:grave:bounce | C_realized_resource_dep | 12221 | 0.9193 | 0.9193 |
| 130 | hand_ge_legal:2:grave:bounce | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 131 | hand_ge_reach:2:lock:continuous | C_realized_resource_dep | 16024 | 0.9193 | 0.9193 |
| 132 | hand_ge_legal:2:lock:continuous | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 133 | hand_ge_reach:2:protect:destroy | C_realized_resource_dep | 12288 | 0.3376 | 0.3376 |
| 134 | hand_ge_legal:2:protect:destroy | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 135 | hand_ge_reach:2:value:followup | C_realized_resource_dep | 16272 | 0.9193 | 0.9193 |
| 136 | hand_ge_legal:2:value:followup | C_realized_resource_dep | 16272 | 0.9193 | 0.9193 |
| 137 | hand_ge_reach:2:value:next_turn | C_realized_resource_dep | 16087 | 0.9193 | 0.9193 |
| 138 | hand_ge_legal:2:value:next_turn | C_realized_resource_dep | 16087 | 0.9193 | 0.9193 |
| 139 | hand_ge_reach:2:value:recycle | C_realized_resource_dep | 16087 | 0.9193 | 0.9193 |
| 140 | hand_ge_legal:2:value:recycle | C_realized_resource_dep | 16087 | 0.9193 | 0.9193 |
| 141 | hand_ge_reach:3:grave:bounce | C_realized_resource_dep | 12221 | 0.9193 | 0.9193 |
| 142 | hand_ge_legal:3:grave:bounce | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 143 | hand_ge_reach:3:lock:continuous | C_realized_resource_dep | 16001 | 0.9193 | 0.9193 |
| 144 | hand_ge_legal:3:lock:continuous | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 145 | hand_ge_reach:3:protect:destroy | C_realized_resource_dep | 12288 | 0.3376 | 0.3376 |
| 146 | hand_ge_legal:3:protect:destroy | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 147 | hand_ge_reach:3:value:followup | C_realized_resource_dep | 16272 | 0.9193 | 0.9193 |
| 148 | hand_ge_legal:3:value:followup | C_realized_resource_dep | 16272 | 0.9193 | 0.9193 |
| 149 | hand_ge_reach:3:value:next_turn | C_realized_resource_dep | 16082 | 0.9193 | 0.9193 |
| 150 | hand_ge_legal:3:value:next_turn | C_realized_resource_dep | 16082 | 0.9193 | 0.9193 |
| 151 | hand_ge_reach:3:value:recycle | C_realized_resource_dep | 16082 | 0.9193 | 0.9193 |
| 152 | hand_ge_legal:3:value:recycle | C_realized_resource_dep | 16082 | 0.9193 | 0.9193 |
| 153 | hand_ge_reach:4:grave:bounce | C_realized_resource_dep | 12020 | 0.9193 | 0.9193 |
| 154 | hand_ge_legal:4:grave:bounce | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 155 | hand_ge_reach:4:lock:continuous | C_realized_resource_dep | 15453 | 0.9193 | 0.9193 |
| 156 | hand_ge_legal:4:lock:continuous | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 157 | hand_ge_reach:4:protect:destroy | C_realized_resource_dep | 12288 | 0.3376 | 0.3376 |
| 158 | hand_ge_legal:4:protect:destroy | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 159 | hand_ge_reach:4:value:followup | C_realized_resource_dep | 16272 | 0.9193 | 0.9193 |
| 160 | hand_ge_legal:4:value:followup | C_realized_resource_dep | 16272 | 0.9193 | 0.9193 |
| 161 | hand_ge_reach:4:value:next_turn | C_realized_resource_dep | 14292 | 0.9193 | 0.9193 |
| 162 | hand_ge_legal:4:value:next_turn | C_realized_resource_dep | 14292 | 0.9193 | 0.9193 |
| 163 | hand_ge_reach:4:value:recycle | C_realized_resource_dep | 14292 | 0.9193 | 0.9193 |
| 164 | hand_ge_legal:4:value:recycle | C_realized_resource_dep | 14292 | 0.9193 | 0.9193 |
| 165 | hand_ge_reach:5:grave:bounce | C_realized_resource_dep | 8064 | 0.7003 | 0.7003 |
| 166 | hand_ge_legal:5:grave:bounce | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 167 | hand_ge_reach:5:lock:continuous | C_realized_resource_dep | 10664 | 0.9193 | 0.9193 |
| 168 | hand_ge_legal:5:lock:continuous | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 169 | hand_ge_reach:5:protect:destroy | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 170 | hand_ge_legal:5:protect:destroy | C_realized_resource_dep | 0 | 0.0000 | 0.0000 |
| 171 | hand_ge_reach:5:value:followup | C_realized_resource_dep | 12626 | 0.9193 | 0.7005 |
| 172 | hand_ge_legal:5:value:followup | C_realized_resource_dep | 12626 | 0.9193 | 0.2689 |
| 173 | hand_ge_reach:5:value:next_turn | C_realized_resource_dep | 8508 | 0.6994 | 0.6994 |
| 174 | hand_ge_legal:5:value:next_turn | C_realized_resource_dep | 8508 | 0.6994 | 0.6994 |
| 175 | hand_ge_reach:5:value:recycle | C_realized_resource_dep | 8508 | 0.6994 | 0.6994 |
| 176 | hand_ge_legal:5:value:recycle | C_realized_resource_dep | 8508 | 0.6994 | 0.6994 |
| 177 | hand_ge_beh_equal | G_uncertain_or_meta | 0 | 0.0000 | 0.0000 |
| 178 | hand_ge_beh_equal | G_uncertain_or_meta | 0 | 0.0000 | 0.0000 |
| 179 | hand_ge_beh_equal | G_uncertain_or_meta | 0 | 0.0000 | 0.0000 |
| 180 | hand_ge_beh_equal | G_uncertain_or_meta | 0 | 0.0000 | 0.0000 |
| 181 | hand_ge_beh_equal | G_uncertain_or_meta | 0 | 0.0000 | 0.0000 |
| 182 | hand_ge_beh_equal | G_uncertain_or_meta | 0 | 0.0000 | 0.0000 |
| 183 | hand_ge_beh_equal | G_uncertain_or_meta | 0 | 0.0000 | 0.0000 |
| 184 | hand_ge_beh_equal | G_uncertain_or_meta | 16356 | 0.9600 | 0.9600 |

## 删除/合并/降级原因记录

- expand is classified A and downgraded to debug statistic
- reach/normal_reach/legal families include repeated metrics; exact-equivalent pairs are listed for no-weight dedupe
- dead conditions (never positive over all 16384 vectors) can be dropped from optimization masks without changing ordering
- no cross-class value ranking is introduced

- 死条件示例: `lethal`, `legal:grave:bounce`, `normal_legal:grave:bounce`, `legal:lock:continuous`, `normal_legal:lock:continuous`, `legal:protect:destroy`, `normal_legal:protect:destroy`, `joint_legal:grave:bounce+lock:continuous`, `joint_legal:grave:bounce+protect:destroy`, `joint_legal:grave:bounce+value:followup`, `joint_legal:grave:bounce+value:next_turn`, `joint_legal:grave:bounce+value:recycle`, `joint_legal:lock:continuous+protect:destroy`, `joint_legal:lock:continuous+value:followup`, `joint_legal:lock:continuous+value:next_turn`, `joint_legal:lock:continuous+value:recycle`, `joint_legal:protect:destroy+value:followup`, `joint_legal:protect:destroy+value:next_turn`, `joint_legal:protect:destroy+value:recycle`, `hand_ge_legal:1:grave:bounce`
- 精确等价条件对示例: `[["normal_unused", "hand_ge:1"], ["normal_unused", "hand_ge:2"], ["normal_unused", "hand_ge:3"], ["normal_unused", "hand_ge:4"], ["normal_unused", "hand_ge:5"], ["lethal", "legal:grave:bounce"], ["lethal", "normal_legal:grave:bounce"], ["lethal", "legal:lock:continuous"], ["lethal", "normal_legal:lock:continuous"], ["lethal", "legal:protect:destroy"]]`
