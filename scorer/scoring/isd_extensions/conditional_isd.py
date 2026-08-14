from model.card import effect_heads
from model.card import get_trigger_condition

"""isd_extensions.conditional_isd — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp

from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN
import re

from .event_stats import poisson_cdf

def calculate_conditional_ISD(card: Card, deck: list[Card]) -> float:
    """
    P51-ARCH-4: 计算包含自身祭品减免效果的怪兽的条件性ISD路径值。
    返回条件性出场路径的ISD（不含tribute_ease，由调用方与标准ISD取max）。
    与tribute_ease（D中他者提供的支援）正交。

    spec §4.1.1 P51新增·ARCH-4·ISD条件性出场成本因子:
    当卡片自身的效果文本声明"在条件X下可以不用解放作召唤"时
    （即包含CONDITIONAL_NORMAL_SUMMON_MODIFICATION触发条件），
    引入条件概率路径：ISD_conditional = conditional_isd_value × P(condition_met | D)。
    """
    # 标准ISD（纯静态等级→基础分）
    level = card.clevel or 0
    if 5 <= level <= 6:
        base_isd = 7.0
    elif level >= 7:
        base_isd = 4.0
    else:
        base_isd = 10.0  # Lv1-4无需祭品，不受影响

    # 检测是否有条件性祭品减免
    has_conditional_bypass = False
    conditional_isd_value = base_isd
    p_condition_met = 0.0

    for m in effect_heads(card, ROW_MAIN):
        if get_trigger_condition(m) == TriggerCondition.CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            has_conditional_bypass = True

            # 提取减免后的等效ISD（免祭品→等同Lv4的10.0）
            # 对于双祭品减免（Lv7+）→等效ISD=7.0（仅需1祭品，而非2只）
            if level >= 7:
                effect_text = m.effect_text or ''
                if '不用解放' in effect_text:
                    idx = effect_text.index('不用解放')
                    if '解放' not in effect_text[idx + 4:]:
                        conditional_isd_value = 10.0  # 完全免祭品
                    else:
                        conditional_isd_value = 7.0   # 减免1只，仍需1只
                else:
                    conditional_isd_value = 7.0
            elif 5 <= level <= 6:
                conditional_isd_value = 10.0  # 原本1祭品→免祭品
            else:
                conditional_isd_value = base_isd  # Lv1-4无需祭品，不受影响

            # === 条件满足概率 P(condition_met | D) ===
            condition_text = m.condition_text or ''

            # 模式1：场上有N张以上字段卡（如"自己场上有「娱乐伙伴」卡2张以上存在"）
            if '场上有' in condition_text and '以上' in condition_text:
                import re as _re
                # 提取字段名（位于「」内）
                archetype_match = _re.search(r'「([^」]+)」', condition_text)
                threshold_match = _re.search(r'(\d+)张以上', condition_text)
                archetype = archetype_match.group(1) if archetype_match else ''
                threshold = int(threshold_match.group(1)) if threshold_match else 2

                # P(条件满足) = P(D中该字段卡铺开≥threshold张)
                field_card_count = sum(
                    1 for other in deck
                    if archetype and archetype in other.carchetypes
                )
                # 简化估算：假设D中每3张该字段卡≈能铺开1张在场
                expected_on_field = field_card_count / 3.0
                # 用泊松分布近似估算 P(X ≥ threshold) = 1 - P(X ≤ threshold - 1)
                p_condition_met = 1.0 - poisson_cdf(threshold - 1, expected_on_field)
                # 范围限制
                p_condition_met = max(0.05, min(0.95, p_condition_met))

            # 模式2：通用条件（如"对方场上有怪兽存在"）
            elif '对方场上有' in condition_text:
                p_condition_met = 0.85
            elif '自己场上没有怪兽' in condition_text:
                p_condition_met = 0.60
            else:
                # 通用估计
                p_condition_met = 0.50

            break  # 只处理第一个CONDITIONAL_NORMAL_SUMMON_MODIFICATION效果

    if has_conditional_bypass:
        # === 条件性ISD公式 ===
        # ISD_conditional = conditional_isd_value × P(condition_met)
        isd_conditional = conditional_isd_value * p_condition_met
        return max(base_isd, isd_conditional)
    else:
        # 无条件减免路径→返回0（由调用方使用标准ISD）
        return 0.0
