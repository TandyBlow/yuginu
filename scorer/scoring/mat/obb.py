"""obb — 由 mat.py 拆出(surgery 后切片)"""

from math import comb
import re
from model.card import effect_heads
from model.card import Card, TriggerCondition, TargetType, ROW_MAIN, iter_effect_groups_full, all_atoms, meta_value
from utils import clamp

from .obb_loop import _obb_break_loop
from ._common import _profile_opponent
from scoring.isd_extensions import toon_obb_bonus

def _calc_obb(card: Card, opp: list[Card]) -> float:
    """C能否解对手场面（§6.2）

    按spec伪代码实现核心度→去除路径→战斗去除路径的完整算法。
    """
    # ===== 1. 计算对手卡组中各卡的核心度（core_score） =====
    # spec: 先判定对手卡组 O 中各卡的"核心度"
    # for each O_j in O: score = f(O_k检索/素材需求/墓地苏生/文本提及)
    core_scores: dict[str, float] = {}
    for o_j in opp:
        cs = 0.0
        for o_k in opp:
            if o_k.cname == o_j.cname:
                continue
            for m, full, atoms in iter_effect_groups_full(o_k, ROW_MAIN):
                # 4b-24: MENTIONS_CARD_NAME cond_effect_text（cond+eff 原始拼接，obb 子串匹配用）
                full_text = (meta_value(full, 'MENTIONS_CARD_NAME', {}) or {}).get('cond_effect_text', '')
                for a in atoms:
                    at = a.type or ""
                    # 精确检索卡名
                    if at == "SEARCH_EXACT_NAME" and a.scopes_groups:
                        for sg in (a.scopes_groups or []):
                            sv = sg.value if hasattr(sg, 'value') else str(sg)
                            if sv == o_j.cname:
                                cs += 3.0
                    # 检索字段
                    if at in ("SEARCH_ARCHETYPE", "SEARCH_ANY_CARD") and o_j.carchetypes:
                        for arch in o_j.carchetypes:
                            if arch in full_text:
                                cs += 2.0
                                break
                    # 需要作为素材/条件
                    if at.startswith("SS_") and a.scopes_groups:
                        for sg in (a.scopes_groups or []):
                            if o_j.cname in str(sg):
                                cs += 2.0
                    # 从墓地特殊召唤
                    if at in ("SS_FROM_GY", "SS_SELF_FROM_GY") and a.scopes_groups:
                        for sg in (a.scopes_groups or []):
                            if o_j.cname in str(sg):
                                cs += 1.0
                # 效果文本中出现卡名
                if o_j.cname in full_text:
                    cs += 1.0
        core_scores[o_j.cname] = cs

    # ===== 2. 收集C的所有去除/无效原子（含scope信息）=====
    c_removal_atoms: list[tuple[str, object, object]] = []  # (type, atom, full)
    c_negate_atoms: list[tuple[str, object, object]] = []
    c_has_non_target = False
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for a in atoms:
            at = a.type or ""
            if at in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "SPIN_TO_BOTTOM",
                      "BOUNCE", "BOUNCE_MASS", "TRIBUTE", "SEND_TO_GY",
                      "DESTROY_MASS", "DESTROY_MULTI",
                      "TAKE_CONTROL_FROM_OPPONENT"):
                c_removal_atoms.append((at, a, full))
            if at.startswith("NEGATE"):
                c_negate_atoms.append((at, a, full))
        if meta_value(full, 'TARGETS_HOW', TargetType.NOT_APPLICABLE).name == "NON_OBJECT":
            c_has_non_target = True

    # P44-GAP-3A: 对方自选去除检测
    _mat_self_select_patterns = [
        r'对方(?:必须)?从(?:自身|自己)的',
        r'对方(?:必须)?选',
        r'由对方(?:选择|挑选)',
        r'对方(?:把|将).{0,10}自身选',
    ]
    _all_text = ' '.join(m.condition_text + m.effect_text for m in effect_heads(card, ROW_MAIN))
    _mat_opponent_self_select = any(
        bool(re.search(pattern, _all_text))
        for pattern in _mat_self_select_patterns
    )

    # ===== 3. 遍历高核心对手卡，评估去除可行性 =====
    obb_score = 0.0
    ctx = {"core_scores": core_scores, "c_removal_atoms": c_removal_atoms,
           "c_negate_atoms": c_negate_atoms, "c_has_non_target": c_has_non_target,
           "_mat_opponent_self_select": _mat_opponent_self_select}
    obb_score = _obb_break_loop(card, opp, None, ctx, obb_score)
    score = _obb_tail(card, opp, None, ctx, obb_score)
    return clamp(score, 0, 10)


# ===== VUL: Vulnerability (§6.3) =====


def _obb_tail(card, opp, profile, ctx, obb_score):
    core_scores = ctx["core_scores"]
    # ===== 4. OBB归一化（spec §6.2: OBB = min(10, OBB / max_possible_core_sum × 10)）=====
    max_possible_core_sum = sum(core_scores.values()) if core_scores else 1.0
    if max_possible_core_sum > 0:
        obb_score = min(10.0, obb_score / max_possible_core_sum * 10.0)
    else:
        obb_score = 0.0

    profile = _profile_opponent(opp)
    score = 5.0
    score += obb_score * 0.5  # OBB贡献上限5.0（归一化后×0.5保持[0,10]范围）

    # ATK lone_attacker_discount / 超高ATK
    has_attack_restriction_aura = any(
        a.type == 'NEGATIVE_AURA' and a.aura_type == 'CANNOT_ATTACK'
        for a in all_atoms(card, ROW_MAIN)
    )
    atk_mult = 1.0
    if has_attack_restriction_aura:
        lone_attacker_discount = 0.75
        if card.catk and card.catk >= 3000:
            lone_attacker_discount = 0.85
        elif card.catk and card.catk >= 2500:
            lone_attacker_discount = 0.80
        atk_mult = lone_attacker_discount
    opp_max_atk = profile["max_atk"]
    if card.catk and card.catk >= opp_max_atk:
        score += 1.0 * atk_mult
        if card.catk >= 8000:
            score += 2.0
        elif card.catk >= 5000:
            score += 1.5
    elif card.catk and card.catk >= 2500:
        score += 0.5

    has_piercing = any(a.type == "PIERCING_DAMAGE" for a in all_atoms(card, ROW_MAIN))
    if has_piercing:
        score += 0.5
    if profile["floodgates"] >= 2:
        score -= 0.5
    if profile["floodgates"] >= 4:
        score -= 1.0
    has_direct = any(a.type == "DIRECT_ATTACK" for a in all_atoms(card, ROW_MAIN))
    if has_direct:
        score += 0.3
    has_multi = any(a.type == "MULTI_ATTACK" for a in all_atoms(card, ROW_MAIN))
    if has_multi:
        score += 0.5

    # Toon直接攻击溢价
    score += toon_obb_bonus(card, opp)
    return score
