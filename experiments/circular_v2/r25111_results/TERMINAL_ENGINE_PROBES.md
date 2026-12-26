# 引擎分支探测（R25.11.1 P3）

- 历史验收运行: 160；失败: 11。

## 失败分组

```json
{
 "low_slot_high_expand": {
  "n_fail": 1,
  "hvecs": {
   "[0, 0, 1, 1, 0, 0, 0]": 1
  },
  "hands": [
   [
    3732747,
    97651498,
    96576187,
    756652,
    3606209
   ]
  ]
 },
 "high_coverage": {
  "n_fail": 1,
  "hvecs": {
   "[0, 0, 1, 1, 0, 0, 0]": 1
  },
  "hands": [
   [
    97651498,
    2906250,
    549481,
    3134241,
    96576187
   ]
  ]
 },
 "anti_grave_bounce": {
  "n_fail": 5,
  "hvecs": {
   "[0, 0, 1, 0, 1, 0, 0]": 3,
   "[0, 0, 0, 2, 0, 0, 0]": 1,
   "[0, 0, 1, 1, 0, 0, 0]": 1
  },
  "hands": [
   [
    28803166,
    97651498,
    2906250,
    1784619,
    4148264
   ],
   [
    96576187,
    3732747,
    96576187,
    1784619,
    2483611
   ],
   [
    28803166,
    2830619,
    3573512,
    97651498,
    2468169
   ],
   [
    2483611,
    97651498,
    28803166,
    2830619,
    732302
   ]
  ]
 },
 "random_a": {
  "n_fail": 3,
  "hvecs": {
   "[0, 0, 1, 1, 0, 0, 0]": 3
  },
  "hands": [
   [
    97651498,
    5464695,
    96576187,
    2906250,
    3606209
   ],
   [
    97651498,
    3606209,
    2311603,
    2830619,
    96576187
   ],
   [
    96576187,
    2830619,
    5053103,
    97651498,
    6103114
   ]
  ]
 },
 "random_b": {
  "n_fail": 1,
  "hvecs": {
   "[0, 0, 0, 1, 1, 0, 0]": 1
  },
  "hands": [
   [
    756652,
    28803166,
    6103114,
    96576187,
    5818798
   ]
  ]
 }
}
```

## 代表失败轨道

```json
{
 "hand": [
  3732747,
  97651498,
  96576187,
  756652,
  3606209
 ],
 "vec": [
  0,
  2,
  3,
  3,
  3,
  3,
  0
 ],
 "steps": [
  [
   "normal_summon",
   96576187,
   null,
   null,
   null,
   null
  ],
  [
   "link_summon",
   2463794,
   null,
   null,
   null,
   null
  ],
  [
   "activate",
   2463794,
   "e1",
   [
    28803166
   ],
   null,
   null
  ],
  [
   "trigger",
   28803166,
   "e1",
   [
    98567237
   ],
   null,
   null
  ],
  [
   "activate",
   98567237,
   "e2",
   null,
   null,
   null
  ],
  [
   "trigger",
   46640168,
   "e1",
   [
    2463794
   ],
   null,
   null
  ],
  [
   "activate",
   2463794,
   "e1",
   [
    28803166
   ],
   null,
   null
  ],
  [
   "link_summon",
   49867899,
   null,
   null,
   null,
   null
  ],
  [
   "activate",
   49867899,
   "e1",
   null,
   null,
   null
  ],
  [
   "trigger",
   28143384,
   "e1",
   [
    19000848
   ],
   null,
   null
  ]
 ],
 "ok": false,
 "mismatch": {
  "reason": "plan_step_not_offered",
  "prompt": "SELECT_IDLECMD",
  "player": 0,
  "note": "plan_step_not_offered",
  "step": {
   "op": "activate",
   "card": 2463794,
   "effect": "e1",
   "targets": [
    28803166
   ]
  },
  "available": [
   "to_ep",
   "shuffle_hand"
  ]
 },
 "unclosed_steps": 4,
 "zone_diffs": {
  "mzone": {
   "model": {
    "28143384": 1,
    "49867899": 1
   },
   "engine": {
    "46640168": 1
   }
  },
  "grave": {
   "model": {
    "2463794": 1,
    "19000848": 1,
    "28803166": 1,
    "46640168": 1,
    "96576187": 1
   },
   "engine": {
    "97651498": 1,
    "96576187": 1,
    "28803166": 1
   }
  }
 },
 "prompt_trace": [
  [
   "SELECT_IDLECMD",
   "summon:c96576187:2:2",
   1,
   "start_normal_summon"
  ],
  [
   "SELECT_PLACE",
   "place:0/4/0",
   1,
   "place"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   1,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   1,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ],
  [
   "SELECT_IDLECMD",
   "spsummon:c2463794:64:0",
   1,
   "start_link_summon"
  ],
  [
   "SELECT_UNSELECT_CARD",
   "unselect_pick:c96576187@p0:4:0:i0",
   2,
   "unselect_pick"
  ],
  [
   "SELECT_PLACE",
   "place:0/4/5",
   2,
   "place"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   2,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "chain:0:c2463794:d39420704:4:5",
   2,
   "chain_start"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   2,
   "chain_pass"
  ],
  [
   "SELECT_CARD",
   "select:c28803166@p0:1:0",
   3,
   "pending_card"
  ],
  [
   "SELECT_PLACE",
   "place:0/4/0",
   3,
   "place"
  ],
  [
   "SELECT_POSITION",
   "position:1",
   3,
   "position"
  ],
  [
   "SELECT_EFFECTYN",
   "yes:c28803166",
   3,
   "effectyn_yes"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   3,
   "chain_pass"
  ],
  [
   "SELECT_CARD",
   "select:c98567237@p0:1:0",
   4,
   "pending_card"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   4,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ],
  [
   "SELECT_IDLECMD",
   "activate:c98567237:16:2:d1577075793",
   4,
   "start_fusion_summon"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   4,
   "chain_pass"
  ],
  [
   "SELECT_CARD",
   "select:c46640168@p0:64:3",
   4,
   "pending_card"
  ],
  [
   "SELECT_UNSELECT_CARD",
   "unselect_pick:c97651498@p0:2:1:i0",
   4,
   "unselect_pick"
  ],
  [
   "SELECT_UNSELECT_CARD",
   "unselect_pick:c28803166@p0:4:0:i0",
   5,
   "unselect_pick"
  ],
  [
   "SELECT_PLACE",
   "place:0/4/0",
   5,
   "place"
  ],
  [
   "SELECT_POSITION",
   "position:1",
   5,
   "position"
  ],
  [
   "SELECT_EFFECTYN",
   "yes:c46640168",
   5,
   "effectyn_yes"
  ],
  [
   "SELECT_CARD",
   "select:c2463794@p0:16:1",
   6,
   "pending_card"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   6,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   6,
   "chain_pass"
  ],
  [
   "SELECT_CHAIN",
   "no_chain",
   0,
   "chain_pass"
  ]
 ]
}
```

## 分类结论

- **model_semantic_branch_error**: 46640168 e1 has two moves revive/to_hand (or_moves) over GRAVE/REMOVED; for an Extra Deck Link target in GRAVE ocgcore returned it to Extra Deck (add-to-hand branch) instead of reviving it, so the planned next activate of 2463794 from field was not offered. Model allowed a branch that engine chose differently.
- **engine_response_error**: replay wrapper only covered first/last SELECT_OPTION; this trace exposed no SELECT_OPTION for 46640168 and the prompt sequence selected grave target then returned to Extra Deck.
- **unmodeled_optional_branch**: model treats revive/to_hand as or_moves but does not record branch-specific target legality (Extra Deck monsters cannot be added to hand; add-to-hand becomes return to Extra Deck).

- 修复状态: diagnosed, not fully patched in this round

