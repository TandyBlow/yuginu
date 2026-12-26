# 相同起手下魏丝与路里对照（R25.10.2 P3）

配置定义: `{"A": "forbid Lurrie 97651498 use", "B": "forbid Wei 96576187 use", "C": "free search (both allowed)", "D": "free full concrete-deck search; identical to C under a concrete deck, C is reused as D", "E": "forbid both Wei and Lurrie"}`

严格支配按可达能力标签、HOPT 去重单位数、通召权可用性、剩余手牌、场上怪兽数、墓地光属性恶魔族数分别比较；不把任何一项折算成分数。

## A_one_keisheng
起手: `[98567237, 32864, 487395, 549481, 732302]`
- A_wei_only: status=EXHAUSTED_COMPLETE routes=6 normal_unused=True hand_max=5 field_max=0 grave_LF_max=1 units={"value:followup": 1}
- B_lurrie_only: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- C_both_free: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- E_block_both: status=EXHAUSTED_COMPLETE routes=6 normal_unused=True hand_max=5 field_max=0 grave_LF_max=1 units={"value:followup": 1}
- no_normal: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- forbid_hand_card: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_wei: status=EXHAUSTED_COMPLETE routes=2 normal_unused=True hand_max=5 field_max=0 grave_LF_max=1 units={"value:followup": 1}
- prefix_lurrie: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": false, "incomparable": true}`

## B_keisheng_any_hand
起手: `[98567237, 756652, 1184620, 1761063, 1784619]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=1 grave_LF_max=4 units={"grave:banish": 1, "hand:rip": 1, "value:followup": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=3 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1, "grave:bounce": 1}
- E_block_both: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=1 grave_LF_max=4 units={"grave:banish": 1, "hand:rip": 1, "value:followup": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- no_normal: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- forbid_hand_card: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- prefix_wei: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=3 units={"value:followup": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_lurrie: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": true, "incomparable": false}`

## C_keisheng_light_fiend
起手: `[98567237, 33746252, 32864, 487395, 549481]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=4 field_max=2 grave_LF_max=5 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1, "grave:bounce": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=7 units={"grave:bounce": 1, "value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=6 units={"grave:bounce": 1, "value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- E_block_both: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=4 field_max=2 grave_LF_max=6 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1, "grave:bounce": 1}
- no_normal: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- forbid_hand_card: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_wei: status=DEPTH_BOUNDED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_lurrie: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": false, "incomparable": true}`

## D_keisheng_normal_summon_lf
起手: `[98567237, 3557275, 32864, 487395, 549481]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 1, "value:recycle": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1, "grave:bounce": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=6 units={"grave:bounce": 1, "value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=6 units={"grave:bounce": 1, "value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1}
- E_block_both: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 1, "value:recycle": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1, "grave:bounce": 1}
- no_normal: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- forbid_hand_card: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_wei: status=DEPTH_BOUNDED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_lurrie: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": false, "incomparable": true}`

## E_keisheng_self_special
起手: `[98567237, 40159926, 32864, 487395, 549481]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=1 grave_LF_max=4 units={"grave:bounce": 1, "value:followup": 3, "grave:banish": 1, "hand:rip": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=6 units={"grave:bounce": 1, "value:followup": 4, "grave:banish": 1, "hand:rip": 1, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=6 units={"grave:bounce": 1, "value:followup": 4, "grave:banish": 1, "hand:rip": 1, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1}
- E_block_both: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=1 grave_LF_max=4 units={"grave:bounce": 1, "value:followup": 3, "grave:banish": 1, "hand:rip": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- no_normal: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=7 units={"value:followup": 4, "value:next_turn": 2, "value:recycle": 2, "grave:bounce": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1}
- forbid_hand_card: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=3 units={"value:followup": 3, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1}
- prefix_wei: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 3, "value:next_turn": 1, "value:recycle": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1, "grave:bounce": 1}
- prefix_lurrie: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=7 units={"value:followup": 4, "value:next_turn": 2, "value:recycle": 2, "grave:bounce": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": true, "incomparable": false}`

## F_keisheng_grave_effect
起手: `[98567237, 35699, 32864, 487395, 549481]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"grave:banish": 1, "hand:rip": 1, "value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1, "grave:bounce": 1}
- E_block_both: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"grave:banish": 1, "hand:rip": 1, "value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- no_normal: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- forbid_hand_card: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_wei: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_lurrie: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": false, "incomparable": true}`

## G_keisheng_independent_starter
起手: `[98567237, 28803166, 32864, 487395, 549481]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=4 units={"grave:bounce": 1, "value:followup": 3, "grave:banish": 1, "hand:rip": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=6 units={"value:followup": 2, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=6 units={"value:followup": 2, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- E_block_both: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=4 units={"grave:bounce": 1, "value:followup": 3, "grave:banish": 1, "hand:rip": 1, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- no_normal: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=5 units={"grave:bounce": 1, "value:followup": 4, "grave:banish": 1, "hand:rip": 1, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1}
- forbid_hand_card: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=6 units={"value:followup": 2, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- prefix_wei: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=5 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_lurrie: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=5 units={"value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": false, "incomparable": true}`

## H_keisheng_handtrap
起手: `[98567237, 14558127, 32864, 487395, 549481]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1, "grave:bounce": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=5 field_max=2 grave_LF_max=3 units={"value:followup": 2, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=3 units={"value:followup": 2, "value:next_turn": 2, "value:recycle": 2, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- E_block_both: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=3 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1, "grave:bounce": 1}
- no_normal: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- forbid_hand_card: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_wei: status=DEPTH_BOUNDED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=3 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- prefix_lurrie: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=4 units={"value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": false, "incomparable": true}`

## I_keisheng_two_components
起手: `[98567237, 96576187, 97651498, 32864, 487395]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=5 units={"grave:banish": 1, "hand:rip": 1, "value:followup": 2, "value:next_turn": 1, "value:recycle": 1, "lock:continuous": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=5 units={"value:followup": 5, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1, "grave:banish": 1, "hand:rip": 1, "lock:continuous": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=1 grave_LF_max=5 units={"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1, "grave:banish": 1, "hand:rip": 1}
- E_block_both: status=EXHAUSTED_COMPLETE routes=6 normal_unused=True hand_max=5 field_max=0 grave_LF_max=1 units={"value:followup": 1}
- no_normal: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=1 grave_LF_max=5 units={"value:followup": 5, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1, "grave:banish": 1, "hand:rip": 1}
- forbid_hand_card: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=1 grave_LF_max=5 units={"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_wei: status=BUDGET_EXHAUSTED routes=6 normal_unused=False hand_max=2 field_max=2 grave_LF_max=6 units={"value:followup": 3, "value:next_turn": 2, "value:recycle": 2, "grave:bounce": 1, "lock:continuous": 1, "grave:banish": 1, "hand:rip": 1}
- prefix_lurrie: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=7 units={"grave:bounce": 1, "value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "lock:continuous": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": false, "incomparable": true}`

## J_natural_five
起手: `[96576187, 97651498, 60764609, 28803166, 19000848]`
- A_wei_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=1 grave_LF_max=5 units={"value:followup": 5, "negate:effect": 1, "protect:destroy": 1, "value:next_turn": 3, "value:recycle": 3, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- B_lurrie_only: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=5 units={"value:followup": 6, "value:next_turn": 4, "value:recycle": 4, "negate:effect": 1, "protect:destroy": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- C_both_free: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=4 units={"value:followup": 6, "value:next_turn": 4, "value:recycle": 4, "negate:effect": 1, "protect:destroy": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- E_block_both: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=1 grave_LF_max=5 units={"value:followup": 5, "value:next_turn": 3, "value:recycle": 3, "negate:effect": 1, "protect:destroy": 1, "grave:bounce": 1, "grave:banish": 1, "hand:rip": 1}
- no_normal: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=4 field_max=2 grave_LF_max=5 units={"value:followup": 6, "value:next_turn": 4, "value:recycle": 4, "negate:effect": 1, "protect:destroy": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- forbid_hand_card: status=BUDGET_EXHAUSTED routes=6 normal_unused=True hand_max=3 field_max=2 grave_LF_max=4 units={"value:followup": 6, "value:next_turn": 4, "value:recycle": 4, "negate:effect": 1, "protect:destroy": 1, "grave:banish": 1, "hand:rip": 1, "grave:bounce": 1}
- prefix_wei: status=EXHAUSTED_COMPLETE routes=1 normal_unused=True hand_max=5 field_max=0 grave_LF_max=0 units={"value:followup": 1}
- prefix_lurrie: status=EXHAUSTED_COMPLETE routes=1 normal_unused=True hand_max=5 field_max=0 grave_LF_max=0 units={"value:followup": 1}
- 关系: `{"A_dominates_B": false, "B_dominates_A": true, "incomparable": false}`
