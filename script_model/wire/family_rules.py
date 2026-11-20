"""Partial-support rules for candidate families; matching sites never grants verification."""

FAMILIES = {
    "LP_RECOVER": {"status": "partial_support", "mapper_available": True,
                   "rules": ["Duel.Recover(玩家,数量,reason)→LP_RECOVER；"
                             "数量仅字面量记录，quantity 恒 None（动态数值未追踪）"]},
    "DESTROY": {"status": "partial_support", "mapper_available": True,
                "rules": ["Duel.Destroy(组,reason)→DESTROY；目标表达式保真"
                          "（_src 摘要），quantity 恒 None"]},
    "SEARCH": {"status": "partial_support", "mapper_available": True,
               "rules": ["Duel.SendtoHand 组实参赋值时点来源：LOCATION_DECK 选卡→"
                         "confirmed、显式非 DECK→规则排除不落记录、否则 unresolved；"
                         "跨函数/遮蔽视为未解析"]},
    "DRAW": {"status": "partial_support", "mapper_available": True,
             "rules": ["Duel.Draw(玩家,张数,reason)→DRAW 候选；player/张数/reason "
                       "保留原始表达式，张数字面量可解析、动态记 None；不默认 "
                       "DRAW_PURE——抽后 reveal/discard/return/banish 细分与对象"
                       "归属未证明；字面量张数≤0 规则排除"]},
    "LP_DAMAGE": {"status": "partial_support", "mapper_available": True,
                  "rules": ["Duel.Damage(玩家,数值,reason)→LP_DAMAGE 候选；参数"
                            "保留同 DRAW，对象玩家以原始表达式为准、不默认对方；"
                            "字面量数值≤0 规则排除"]},
    "SEND_TO_GY": {"status": "partial_support", "mapper_available": True,
                   "rules": ["Duel.SendtoGrave(目标,reason)→SEND_TO_GY 调用候选；"
                             "目标/reason 摘要+参数 Pointer，缺参为 None；"
                             "来源、数量、成功送墓及破坏/丢弃语义未证明"]},
    "BANISH": {"status": "partial_support", "mapper_available": True,
               "rules": ["Duel.Remove(目标,pos,reason)→BANISH 调用候选；参数双轨"
                         "保留，缺参为 None；不默认表侧/里侧、对象或 cost/effect，"
                         "不推断 BANISH_SELF/BANISH_FACEDOWN 细分"]},
    "SEND_TO_HAND": {"status": "partial_support", "mapper_available": True,
                     "rules": ["Duel.SendtoHand(目标,接收玩家,reason) 基础调用候选；"
                               "保留参数 Pointer，不默认 BOUNCE/RECOVER/SELF_RETURN；"
                               "与既有 SEARCH 候选可共用 site，overlaps_with 明示"]},
    "SEND_TO_DECK": {"status": "partial_support", "mapper_available": True,
                     "rules": ["Duel.SendtoDeck(目标,接收玩家,sequence,reason) 候选；"
                               "参数原样保留，不默认主/额外卡组或 SPIN/RECOVER/"
                               "SHUFFLE_INTO_DECK 细分，不将 sequence 当成功洗牌证明"]},
    "SPECIAL_SUMMON": {"status": "partial_support", "mapper_available": True,
                       "rules": ["Duel.SpecialSummon 的直接请求候选；参数摘要和 Pointer "
                                 "保留，不默认卡组/墓地/额外来源、张数或成功次数"]},
    "SPECIAL_SUMMON_STEP": {"status": "partial_support", "mapper_available": True,
                            "rules": ["Duel.SpecialSummonStep 的步骤请求候选；同函数"
                                      "结构组可关联 Complete，但循环次数、条件和成功数未知"]},
    "SPECIAL_SUMMON_COMPLETE": {"status": "partial_support", "mapper_available": True,
                                "rules": ["Duel.SpecialSummonComplete 是完成协议事件，"
                                          "不作为额外特召动作；契约 arity=0，带参调用"
                                          "不落记录、site 记 unsupported；无本地闭合"
                                          "证据保持 unresolved"]},
}
