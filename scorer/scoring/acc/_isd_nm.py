from model.card import get_trigger_condition, get_trigger_decl

"""_isd_nm — 由 acc.py 拆出"""


from database.card_db import TYPE_MONSTER, TYPE_TRAP, TYPE_PENDULUM
from typing import Dict, List, Optional, Set, Tuple

from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN, iter_effect_groups, iter_effect_groups_full, meta_value, has_declaration
from database.card_db import TYPE_COUNTER, TYPE_CONTINUOUS, TYPE_RITUAL, TYPE_FIELD, TYPE_QUICKPLAY
from utils import clamp
from ._isd_small_b import _detect_implicit_zone_condition
from probability_tables import ZONE_OCCUPANCY_PROBS

def _isd_non_monster(card: Card, deck: List[Card]) -> float:
    """非怪兽卡(陷阱·魔法)ISD (spec §4.1.3/§4.1.4)"""
    base = 10.0
    
    if not (card.ctype & TYPE_MONSTER):
        # §4.1.3 魔法·陷阱卡ISD
        if card.ctype & TYPE_TRAP:
            base = 7.0  # §4.1.4: 陷阱卡基础ISD=7.0（需要盖放一回合才能发动）
            # §4.1.4 情境触发式陷阱的ISD微分调整
            trap_adj = 0.0
            for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
                tc = get_trigger_condition(full)
                # 泛用反击/无效类 → +1.5（可在对方大部分操作时发动）
                # 简化检测：卡有NEGATE原子且为非条件性
                has_broad_negate = any(
                    a.type in ('NEGATE_SUMMON', 'NEGATE_EFFECT_AND_DESTROY', 'NEGATE_EFFECT_UNTIL_END', 'NEGATE_EFFECT', 'NEGATE_ACTIVATION')
                    for a in atoms
                )
                if has_broad_negate:
                    trap_adj += 1.5
                # ON_ANY → +1.0
                if tc == TriggerCondition.ON_ANY:
                    trap_adj += 1.0
                # 战斗阶段触发 → -0.5
                if tc in (TriggerCondition.ON_ATTACK_DECLARED,
                          TriggerCondition.ON_BATTLE_DAMAGE,
                          TriggerCondition.ON_BATTLE_DESTROYED_OPPONENT_MONSTER):
                    trap_adj -= 0.5
                # 伤害步骤触发 → -1.0
                if tc in (TriggerCondition.ON_DAMAGE_STEP,
                          TriggerCondition.ON_DAMAGE_STEP_START,
                          TriggerCondition.ON_DAMAGE_STEP_CALC,
                          TriggerCondition.ON_DAMAGE_STEP_AFTER,
                          TriggerCondition.ON_DAMAGE_STEP_END):
                    trap_adj -= 1.0
                # 复合触发 → -1.5
                if tc == TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER:
                    trap_adj -= 1.5
                # 含额外场上条件 → -1.0
                if tc in (TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
                          TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
                          TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
                          TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
                          TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
                          TriggerCondition.ON_ACTIVATION_CONDITIONAL):
                    trap_adj -= 1.0
                # TriggerConstraint → 每个 -0.3（特殊类型有专用折扣）
                if get_trigger_decl(full).trigger_constraint is not None:
                    ct = get_trigger_decl(full).trigger_constraint.constraint_type
                    if ct == 'OPPONENT_TURN':
                        trap_adj -= 0.5  # 仅对方回合
                    elif ct == 'OWN_TURN':
                        trap_adj -= 0.3  # 仅自己回合
                    else:
                        trap_adj -= 0.3  # 每个其他TriggerConstraint -0.3
                # 可以从手卡发动 → ISD = 10.0（覆盖所有调整）
                if meta_value(full, 'ISD_MODIFIER', '') == "can_activate_from_hand":
                    base = 10.0
                    trap_adj = 0.0
            # 原有修正（叠加在上述情境修正之上）
            # 自肃惩罚（排除OPPONENT_ONLY正面封锁）
            has_self_lock = any(lock for _, full, _ in iter_effect_groups_full(card, ROW_MAIN) for lock in [a.declaration_payload for a in full if a.type == 'SELF_LOCK'] if lock.scope != 'OPPONENT_ONLY')
            if has_self_lock:
                trap_adj -= 1.0
            # 反击陷阱 → +1.0（Spell Speed 3）
            if card.ctype & TYPE_COUNTER:
                trap_adj += 1.0
            # 永续陷阱 → +0.5（留在场上持续影响）
            if card.ctype & TYPE_CONTINUOUS:
                trap_adj += 0.5
            # 应用调整
            if base != 10.0:  # 手坑路径已设为10.0，不应用其他调整
                base = clamp(base + trap_adj, 3.0, 10.0)
        else:
            # §4.1.3: 魔法卡类型ISD差异化
            if card.ctype & TYPE_RITUAL:
                # 仪式魔法：ISD = 6.0 + 检索卡修正
                base = 6.0
                # 若 D 中有能检索仪式魔法/仪式怪兽的卡 → +1.0 each（上限+3.0）
                ritual_search_bonus = 0.0
                for other in deck:
                    if other.cname == card.cname:
                        continue
                    for m, atoms in iter_effect_groups(other, ROW_MAIN):
                        for a in atoms:
                            if a.type and 'SEARCH' in a.type:
                                for sg in (a.scopes_groups or []):
                                    for s in sg:
                                        scope_val = getattr(s, 'value', '')
                                        scope_type = getattr(s, 'scope_type', '')
                                        if scope_type == 'CARD_TYPE' and scope_val in ('RITUAL', 'RITUAL_SPELL'):
                                            ritual_search_bonus += 1.0
                                            break
                                    else:
                                        continue
                                    break
                # 也检查效果文本中的仪式检索关键词（RITUAL_SEARCH_SUPPORT 声明原子读）
                for other in deck:
                    if other.cname == card.cname:
                        continue
                    if has_declaration(other, 'RITUAL_SEARCH_SUPPORT'):
                        ritual_search_bonus += 1.0
                base += min(ritual_search_bonus, 3.0)
            elif card.ctype & TYPE_FIELD:
                base = 9.5  # 场地魔法：可直接发动，但会被对方场地顶掉
            elif card.ctype & TYPE_QUICKPLAY:
                base = 9.0  # 速攻魔法：通常只能在自己回合发动
            else:
                base = 10.0  # 通常·永续·装备等魔法卡：直接发动，无特殊要求
        # §4.1.3: 隐式发动条件修正
        # ISD_adjusted = base_ISD × (1 - 0.2 × (1 - P(区域有卡))) (spec line 9007)
        zone_info = _detect_implicit_zone_condition(card)
        if zone_info[0] is not None:
            zone_name, has_all = zone_info
            P = ZONE_OCCUPANCY_PROBS.get(zone_name, 0.5)
            isd_mult = 1.0 - 0.2 * (1.0 - P)  # = 0.8 + 0.2×P
            if has_all:
                isd_mult *= 0.85  # "全部"额外折扣
            base *= isd_mult
        # §4.1.3: 对手卡组类型依赖的专项评分（relevance_scope_discount）
        # spec line 9012-9028: 检测效果是否仅对特定卡组类型有效
        if zone_info[0] is not None:
            zone_name, _ = zone_info
            if zone_name == 'PENDULUM_ZONE':
                # 灵摆区操作 = 仅在灵摆卡组对局中有价值
                pendulum_count = sum(
                    1 for c in deck
                    if c.ctype & TYPE_MONSTER
                    and c.ctype & TYPE_PENDULUM
                )
                monster_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER)
                pendulum_ratio = pendulum_count / max(monster_count, 1)
                pendulum_relevance = pendulum_ratio * 0.6 + 0.0
                relevance_scope_discount = min(1.0, 0.5 + pendulum_relevance)
                base *= relevance_scope_discount
                base = max(base, 1.0)
        return clamp(base, 1, 10)
