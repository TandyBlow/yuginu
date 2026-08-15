"""isd_extensions.gy_path — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, iter_effect_groups_full, meta_value
from database.card_db import TYPE_MONSTER, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_TUNER
import re

def _card_has_protection_from(C: Card, protection_type: str) -> bool:
    """检查C是否具有指定的保护/免疫效果。
    protection_type: 'BATTLE_DESTROY' | 'EFFECT_DESTROY'
    """
    target_types = {
        'BATTLE_DESTROY': {'BATTLE_DESTROY_IMMUNE', 'BATTLE_DESTROY_IMMUNE_AURA'},
        'EFFECT_DESTROY': {'EFFECT_DESTROY_IMMUNE', 'EFFECT_DESTROY_IMMUNE_AURA', 'UNAFFECTED_BY_EFFECTS'},
    }
    atom_names = target_types.get(protection_type, set())
    if not atom_names:
        return False
    for _, _, atoms in iter_effect_groups_full(C, ROW_MAIN):
        for a in atoms:
            if a.type in atom_names:
                return True
    return False


def _count_cards_that_can_send_to_gy(C: Card, deck: list[Card]) -> int:
    """统计 D 中能将 C（或C所属类型）送墓/破坏的卡数量。
    用于 gy_path_reachability 评分中的 D 支援加分。
    """
    # D 中拥有以下破坏/送墓相关原子类型的卡
    send_atom_types = {"DESTROY", "DESTROY_MASS", "DESTROY_MULTI", "SEND_TO_GY",
                       "TRIBUTE", "COST_TRIBUTE", "COST_DESTROY_SELF", "COST_TRIBUTE_SELF"}
    count = 0
    for other in deck:
        if other.cname == C.cname:
            continue
        for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN):
            found = False
            for a in atoms:
                if a.type in send_atom_types:
                    # 检查范围是否涵盖C
                    if not a.scopes_groups:
                        count += 1
                        found = True
                        break
                    # 有scope约束，粗略检查是否可能涵盖C
                    for sg in a.scopes_groups:
                        for sc in sg:
                            if sc.scope_type in ("ANY_MONSTER", "ANY_CARD", "SELF_ONLY"):
                                count += 1
                                found = True
                                break
                            if sc.scope_type == "ARCHETYPE" and sc.value in C.carchetypes:
                                count += 1
                                found = True
                                break
                        if found:
                            break
                if found:
                    break
    return count


def calculate_gy_path_reachability(card: Card, deck: list[Card]) -> float:
    """P49-FIX-3: 计算从场上到GY/BANISH区域的路径可达性。

    对于效果发源地是GY/BANISH的卡，不仅有'上场'需求，还有'上场后进目标区域'的第二段路径。
    gy_path_reachability 量化该第二段路径的可行性，取值 [0.30, 1.00]。

    评分体系（累加后归一化到0.30~1.00）：
    - 基础保底分：+5.0
    - 自我送墓能力：+6.0
    - 可作链接素材：+5.0
    - 调整怪兽：+4.0
    - ATK < 1500：+2.5
    - ATK 1500~2000：+1.5
    - ATK 2000~2500：+0.5
    - D支援送墓卡（每张+1.0，上限+3.0）
    - 额外怪兽ATK≥2500：-1.5
    - 战斗破坏免疫：-4.0
    - 效果破坏免疫：-3.0

    归一化公式：gy_path_reachability = 0.30 + 0.70 × min(1.0, max(0.0, raw / 12.0))
    """
    # --- 加分项 ---
    gy_path_raw = 5.0  # 基础分：场上怪兽终将被去除/作为素材

    # 自身有送墓/解放/破坏自身的效果
    has_self_send = False
    for _m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for a in atoms:
            if a.type in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI", "TRIBUTE", "SEND_TO_GY"):
                if a.target_owner in (TargetOwner.OWN, TargetOwner.SELF) or a.is_self:
                    has_self_send = True
                    break
        if has_self_send:
            break
        for c in meta_value(full, 'COSTS', []):
            if c.type in ("COST_DESTROY_SELF", "COST_TRIBUTE_SELF", "COST_SEND_SELF_TO_GY",
                          "COST_SEND_SELF_TO_GY_FROM_HAND"):
                has_self_send = True
                break
    if has_self_send:
        gy_path_raw += 6.0

    # 可作为链接素材（任何怪兽都可以作为链接素材使用）
    if card.ctype & TYPE_MONSTER:
        gy_path_raw += 5.0

    # 调整怪兽
    if bool(card.ctype & TYPE_TUNER):
        gy_path_raw += 4.0

    # ATK 阈值
    if card.catk is not None:
        if card.catk < 1500:
            gy_path_raw += 2.5
        elif card.catk < 2000:
            gy_path_raw += 1.5
        elif card.catk < 2500:
            gy_path_raw += 0.5

    # D中可送墓/破坏己方卡（每张+1.0，上限+3.0）
    d_support = _count_cards_that_can_send_to_gy(card, deck)
    gy_path_raw += min(3.0, d_support * 1.0)

    # --- 扣分项 ---

    # 额外怪兽ATK≥2500
    if card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
        if card.catk is not None and card.catk >= 2500:
            gy_path_raw -= 1.5

    # 战斗破坏免疫
    if _card_has_protection_from(card, 'BATTLE_DESTROY'):
        gy_path_raw -= 4.0

    # 效果破坏免疫
    if _card_has_protection_from(card, 'EFFECT_DESTROY'):
        gy_path_raw -= 3.0

    # --- 归一化 ---
    gy_path_reachability = 0.30 + 0.70 * min(1.0, max(0.0, gy_path_raw / 12.0))
    gy_path_reachability = min(1.0, max(0.30, gy_path_reachability))

    return gy_path_reachability


def two_stage_gy_banish_isd(card: Card, deck: list[Card], base_isd: float) -> float:
    """P49-FIX-3·两段式出场路径（GY/BANISH激活卡专用）

    当C的任一效果满足 activation_source ∈ {GY, BANISH} 时，
    C的'可出性'不是'上场即达成'，而是'上场→进目标区域→满足触发条件'的三阶段链条。

    两段合成：ISD_ED = ISD_stage1 × gy_path_reachability
    其中 ISD_stage1 为 base_isd（标准出场难度×10的材料可用性等价）。

    返回值 ∈ [0.0, base_isd]（非GY/BANISH激活卡返回 base_isd，不受影响）。
    """
    from model.card import ActivationSource

    # 检测是否有效果从GY/BANISH发动的
    has_gy_banish_activation = any(
        meta_value(full, 'ACTIVATION_SOURCE', None) in (ActivationSource.GY, ActivationSource.BANISH)
        for _m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN)
    )
    if not has_gy_banish_activation:
        return base_isd

    # 第一段：标准ISD（到场上）
    ISD_stage1 = base_isd

    # 第二段：gy_path_reachability
    reachability = calculate_gy_path_reachability(card, deck)

    # 两段合成
    ISD_ED = ISD_stage1 * reachability

    return ISD_ED


# ===== §4.1.2: 召唤方式可用性 (Summon Method Availability) =====
