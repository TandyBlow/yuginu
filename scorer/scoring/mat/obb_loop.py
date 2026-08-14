from model.card import get_trigger_condition

"""obb_loop — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
from math import comb
import re

from model.card import Card, Effect, TriggerCondition, ROW_MAIN
from utils import clamp

def _obb_break_loop(card, opp, profile, ctx, obb_score):
    core_scores = ctx["core_scores"]
    c_removal_atoms = ctx["c_removal_atoms"]
    c_negate_atoms = ctx["c_negate_atoms"]
    c_has_non_target = ctx["c_has_non_target"]
    for o_j in opp:
        if core_scores.get(o_j.cname, 0) < 5.0:
            continue

        # 检查C是否能去除/无效 O_j
        bypass = 1.0

        # 检查O_j的免疫类型
        o_j_has_destroy_immune = any(
            a.type == "EFFECT_DESTROY_IMMUNE" for e in o_j.ceffects[ROW_MAIN] for a in e.atoms
        )
        o_j_has_target_immune = any(
            a.type in ("TARGET_IMMUNE", "TARGET_IMMUNE_CANNOT_BE_TARGETED")
            for e in o_j.ceffects[ROW_MAIN] for a in e.atoms
        )
        o_j_has_all_immune = any(
            a.type == "UNAFFECTED_BY_EFFECTS" for e in o_j.ceffects[ROW_MAIN] for a in e.atoms
        )
        o_j_has_battle_immune = any(
            a.type == "BATTLE_DESTROY_IMMUNE" for e in o_j.ceffects[ROW_MAIN] for a in e.atoms
        ) or any(
            # P49-FIX-7: DESTROY_SUBSTITUTE（代破）覆盖战斗破坏→O_j战斗免疫
            a.type and a.type.startswith("DESTROY_SUBSTITUTE") for e in o_j.ceffects[ROW_MAIN] for a in e.atoms
        )

        # 根据免疫类型调整bypass
        c_uses_destroy = any(at == "DESTROY" for at, _, _ in c_removal_atoms)
        c_uses_target = not c_has_non_target and any(
            hasattr(e, 'targets_how') and hasattr(e.targets_how, 'name') and e.targets_how.name == "OBJECT"
            for _, _, e in c_removal_atoms
        )
        c_uses_non_target_non_destroy = c_has_non_target and any(
            at not in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI")
            for at, _, _ in c_removal_atoms
        )

        if o_j_has_all_immune:
            uses_tribute = any(at == "TRIBUTE" for at, _, _ in c_removal_atoms)
            if not uses_tribute and not (card.ctype & TYPE_MONSTER):
                bypass = 0.0
        elif o_j_has_destroy_immune and c_uses_destroy:
            bypass = 0.0
        elif o_j_has_target_immune and c_uses_target:
            bypass = 0.0
        elif c_uses_non_target_non_destroy:
            bypass = 1.5

        # ===== 去除路径可行性检查 =====
        removal_feasible = False
        for at, a, e in c_removal_atoms + c_negate_atoms:
            # 1. 检查scope卡片类型匹配
            scope_limits_monster = False
            scope_limits_spell = False
            scope_limits_trap = False
            if a.scopes_groups:
                for sg in (a.scopes_groups or []):
                    sg_str = str(sg)
                    if '怪兽' in sg_str:
                        scope_limits_monster = True
                    if '魔法' in sg_str and '魔法陷阱' not in sg_str:
                        scope_limits_spell = True
                    if '陷阱' in sg_str and '魔法陷阱' not in sg_str:
                        scope_limits_trap = True
                if scope_limits_monster and not (o_j.ctype & TYPE_MONSTER):
                    continue
                if scope_limits_spell and not (o_j.ctype & TYPE_SPELL):
                    continue
                if scope_limits_trap and not (o_j.ctype & TYPE_TRAP):
                    continue

            # 2. 检查触发时机（ON_OTHER_CARD_ACTIVATE不能去除未发动的怪兽）
            if get_trigger_condition(e) is not None:
                tc_name = get_trigger_condition(e).name if hasattr(get_trigger_condition(e), 'name') else str(get_trigger_condition(e))
                if tc_name == "ON_OTHER_CARD_ACTIVATE" and o_j.ctype & TYPE_MONSTER:
                    # P52/ARCH-2: CHAIN_REFERENCE检查——若去除范围仅限"发动中的卡"
                    # （ScopeCondition.scope_type == "CHAIN_REFERENCE" value=="TRIGGERING_EFFECT"）
                    # 则不能用于去除未发动效果的高核心怪兽；
                    # 但若有其他scope（如"场上1张卡"），可在对方发动其他卡时连锁去除该怪兽。
                    only_chain_ref = True
                    if a.scopes_groups:
                        for sg in a.scopes_groups:
                            has_non_chain_ref = any(
                                sc.scope_type != "CHAIN_REFERENCE"
                                for sc in sg
                            )
                            if has_non_chain_ref:
                                only_chain_ref = False
                                break
                    if only_chain_ref:
                        continue

            # 3. 检查O_j的保护
            o_j_protected = False
            for pe in o_j.ceffects[ROW_MAIN]:
                for pa in pe.atoms:
                    pat = pa.type or ""
                    if pat == "UNAFFECTED_BY_EFFECTS":
                        o_j_protected = True
                        break
                    if pat == "EFFECT_DESTROY_IMMUNE" and at in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI"):
                        o_j_protected = True
                        break
                    if pat in ("TARGET_IMMUNE", "TARGET_IMMUNE_CANNOT_BE_TARGETED") and at.startswith("NEGATE"):
                        o_j_protected = True
                        break
                if o_j_protected:
                    break
            if o_j_protected:
                continue

            removal_feasible = True
            break

        if removal_feasible:
            obb_score += core_scores.get(o_j.cname, 0) * bypass

        # ===== P37新增·战斗去除路径（含battle_bypass ATK压制溢价） =====
        if not removal_feasible and card.ctype & TYPE_MONSTER and o_j.ctype & TYPE_MONSTER:
            if card.catk is not None and card.catk != -1 and o_j.catk is not None and o_j.catk != -1:
                if card.catk >= o_j.catk and not o_j_has_battle_immune:
                    # battle_bypass: 战斗去除价值 = 效果去除的 60%
                    battle_bypass = 0.6
                    atk_diff = card.catk - o_j.catk
                    if atk_diff >= 1000:
                        battle_bypass = 0.8  # 显著 ATK 压制，战斗去除更可靠
                    elif atk_diff >= 500:
                        battle_bypass = 0.7
                    obb_score += core_scores.get(o_j.cname, 0) * battle_bypass
    return obb_score
