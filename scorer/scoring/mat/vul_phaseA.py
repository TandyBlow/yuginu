from model.card import get_trigger_condition

"""vul_phaseA — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_MONSTER
from math import comb
import re

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, meta_value
from database.card_db import TYPE_LINK
from utils import clamp

def _vul_phaseA(card, opp, profile, ctx, score):
    is_designed_floater = ctx["is_designed_floater"]
    is_ignition_only = ctx["is_ignition_only"]
    has_self_destruct_on_summon = ctx["has_self_destruct_on_summon"]
    self_destruct_is_mandatory = ctx["self_destruct_is_mandatory"]
    effective_atk = ctx["effective_atk"]
    # 1. ATK脆弱性 —— IGNITION豁免 / P36自毁豁免：跳过
    if card.ctype & TYPE_MONSTER and card.catk is not None and not is_ignition_only and not (has_self_destruct_on_summon and self_destruct_is_mandatory):
        atk = effective_atk or card.catk
        # P37: stat_vul_penalty 只扣不加——高ATK正向项仅存在于 vul_phaseC 的 DEFENSIVE_BURDEN (+2.0/+1.5/+0.8)
        # 本阶段仅保留低ATK脆弱性惩罚与 opp_bigger 惩罚
        if atk < 1000:
            # P48-FIX-4: designed_floater 的低ATK不视为纯脆弱性
            if is_designed_floater:
                if atk < 500:
                    score -= 0.3  # ATK<500: 常规惩罚从 -1.5 → -0.3
                else:
                    score -= 0.75  # ATK 500~1000: 常规惩罚减半
            else:
                score -= 1.5

        # 对手有多少怪兽能战破C（使用有效ATK）
        opp_bigger = sum(1 for c in opp if c.catk and (effective_atk or card.catk) and c.catk > (effective_atk or card.catk))
        score -= opp_bigger * 0.25

    # 2. LINK不能守备 (floater豁免) —— IGNITION豁免：跳过
    is_link = bool(card.ctype & TYPE_LINK)
    if is_link:
        stat_vul_penalty = 0  # 链接怪兽跳过战斗脆弱性检查（无DEF/守备表示）
        # 链接状态对VUL的动态修正（P22新增）：互相连接/链接状态影响生存能力
        # spec: 通过atom.scope_scopes_groups含SPATIAL=LINKED_ZONE或scope含"互相连接"检测
        has_co_linked_bonus = False
        has_co_linked_battle_protect = False
        if not is_designed_floater and not is_ignition_only:
            for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
                if get_trigger_condition(full) == TriggerCondition.PASSIVE:
                    for atom in atoms:
                        # 检查scopes_groups含SPATIAL=LINKED_ZONE或LINK_STATE=MUTUAL_LINKED
                        has_link_zone_scope = False
                        for sg in (atom.scopes_groups or []):
                            for sc in sg:
                                if (sc.scope_type == "SPATIAL" and sc.value == "LINKED_ZONE") or \
                                   (sc.scope_type == "LINK_STATE" and sc.value == "MUTUAL_LINKED"):
                                    has_link_zone_scope = True
                                    break
                            if has_link_zone_scope:
                                break
                        # 也检查effect文本中的'互相连接'（ACTIVATION_STATE_CONDITION 原子：parser 置 MUTUAL_LINKED）
                        if not has_link_zone_scope and 'MUTUAL_LINKED' in str(meta_value(full, 'ACTIVATION_STATE_CONDITION', '')):
                            has_link_zone_scope = True
                        if has_link_zone_scope:
                            has_co_linked_bonus = True
                            # 检查atom.type == BATTLE_DESTROY_IMMUNE
                            if atom.type == "BATTLE_DESTROY_IMMUNE":
                                has_co_linked_battle_protect = True
                            # 也检查parameterized_protections中的extra_immunities
                            if not has_co_linked_battle_protect:
                                for pp in (card.parameterized_protections or []):
                                    if 'BATTLE_DESTROY_IMMUNE' in (pp.extra_immunities or set()):
                                        has_co_linked_battle_protect = True
                                        break
                            break
                    if has_co_linked_bonus:
                        break
            score -= 1.0  # LINK不能守备的基础惩罚
            if has_co_linked_bonus:
                # spec: P_co_linked = min(0.70, 0.20 + link_density * 2.0)
                from probability_tables import _count_link_monsters_in_D
                link_monsters_count = _count_link_monsters_in_D(opp)
                link_density_val = link_monsters_count / max(len(opp), 1)
                P_co_linked_val = min(0.70, 0.20 + link_density_val * 2.0)
                co_linked_survival_bonus = P_co_linked_val * 0.8
                if has_co_linked_battle_protect:
                    co_linked_survival_bonus += P_co_linked_val * 0.3
                # spec §6.3 P22: 最终加成 = base × 1.5（上限约 +0.84，加成适度）
                score += co_linked_survival_bonus * 1.5
    else:
        # 非链接怪兽：LINK不能守备惩罚不适用
        pass
    return score
