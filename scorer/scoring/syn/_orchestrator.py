"""_orchestrator — 由 syn.py 拆出(含 3 巨函数手术产物)"""


from model.card import (
    ROW_MAIN,
    iter_effect_groups,
)
from database.card_db import TYPE_LINK
from utils import clamp


from ._ti import _calc_ti
from ._to import _calc_to
from ._ns import _calc_ns
from ._role_score_core import _calc_role_score
from ._trait_core import _calc_trait_synergy
from ._synergy_asymmetry import calculate_synergy_asymmetry
from ._cost_synergy import _calc_cost_synergy_bonus, _calc_pendulum_scale_synergy
from ._reveal_dependency import _calc_reveal_dependency_synergy
from ._weights import (
    ROLE_SCORE_WEIGHT, TRAIT_SYNERGY_WEIGHT,
    SELF_LINK_PER_EFFECT_CAP, SELF_LINK_ARROW_FULL_AT,
    TI_NORM_MID, TI_NORM_K, TO_NORM_MID, TO_NORM_K,
    SYN_SCALE_MID, SYN_SCALE_K,
)
from ._iter import iter_others

def calculate_syn(card, deck, icp_scores=None, card_db=None):
    """计算D3 SYN (0~10)"""
    if icp_scores is None:
        icp_scores = {}

    ti = _calc_ti(card, deck)
    to = _calc_to(card, deck)
    ns = _calc_ns(card, deck)
    role_score = _calc_role_score(card, deck)
    raw_trait_syn = _calc_trait_synergy(card, deck, card_db=card_db)
    # P51-ARCH-5: 字段协同不对称修正
    asymmetry_mult = calculate_synergy_asymmetry(card, deck)
    trait_synergy = raw_trait_syn * asymmetry_mult
    cost_bonus = _calc_cost_synergy_bonus(card, deck)
    pendulum_scale_bonus = _calc_pendulum_scale_synergy(card, deck)
    reveal_dependency_bonus = _calc_reveal_dependency_synergy(card, deck)

    # P54-ARCH-1: 元效果协同（§2.3.2.5→§5.10 meta_effect_synergy）
    # C的元效果赋予X属性→X的价值提升反映为C→X的TO（触发出）贡献
    from scoring.icp import _calc_meta_effect_synergy
    meta_synergy_bonus = _calc_meta_effect_synergy(card, deck)

    # P28-ISSUE-5: 链接箭头自我利用自协同 bonus（§5.7 SYN聚合公式）
    # 若 card 是链接怪兽且有 link_arrows，且某个 Effect 使用了 SPATIAL=LINKED_ZONE
    # → 该效果利用了 card 自己创造的链接区域，形成"自协同"（self synergy）
    self_link_zone_synergy = 0.0
    if card.ctype & TYPE_LINK and card.carrows:
        for _, atoms in iter_effect_groups(card, ROW_MAIN):
            # 每效果最多 +SELF_LINK_PER_EFFECT_CAP（§5.7 spec：上限 0.2，避免多效果重复叠加过高）
            eff_bonus = 0.0
            for atom in atoms:
                if atom.scopes_groups:
                    has_linked_zone = any(
                        sc.scope_type == "SPATIAL" and sc.value == "LINKED_ZONE"
                        for sg in atom.scopes_groups
                        for sc in sg
                    )
                    if has_linked_zone:
                        arrow_count = len(card.carrows)
                        eff_bonus += SELF_LINK_PER_EFFECT_CAP * min(
                            arrow_count / SELF_LINK_ARROW_FULL_AT, 1.0)
            self_link_zone_synergy += min(eff_bonus, SELF_LINK_PER_EFFECT_CAP)

    # === §5.7 SYN聚合公式：TI/TO/NS归一化到[0,3] ===
    # P54-FIX: TI/TO 改用全局 sigmoid 归一化（替换组内 min-max）
    # min-max 在卡组有 outlier 时压缩其他所有卡的归一化值——
    # 能玩 raw TI avg=1.14 > 垃圾 0.90，但归一化后 0.58 < 1.21（反转）
    # sigmoid 使归一化值成为绝对值，不受组内 outlier 影响
    # NS 保留 min-max（分布双峰(0/32-41/68-74)，sigmoid 不适用）；
    # 2026-10-02 方案A：参照系纳入自身 + clamp，退化行为修正见 _normalize_ns
    all_ns_scores = [_calc_ns(c, deck) for c in iter_others(card, deck)]
    all_ns_scores.append(ns)  # 参照系含 C 自身（复用已算值，零额外开销）
    ti_norm = _sigmoid_normalize_ti(ti)
    to_norm = _sigmoid_normalize_to(to)
    ns_norm = _normalize_ns(ns, all_ns_scores)

    # TI/TO 与 trait_synergy（均为效果驱动，无标签匹配）
    syn = (
        ti_norm + to_norm - ns_norm
        + role_score * ROLE_SCORE_WEIGHT
        + trait_synergy * TRAIT_SYNERGY_WEIGHT          # 效果驱动：指名关联+字段检索+等级变更+稀缺性
        + cost_bonus
        + pendulum_scale_bonus
        + meta_synergy_bonus
        + self_link_zone_synergy
        + reveal_dependency_bonus
    )
    syn = _sigmoid_scale(syn)
    return round(clamp(syn, 0, 10), 1)


def _sigmoid_normalize_ti(ti_raw: float) -> float:
    """全局 sigmoid 归一化 TI_raw → [~0.29, 3.0]，不受卡组 outlier 影响（参数见 _weights.py）"""
    import math
    return 3.0 / (1.0 + math.exp(-TI_NORM_K * (ti_raw - TI_NORM_MID)))


def _sigmoid_normalize_to(to_raw: float) -> float:
    """全局 sigmoid 归一化 TO_raw → [~0.33, 3.0]，不受卡组 outlier 影响（参数见 _weights.py）"""
    import math
    return 3.0 / (1.0 + math.exp(-TO_NORM_K * (to_raw - TO_NORM_MID)))


def _normalize_ns(ns: float, all_scores) -> float:
    """2026-10-02 方案A：NS 归一化修正——保留卡组内 min-max 相对语义，修三处退化行为。

    原实现（normalize_to_range(ns, 他人NS列表, 0, 3)）的问题：
      1. 参照系排除 C 自身 → C 为唯一最大者时归一化无界超出 3（扣分超 −3），
         C 低于他人最小值时结果为负（syn 减负数＝倒加分）；
      2. 结果无 clamp；
      3. 他人 NS 全相等时 C 统一吃中值 1.5——全卡组零冲突也被罚。
    修正：参照系含自身、结果 clamp [0,3]、全零冲突→0 惩罚（同质非零冲突维持中值 1.5）。
    """
    if not all_scores:
        return 0.0
    hi, lo = max(all_scores), min(all_scores)
    if hi == lo:
        return 0.0 if ns <= 0.0 else 1.5
    return clamp(lo + (ns - lo) / (hi - lo) * 3.0, 0.0, 3.0)


def _sigmoid_scale(x):
    import math
    # P58重校: TI/TO ×2.5 移除后 raw SYN 分布整体下移——mid 使典型卡映射到 5.0（§5.7 基准5语义）
    return 10.0 / (1.0 + math.exp(-SYN_SCALE_K * (x - SYN_SCALE_MID)))
