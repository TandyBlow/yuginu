"""_isd_ed — 由 acc.py 拆出"""


from scoring.isd_extensions import (
    ritual_isd_adjustment, ritual_source_restriction_multiplier, token_closed_loop_bonus,
    gemini_dual_state_isd, union_equip_state_vul, trap_monster_dual_type_icp,
    toon_isd_adjustment, toon_isd_multiplier, xyz_change_path_bonus, counter_atk_estimate,
    xyz_change_path_isd, grave_vulnerability_bonus,
    demand_driven_accessibility_bonus, find_synchro_combinations, synchro_material_availability,
    summon_rule_cost_feasibility, summon_rule_cost_ease,
    tribute_accessibility, tribute_accessibility_by_atk_def,
    banished_multi_step_isd, calculate_conditional_ISD,
    event_driven_isd,
    named_card_requirement_isd_penalty,
    two_stage_gy_banish_isd,
    apply_use_restriction_with_xyz_change_exemption,
    calculate_summon_method_availability,
    calculate_material_reachability,
    calculate_material_reachability_normalized,
    calculate_material_availability,
    calculate_extra_deck_accessibility,
)
from probability_tables import PENDULUM_PLACEMENT_ISD, ZONE_OCCUPANCY_PROBS
from typing import Dict, List, Optional, Set, Tuple

from model.card import get_trigger_condition
from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN, material_requirement, iter_effect_groups_full, meta_value, has_declaration
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK
from utils import clamp
import re
from ._isd_support import _apply_dynamic_specificity

def _fusion_fallback_base(card: Card, deck: List[Card]) -> float:
    """无 MaterialRequirement 时的融合怪兽回退：从效果文本粗提素材约束扣分，
    并按 D 中融合手段密度回加（P48·GAP-11）。"""
    et = card.cdesc
    exact_names = len(re.findall(r'\u300c([^\u300d]+)\u300d', et.split('\u3000')[0] if '\u3000' in et else et[:100]))
    archetype_mats = len(re.findall(r'\u300c[^\u300d]+\u300d怪兽', et))
    m_count = re.search(r'[×x](\d+)', et)
    mat_total = int(m_count.group(1)) if m_count else 2
    base = 5.0 - exact_names * 1.0
    base -= min(archetype_mats * 0.5, 1.5)
    if mat_total >= 3:
        base -= (mat_total - 2) * 0.8
    fusion_enablers = sum(1 for other in deck
                         if other.cname != card.cname
                         for m, full, atoms in iter_effect_groups_full(other, ROW_MAIN)
                         for a in atoms
                         if a.type == "FUSION_SUMMON" or meta_value(full, 'FUSION_ENABLER', False))
    has_fusion_spell = any(
        has_declaration(other, 'FUSION_SPELL_PRESENCE')
        for other in deck if other.cname != card.cname
    )
    if fusion_enablers > 0 or has_fusion_spell:
        base += min(fusion_enablers * 0.3 + (0.5 if has_fusion_spell else 0), 1.5)
    return base


def _isd_extra_deck(card: Card, deck: List[Card]) -> float:
    """额外卡组怪兽ISD (spec §4.1.2)"""
    if card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
        # 额外卡组怪兽 — 基于§4.1.2/§4.1.2.2 material_availability 综合公式
        # ISD_ED = 3.0 + 7.0 × material_availability
        # 其中 material_availability 由 specificity、summon_method_availability、material_reachability 三者加权
        mat = material_requirement(card)
        if mat is not None:
            # P28扩展·§4.1.2: fusion使用素材段independent specificity
            if card.ctype & TYPE_FUSION and mat.material_specificities:
                n_seg = len(mat.material_specificities)
                spec = min(mat.material_specificities) * (0.95 ** (n_seg - 1))
                spec = _apply_dynamic_specificity(spec, mat, card, deck)
            else:
                spec = mat.material_specificity
                spec = _apply_dynamic_specificity(spec, mat, card, deck)
            # §4.1.2: 使用综合 material_availability 公式替换老旧的纯 specificity 映射
            sma = calculate_summon_method_availability(card, deck)
            ma = calculate_material_availability(card, deck, specificity=spec, summon_method_avail=sma)
            base = 3.0 + 7.0 * ma  # 映射到[3.0, 10.0]
        else:
            # 回退：从效果文本中粗略提取素材约束（原有逻辑）
            base = 5.0
            if card.ctype & TYPE_FUSION:
                base = _fusion_fallback_base(card, deck)
            elif card.ctype & TYPE_SYNCHRO:
                # §9.5 同调素材组合枚举（2026-08-02 实现）：
                # D 中凑不出"1调整+N非调整"等级和==目标 → 压低 ISD（难出场）
                if synchro_material_availability(card, deck) <= 0:
                    base = min(base, 4.0)
            elif card.ctype & TYPE_LINK:
                base += 0.5
        # 自我出场手段（绕过素材约束的限制）
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.IGNITION_FROM_HAND:
                base = max(base, 10.0)
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            if meta_value(full, 'ISD_MODIFIER', '') == "can_activate_from_hand":
                base = max(base, 9.5)
        if card.ctype & TYPE_LINK and mat is None:
            base += 0.5
        # §4.2 EDA: 额外卡组怪兽检索/召唤可达性加成
        # spec line 9059-9072: EDA贡献值标准化后叠加到ISD
        # 标准化公式：EDA_normalized = min(10, EDA / (deck_size / 40) × 5)
        eda = calculate_extra_deck_accessibility(card, deck)
        if eda > 0:
            deck_size = max(len(deck), 1)
            eda_normalized = min(10.0, eda / (deck_size / 40.0) * 5.0)
            base += eda_normalized
        # §4.1.2 P45·GAP-12: 超量叠放召唤替代ISD路径
        # ISD_ED = max(material_availability × 10, ISD_XYZ_CHANGE=9.5)
        xyz_isd = xyz_change_path_isd(card, deck)
        if xyz_isd > 0:
            base = max(base, xyz_isd)
        # spec §4.1.2: ISD_ED = material_availability × 10，availability ∈ [0,1]，
        # ISD 本应落在 [1,10]。2026-10-02 补 clamp：修复 26+ 张额外怪兽 ISD 越界
        # （实测最高 15.9，经 ACC 0.30 权重系统性高估额外卡组怪兽可出性）。
        return clamp(base, 1, 10)
