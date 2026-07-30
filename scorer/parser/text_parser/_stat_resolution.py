"""_stat_resolution — Detect stat resolution path for ? ATK/DEF monsters."""
import re
from typing import List
from model.card import Card, CardType, Effect, StatResolution, SummonOrigin


def _detect_stat_resolution_path(card: Card, monster_effects: List[Effect], pendulum_effects: List[Effect]):
    """P53-ARCH-7: 扫描所有效果，检测可确定ATK/DEF的原子

    填充Card.stat_resolution_path
    """
    all_effects = monster_effects + pendulum_effects

    for eff in all_effects:
        for atom in eff.atoms:

            # ATK_BECOME: "攻击力变成N" → 提取目标值
            atk_become = re.search(r'攻击力变[成为]?(\d+)', eff.effect_text)
            def_become = re.search(r'守备力变[成为]?(\d+)', eff.effect_text)

            # ATK_SET: "攻击力为N" 模式
            if not atk_become:
                atk_become = re.search(r'攻击力[为是](\d+)', eff.effect_text)
            if not def_become:
                def_become = re.search(r'守备力[为是](\d+)', eff.effect_text)

            if atk_become or def_become:
                resolved_atk = int(atk_become.group(1)) if atk_become else None
                resolved_def = int(def_become.group(1)) if def_become else None

                # 条件文本提取
                condition = ""
                if re.search(r'这个方法特殊召唤的', eff.effect_text):
                    condition = "这个方法特殊召唤的"
                elif eff.summon_origin_requirement not in (SummonOrigin.ANY, None):
                    condition = f"{eff.summon_origin_requirement.name}"

                # resolution_probability估算
                # P(SUMMON_RULE条件可满足) × P(出场后在场上存活)
                P_res = 0.4  # 默认0.3~0.5
                if eff.trigger_condition.name == "SUMMON_RULE":
                    P_res = 0.35  # 有SUMMON_RULE → 条件更苛刻
                elif '特殊召唤' in eff.effect_text:
                    P_res = 0.45  # 通过自身效果特召 → 相对可控

                # 检测是否为身板替代型（同时设置ATK和DEF）
                is_replacement = (atk_become is not None and def_become is not None)

                card.stat_resolution_path = StatResolution(
                    resolved_atk=resolved_atk,
                    resolved_def=resolved_def,
                    resolution_effect_id=eff.id,
                    resolution_condition=condition,
                    resolution_probability=P_res,
                    is_stat_replacement=is_replacement,
                )
                return  # 找到第一个即可
