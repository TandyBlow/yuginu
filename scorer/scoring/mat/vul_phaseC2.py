from model.card import get_trigger_condition, get_trigger_decl

"""vul_phaseC2 — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_TRAP
from math import comb

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, meta_value
from database.card_db import TYPE_COUNTER, TYPE_CONTINUOUS
from utils import clamp

def _vul_phaseC2(card, opp, profile, ctx, score):
    # P17: 触发条件脆弱性（Trigger Condition Vulnerability）
    # 对于依赖事件触发的效果（如"同调召唤成功时从手卡特召"），
    # 该卡在手卡等待触发窗口期间可能被对手干扰（手牌破坏、丢弃、除外等）
    trigger_vul_triggers = {
        TriggerCondition.ON_SYNCHRO_SUMMON,
        TriggerCondition.ON_FUSION_SUMMON,
        TriggerCondition.ON_XYZ_SUMMON,
        TriggerCondition.ON_LINK_SUMMON,
        TriggerCondition.ON_RITUAL_SUMMON,
        TriggerCondition.ON_PENDULUM_SUMMON,
        TriggerCondition.ON_SPECIAL_SUMMON,
    }
    has_trigger_wait = any(
        get_trigger_condition(full) in trigger_vul_triggers
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_trigger_wait:
        # 手牌破坏威胁估算
        hand_wait_vul = 0.0
        deck_size = max(len(opp), 40)
        for o_card in opp:
            for _, o_full, _ in iter_effect_groups_full(o_card, ROW_MAIN):
                # 检测手牌破坏效果（OPPONENT_HAND_DISRUPTION 原子读，parser 复刻 full_ot 扫描）
                _ohd = meta_value(o_full, 'OPPONENT_HAND_DISRUPTION', None)
                if _ohd is not None:
                    threat_val = _ohd['threat'] / deck_size * 5.0
                    hand_wait_vul += threat_val

        # 窗口存活概率折扣
        window_survival = 0.85  # 默认窗口大概率能存活到事件发生
        ritual_found = any(get_trigger_condition(full) == TriggerCondition.ON_RITUAL_SUMMON for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
        synchro_found = any(get_trigger_condition(full) == TriggerCondition.ON_SYNCHRO_SUMMON for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
        if ritual_found:
            window_survival = 0.70  # 仪式召唤窗口最窄
        elif synchro_found:
            window_survival = 0.80

        trigger_vul_penalty = hand_wait_vul * 1.5 + (1.0 - window_survival) * 2.0
        score = max(0.0, score - trigger_vul_penalty)

    # 陷阱卡后场存活脆弱性（Trap Backrow Survival Vulnerability）
    # 陷阱卡在发动前需盖放在场上至少一个回合，此间面临被对方魔陷破坏的风险
    # spec §6.3: 逐对手卡O_j计算threat_val = O_j在O中的投入数 / deck_size × 5
    # 然后根据去除卡的类型调整威胁值
    if card.ctype & TYPE_TRAP:
        backrow_threat = 0.0
        deck_size = max(len(opp), 40)
        for o_card in opp:
            for _, o_full, o_atoms in iter_effect_groups_full(o_card, ROW_MAIN):
                # 检测是否针对魔法·陷阱卡（SPELL_TRAP_REMOVAL 原子读，parser 复刻 full_ot 扫描）
                if not meta_value(o_full, 'SPELL_TRAP_REMOVAL', False):
                    continue
                for o_a in o_atoms:
                    if not o_a.type:
                        continue

                    # 基础威胁值 = 投入数(默认1)/deck_size × 5
                    threat_val = 1.0 / deck_size * 5.0

                    # 根据去除卡的类型调整威胁值
                    if o_a.type == "DESTROY":
                        # 单点去除 — 选场上1张魔法·陷阱卡破坏
                        threat_val *= 1.0
                    elif o_a.type in ("DESTROY_MASS", "DESTROY_MULTI"):
                        # 群体去除 — 对方场上的魔法·陷阱卡全部破坏
                        threat_val *= 1.5
                    elif o_a.type == "BANISH_FACEDOWN":
                        # 非破坏去除 — 选场上1张卡里侧表示除外
                        threat_val *= 1.3
                    elif o_a.type == "BOUNCE":
                        # 弹回风 — 场上1张魔法·陷阱卡回到持有者手卡
                        threat_val *= 0.8  # 可重新盖放，威胁较小
                    # 其他类型（BANISH, SPIN, SEND_TO_GY等）保持基础威胁值不变

                    backrow_threat += threat_val

        # 若陷阱卡为反击陷阱（spell_speed=3），可连锁去除发动
        if card.ctype & TYPE_COUNTER:
            backrow_threat *= 0.3
        elif card.ctype & TYPE_CONTINUOUS:
            backrow_threat *= 0.8

        # 窄窗口陷阱（如仅伤害步骤可发动）存活概率更低
        has_narrow_window = False
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            tc = get_trigger_decl(full).trigger_constraint
            if (tc is not None and getattr(tc, 'constraint_type', '') == 'OPPONENT_TURN'
                    and get_trigger_condition(full) == TriggerCondition.ON_DAMAGE_STEP):
                has_narrow_window = True
                break
        if has_narrow_window:
            backrow_threat *= 1.3

        # 陷阱卡盖放等待惩罚
        backrow_vul_penalty = backrow_threat * 2.0 + 1.0  # 至少1.0的盖放等待脆弱性保底
        backrow_vul_penalty = min(backrow_vul_penalty, 3.0)  # 上限3.0
        score = max(0.0, score - backrow_vul_penalty)
    return score
