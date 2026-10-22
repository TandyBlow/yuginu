"""Explicit clause/code review register for the 60 residual text-only cases.

Scope: text clause role and same-version V2 registered codes. This does not certify
helper closure, engine hooks, field equality, or whether the Lua script is correct.
"""
ALL = {
    1340142, 5309481, 10032958, 10489311, 13452889, 15935204, 18158397, 21908319,
    29307554, 33248692, 33407125, 34004470, 35638627, 38210374, 38383368, 38606913,
    39505816, 39892082, 40350910, 41160595, 47025270, 47274077, 48206762, 50916353,
    50939127, 52518793, 53485634, 61538782, 62742651, 63144961, 66226132, 66235877,
    67045745, 68280530, 69461394, 70969517, 72709014, 74095602, 74115234, 74694807,
    75560629, 76045757, 77372241, 79068663, 81336148, 81919143, 84430165, 85313220,
    85475641, 86062400, 87340664, 88341502, 90957527, 91512835, 91559748, 92015800,
    92607427, 93655221, 95825679, 98719226}


def review_for(cid):
    if cid not in ALL:
        return None
    reason, status, explanation = ('destruction_history_or_trigger_reference', 'clause_attribution_reviewed',
        '已逐项阅读提取子句及注册代码：破坏用作触发、历史筛选、伤害数值回指或战斗结果，未将其视为本效果主动破坏。')
    if cid in {40350910, 50939127, 67045745, 92015800, 95825679}:
        reason, explanation = ('protection_emitted_as_action',
            '提取子句中的破坏均处于抗性/禁止语境；对应 EFFECT_INDESTRUCTABLE_EFFECT/BATTLE，非主动破坏。')
    elif cid in {38210374, 66235877}:
        reason, explanation = ('automatic_destroy_rule_other_target',
            '脚本以 EFFECT_SELF_DESTROY 建立自动破坏规则，适用对象须沿装备/注册目标核实；不能等同普通 Duel.Destroy 或自身目标。')
    elif cid == 52518793:
        reason, explanation = ('destruction_replacement',
            '文本为丢弃同名卡防止本卡破坏；脚本注册 EFFECT_DESTROY_REPLACE。缺少“代替”字样不改变替代语义。')
    elif cid == 15935204:
        reason, explanation = ('destroy_redirect_and_trigger',
            '文本组合战斗破坏后改去卡组顶与自身被破坏时伤害；脚本 EFFECT_SEND_REPLACE/EFFECT_LEAVE_FIELD_REDIRECT 和 EVENT_DESTROYED 均须分开。')
    elif cid == 76045757:
        reason, explanation = ('response_condition_not_destroy_action',
            '破坏属于对方发动效果的响应条件；本效果执行无效，脚本 EVENT_CHAINING，不能从响应条件回补 DESTROY。')
    elif cid == 93655221:
        reason, explanation = ('response_condition_and_protection_not_destroy_action',
            '文本一处破坏描述响应条件，另一处描述装备后的保护；EVENT_CHAINING 与 EFFECT_INDESTRUCTABLE_EFFECT 分开承载这两条事实。')
    elif cid == 91559748:
        reason, explanation = ('attack_target_restriction_not_destroy_action',
            '“不破坏这张卡，就不能对昆虫族攻击”表述攻击对象限制；脚本 EFFECT_CANNOT_SELECT_BATTLE_TARGET，非执行破坏。')
    elif cid == 1340142:
        reason, status, explanation = ('text_script_action_disagreement', 'unresolved',
            '文本明确“特殊召唤无效，那些怪兽破坏”；s.disop 仅见 Duel.NegateSummon 和移除指示物，未证明破坏路径。不得推断文本错误或判 C。')
    elif cid == 33407125:
        reason, status, explanation = ('shared_engine_hook_unresolved', 'unresolved',
            '公共库 Auxiliary.LabrynthDestroyOp 检查卡号 33407125 的玩家效果后调用 Destroy；卡内直接调用链未连到该库函数，外部触发/引擎桥接尚未证明。')
    return {'card_id': cid, 'primary_reason': reason, 'status': status, 'explanation': explanation,
            'review_scope': 'frozen text clause + registered V2 codes; not whole-effect equivalence',
            'grade': '', 'whole_effect_equivalent': None}
