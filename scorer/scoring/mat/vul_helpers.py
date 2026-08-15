from model.card import effect_heads
from model.card import get_trigger_condition

"""vul_helpers — 由 mat.py 拆出(surgery 后切片)"""

from math import comb
import re

from model.card import Card, TriggerCondition, declaration_payload, ROW_MAIN, iter_effect_groups_full, all_atoms, meta_value
from utils import clamp

from ._common import _profile_opponent
from database.card_db import TYPE_PENDULUM

def evaluate_self_departure_vulnerability(card: Card) -> float:
    """
    检测C是否有自身效果导致自动离场（灵魂怪兽回手、自毁、自除外等），
    评估对手"等待策略"的有效性折扣。返回自发离场脆弱性惩罚值∈[0, 2.5]。
    """
    has_self_departure = False
    departure_timing = None  # END_PHASE / IMMEDIATE / STANDBY_PHASE / BATTLE_PHASE
    departure_predictability = 1.0

    # 扫描C的效果，检测自身回手/送墓/除外模式
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        effect_text = getattr(m, 'effect_text', '') or ''

        # 模式1：结束阶段回手（灵魂怪兽/Spirit-like）
        if re.search(r'(?:结束阶段|エンドフェイズ).*(?:这张卡|此卡).*(?:回到持有者手卡|返回手卡)', effect_text):
            has_self_departure = True
            departure_timing = "END_PHASE"
            departure_predictability = 1.0
            break

        # 模式2：自身作为cost解放（出场后自毁型）
        if get_trigger_condition(full) in (TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON):
            for a in atoms:
                if a.type in ("DESTROY", "DESTROY_MASS"):
                    target_own = getattr(a, 'target_owner', None)
                    if target_own == 'OWN':
                        has_self_departure = True
                        departure_timing = "IMMEDIATE"
                        departure_predictability = 1.0
                        break
            if has_self_departure:
                break

        # 模式3：特定阶段自动除外（Step A-5: SELF_EXILE_END_PHASE 原子读）
        if meta_value(full, 'SELF_EXILE_END_PHASE', False):
            has_self_departure = True
            departure_timing = "END_PHASE"
            departure_predictability = 0.9
            break

    if not has_self_departure:
        return 0.0

    # === 量化自发离场脆弱性 ===
    avg_removal_draw_turn = 4.0  # 默认对手去除卡期望出牌回合

    if departure_timing == "END_PHASE":
        expected_survival_turns = 1.0
        wait_strategy_value = max(0.0, (avg_removal_draw_turn - expected_survival_turns) / avg_removal_draw_turn)
    elif departure_timing == "IMMEDIATE":
        expected_survival_turns = 0.0
        wait_strategy_value = 1.0
    else:
        expected_survival_turns = 2.0
        wait_strategy_value = 0.5

    # === 修正因素 ===
    # 1. 离场后是否有"死后遗产"（如衍生物）→ 降低时间脆弱性
    if departure_timing == "END_PHASE":
        token_value_sum = 0.0
        for atom in all_atoms(card, ROW_MAIN):
            if atom.type == "SS_TOKEN":
                token_value_sum += getattr(atom, 'base_value', 1.3)
        if token_value_sum > 0:
            discount = max(0.4, 1.0 - token_value_sum / 5.0)
            wait_strategy_value *= discount

    # 2. 高ATK加速对手的"去除需求"
    if card.catk and card.catk >= 2500:
        wait_strategy_value *= 0.75

    # 2b. 低ATK反向修正：ATK<1500时对手更倾向于直接战破而非等待
    if card.catk is not None and card.catk < 1500:
        atk_low_correction = 1.0 + (1500 - card.catk) / 1500.0 * 0.25
        wait_strategy_value *= atk_low_correction

    # 3. ISD——出场成本越低，被回手后越不亏
    isd_raw = getattr(card, 'isd_raw', None)
    if isd_raw is not None and isd_raw < 6.0:
        wait_strategy_value *= 0.85

    # === P50-FIX-2·条件自毁脆弱性（conditional_self_destruct_vul）===
    # 当C有PASSIVE_CONDITIONAL_SELF_DESTROY（如"没有场地魔法→破坏"）时，
    # 对手可通过改变游戏状态间接触发C自毁——为对手创造了额外的去除路径
    indirect_removal_vul_penalty = 0.0
    csd = declaration_payload(card, "CONDITIONAL_SELF_DESTRUCT")
    if csd is not None:
        # 基础间接威胁：对手去除条件卡（如场地魔法）→C自毁
        if csd.required_state_type == "FIELD_SPELL_ABSENT":
            # 对手去除我方场地魔法→C自毁。对手的场地去除卡（旋风、宇宙旋风等）
            # 现同时成为对C的间接去除卡——为对手创造额外攻击面
            P_opponent_has_spell_removal = 0.40  # 默认：约40%对局中对手有场地去除
            indirect_threat_base = P_opponent_has_spell_removal * 2.0  # →约0.8威胁
            # 修正：若对方场上也有场地魔法（C不自毁，条件为"没有场地魔法"非"没有己方场地魔法"）
            # C的存活依赖于双方任意一方维持场地→部分不可控→威胁修正×1.15
            if "没有场地魔法卡" in csd.condition_desc:
                indirect_threat_base *= 1.15
        else:
            P_opponent_has_removal = 0.35
            indirect_threat_base = P_opponent_has_removal * 2.5

        # can_be_prevented_by_player折扣：若玩家可主动维持条件（如放置场地魔法），
        # 则间接威胁部分可控→惩罚减轻
        if csd.can_be_prevented_by_player:
            indirect_threat_base *= 0.75

        # is_rule_destroy标志：规则破坏→不可代破、不可免疫→威胁值×1.3
        if csd.is_rule_destroy:
            indirect_threat_base *= 1.3

        indirect_removal_vul_penalty = min(2.5, indirect_threat_base)

    # === 最终自发离场脆弱性惩罚 ===
    self_departure_vul_penalty = wait_strategy_value * 3.0 + indirect_removal_vul_penalty
    # 上限2.5（不超过一次完整去除的等效扣分）
    self_departure_vul_penalty = min(2.5, self_departure_vul_penalty)

    return self_departure_vul_penalty


# ===== P57-FIX-5: 灵摆对局特性因子 =====


def _calc_pendulum_matchup_factor(card: Card, opp: list[Card]) -> float | None:
    """P57-FIX-5: 灵摆卡对局相性独立修正系数

    由四个子因素综合计算：
    (a) 灵摆区卡片脆弱性——对手S/T去除密度
    (b) 灵摆怪兽离场去额外卡组——免疫墓地除外/封印
    (c) 灵摆召唤的场面爆发——对手有"增殖的G"等手坑时额外惩罚
    (d) 灵摆刻度被去除的连环影响——刻度存活期望

    返回: pendulum_matchup_factor ∈ [0.8, 1.2]，非灵摆卡返回None
    """
    if not (card.ctype & TYPE_PENDULUM):
        return None

    profile = _profile_opponent(opp)
    factor = 1.0

    # (a) 灵摆区卡片脆弱性
    # 灵摆区不受怪兽战斗/效果影响，但可被S/T去除
    st_removal_density = profile.get("spell_count", 0) / max(len(opp), 1)
    # target_type_factor: S/T去除类=0.7, 通用去除类=0.3
    # 对手去除中约60%为S/T可去除，40%为通用
    st_target_ratio = 0.6
    st_removal_threat = st_removal_density * st_target_ratio * 1.5
    factor -= min(st_removal_threat, 0.15)  # 最多-0.15

    # (b) 灵摆离场去额外→免疫墓地除外/封印
    has_gy_hate = any(
        ("墓地" in (m.effect_text + m.condition_text) and
         ("除外" in m.effect_text or "不能" in m.effect_text))
        for c in opp for m in effect_heads(c, ROW_MAIN)
    )
    if has_gy_hate:
        factor += 0.05  # 额外免疫溢价

    # (c) 灵摆召唤场面爆发→对手有"增殖的G"类手坑
    has_maxx_c_like = any(
        "抽" in (m.effect_text + m.condition_text) and
        "特殊召唤" in (m.effect_text + m.condition_text)
        for c in opp for m, full, _ in iter_effect_groups_full(c, ROW_MAIN) if meta_value(full, 'SPELL_SPEED', 1) >= 2
    )
    if has_maxx_c_like:
        factor -= 0.10  # 对手有召唤响应型手坑→额外惩罚

    # (d) 灵摆刻度被去除的连环影响
    # 对手S/T去除密度高→刻度期望存活时间缩短
    if st_removal_density > 0.3:
        factor -= 0.05  # 高S/T去除环境→刻度脆弱
    elif st_removal_density > 0.15:
        factor -= 0.02

    return clamp(factor, 0.8, 1.2)
