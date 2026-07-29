"""link_probability — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

def _count_link_monsters_in_D(deck: list) -> int:
    """计算D中链接怪兽数量"""
    return sum(1 for c in deck if hasattr(c, 'link_arrow_count') and c.link_arrow_count is not None and c.link_arrow_count > 0)


def _estimate_ex_zone_occupancy(deck: list) -> float:
    """估算额外怪兽区域占用率期望（0~1）
    基于D中链接怪兽密度 + 是否有双方向链接展开能力
    """
    link_ratio = _count_link_monsters_in_D(deck) / max(len(deck), 1)
    # 链接怪兽密度越高→EX区占用率越高
    # 简单模型：link_ratio * 2.0 → 达50%链接密度时接近1.0
    return min(1.0, link_ratio * 2.0)


DIAGONAL_ARROWS = {'↙', '↗', '↖', '↘'}


def estimate_linked_probability(link_arrow_count: int, deck_link_density: float,
                                  has_diagonal_arrows: bool = False,
                                  has_opponent_turn_link_enabler: bool = False,
                                  ex_zone_occupancy: float = 1.0) -> float:
    """统一共链接概率模型（标量参数版，供内部调用）
    公式：P_linked = 0.15 + min(1.0, count×0.25)×0.30 + min(1.0, density×2)×0.30
                  + diagonal_bonus + quick_link_bonus + ex_zone_occupancy×0.15
    结果夹紧到[0.05, 0.95]
    """
    arrow_factor = min(1.0, link_arrow_count * 0.25) if link_arrow_count > 0 else 0.0
    density_factor = min(1.0, deck_link_density * 2.0)
    diag_bonus = 0.10 if has_diagonal_arrows else 0.0
    quick_bonus = 0.10 if has_opponent_turn_link_enabler else 0.0
    ex_factor = ex_zone_occupancy * 0.15

    P = 0.15 + arrow_factor * 0.30 + density_factor * 0.30 + diag_bonus + quick_bonus + ex_factor
    return min(0.95, max(0.05, P))  # 夹紧到[0.05, 0.95]


def estimate_mutual_linked_probability(P_linked: float) -> float:
    """互相链接概率 = P_linked × 0.60"""
    return P_linked * 0.60


def estimate_P_linked(C, D):
    """P55-ARCH-3: 估算链接怪兽C处于'连接状态'（LINK_STATE=LINKED）的概率（§3.4.7）

    底层假设：多箭头、高链接怪兽密度、对角箭头布局都增加P(linked)。
    """
    mt = getattr(C, 'monster_type', None)
    if mt is None or mt.name != 'LINK' or getattr(C, 'link_arrow_count', None) is None:
        return 0.0

    # 因素1：链接箭头数量贡献
    arrow_factor = min(1.0, C.link_arrow_count * 0.25)

    # 因素2：D中链接怪兽密度
    link_monsters_in_D = _count_link_monsters_in_D(D)
    link_density = link_monsters_in_D / max(len(D), 1)
    density_factor = min(1.0, link_density * 2.0)

    # 因素3：对角箭头溢价
    c_arrows = getattr(C, 'link_arrows', set()) or set()
    has_diagonal = any(a in DIAGONAL_ARROWS for a in c_arrows)
    diagonal_bonus = 0.10 if has_diagonal else 0.0

    # 因素4：对方回合链接召唤能力
    has_opponent_turn_link = any(
        getattr(card, 'has_quick_link_summon_ability', False) for card in D
    )
    quick_link_bonus = 0.10 if has_opponent_turn_link else 0.0

    # 因素5：EX区域占用率期望
    ex_zone_occupancy = _estimate_ex_zone_occupancy(D)
    ex_factor = ex_zone_occupancy * 0.15

    # 综合计算
    P_linked = (0.15 + arrow_factor * 0.30 + density_factor * 0.30
                + diagonal_bonus + quick_link_bonus + ex_factor)
    P_linked = min(0.95, max(0.05, P_linked))  # 夹紧到[0.05, 0.95]

    return P_linked


def estimate_P_mutual_linked(C, D):
    """估算链接怪兽C处于'互相连接状态'（LINK_STATE=MUTUAL_LINKED）的概率。
    互相连接需双向箭头指向→比普通连接状态更严格。
    """
    P_linked = estimate_P_linked(C, D)
    # 互相连接是连接状态的子集：需双向箭头满足
    # 对于有对角箭头的怪兽（↙↗等），形成互相连接的概率更高
    c_arrows = getattr(C, 'link_arrows', set()) or set()
    has_diagonal = any(a in DIAGONAL_ARROWS for a in c_arrows)
    mutual_factor = 0.70 if has_diagonal else 0.50
    P_mutual_linked = P_linked * mutual_factor
    return min(0.90, P_mutual_linked)


def estimate_P_extra_linked(C, D):
    """估算额外连接状态概率（极罕见）。
    额外连接需3只以上链接怪兽的特殊排列，默认极低。
    """
    link_count = _count_link_monsters_in_D(D)
    if link_count >= 5:
        return 0.08  # 有足够链接怪兽才可能
    return 0.02


# ===== P57-FIX-5: 灵摆对局特性因子 =====
