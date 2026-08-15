"""_semantic_atoms — 文本启发式→语义原子发射（Step A-5 其余声明原子）。

消费方旧文本读的语义化前置：解析期检测，_metadata_atoms 折叠为 effect_meta 原子，
打分端经 meta_value 读。每条检测与打分端旧文本读逐字对应（refactor_equiv 兜底）。
"""

import re

from database.card_db import TYPE_RITUAL
from model.card import TriggerCondition

_RITUAL_FIELD_ONLY_RE = re.compile(r"只用自己场上")
_SELF_EQUIP_RE = re.compile(r'(?:当作装备卡|给.*装备|可以装备)')   # 4b-18: dual_state union 装备态（逐字复刻）
_COUNTER_ATK_RE = re.compile(r'攻击力.*指示物')                    # 4b-19: xyz_change counter_atk（逐字复刻）
_SELF_EXILE_END_PHASE_RE = re.compile(r'(?:这张卡|此卡).*(?:的回合).{0,10}(?:发动).*(?:这张卡|此卡).*(?:除外)')
_SELF_RETURN_HAND_END_PHASE_RE = re.compile(r'(?:结束阶段|エンドフェイズ).*(?:这张卡|此卡).*(?:回到持有者手卡|返回手卡)')
_SYMMETRIC_EFFECT_RE = re.compile(r'双方.{0,10}(?:抽卡|特殊召唤|破坏|除外|送去墓地)|(?:各自|双方玩家).{0,10}(?:抽|特殊召唤)')
_GY_BANISH_IMMUNE_KWS = ['不会从墓地除外', '在墓地存在时不能被除外', '不会被除外']
_SELF_BANISH_RE = re.compile(r"这张卡.{0,40}除外")
_SELF_SUMMON_SUCCESS_RE = re.compile(r'这张卡(?:的)?[^。，\n]{0,10}(?:同调|融合|超量|链接|连接|仪式|通常|特殊)?召唤成功')

# Step A-5g(b): OPPONENT_CHOOSES 效果的对方区域关键词（icp/_effect_icp_mult_helpers 同款）
_OPP_ZONE_KEYWORDS = {
    '额外卡组': 'OPPONENT_EXTRA_DECK',
    '场上': 'OPPONENT_FIELD',
    '手卡': 'OPPONENT_HAND',
    '墓地': 'OPPONENT_GY',
}


def detect_opponent_zone_set(eff, card):
    """OPPONENT_CHOOSES 效果的对方区域集合（icp/_effect_icp_mult_helpers 自选折扣用）。

    复刻 zone_keywords 子串扫描 + '必须' 前50字符判定（condition+effect 无空格拼接）。
    仅 target_selection='OPPONENT_CHOOSES' 效果发射（apply_target_selection 先于本钩子）。
    """
    if not any(a.target_selection == 'OPPONENT_CHOOSES' for a in eff.atoms):
        return None
    _text = eff.condition_text + eff.effect_text
    _zones = [pref for kw, pref in _OPP_ZONE_KEYWORDS.items() if kw in _text]
    return {"zones": _zones, "is_mandatory": '必须' in _text[:50]}


def detect_ritual_material_source_restriction(eff, card):
    """仪式素材来源仅场上（isd_extensions/ritual.py:114 同款；仅仪式怪兽卡发射）。"""
    if not (card.ctype & TYPE_RITUAL):
        return None
    text = eff.condition_text + eff.effect_text
    if "只有场上" in text or _RITUAL_FIELD_ONLY_RE.search(text):
        return "RITUAL_MATERIAL_SOURCE_RESTRICTION", True
    return None


def detect_self_attack_activation_blocked(eff, card):
    """条件性自身限制的不能攻击/不能发动（syn/_causal_role.py:88-90 同款）。

    仅 PASSIVE_CONDITIONAL_SELF_RESTRICTION 效果发射；effect_text 子串与旧读一致。
    """
    if eff._trigger_condition != TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION:
        return []
    res = []
    if "不能攻击" in eff.effect_text:
        res.append(("SELF_ATTACK_BLOCKED", True))
    if "不能发动" in eff.effect_text:
        res.append(("ACTIVATION_BLOCKED", True))
    return res


def detect_self_exile_end_phase(eff, card):
    """特定阶段自动除外（mat/vul_helpers.py:49 模式3 同款；'这张卡...发动...除外'）。"""
    if _SELF_EXILE_END_PHASE_RE.search(eff.effect_text):
        return "SELF_EXILE_END_PHASE", True
    return None


def detect_self_return_hand_end_phase(eff, card):
    """结束阶段自身回手（mat/vul_helpers.py:29 模式1 同款；'结束阶段...这张卡...回到手卡'）。"""
    if _SELF_RETURN_HAND_END_PHASE_RE.search(eff.effect_text):
        return "SELF_RETURN_HAND_END_PHASE", True
    return None


def detect_symmetric_effect(eff, card):
    """双方对称影响（icp/_effect_icp_atoms.py:146 同款；condition+effect 无空格拼接）。"""
    if _SYMMETRIC_EFFECT_RE.search(eff.condition_text + eff.effect_text):
        return "SYMMETRIC_EFFECT", True
    return None


def detect_field_count_condition(eff, card):
    """条件含 场上有...张以上（syn/_causal_role.py:29 同款；仅 condition_text）。"""
    cond = eff.condition_text or ""
    if "场上有" in cond and "张以上" in cond:
        return "FIELD_COUNT_CONDITION", True
    return None


def detect_gy_banish_immune(eff, card):
    """墓地除外免疫关键词（isd_extensions/grave.py:42-43 同款；effect+condition 无空格）。"""
    eff_text = (eff.effect_text or '') + (eff.condition_text or '')
    if any(kw in eff_text for kw in _GY_BANISH_IMMUNE_KWS):
        return "GY_BANISH_IMMUNE", True
    return None


def detect_mentions_card_name(eff, card):
    """「」卡名提及 → 三分段列表（cond_or_effect/cost/cost_exact），替代原文读。

    供 TI（syn/_trait_reference 首名）、指名卡 deckbuilding（acc/_lock_deck raw cost）、
    召唤规则 ISD 惩罚（isd_extensions/named_req exact cost）三个消费方。逐字复刻旧扫描面：
    - cond_or_effect：eff.condition_text or eff.effect_text（TI 方向，绝不含 cost）
    - cost：eff.cost_text 全部 raw 提及（含字段引用，lock_deck 用）
    - cost_exact：eff.cost_text 排除字段引用（5 字符 lookahead 复刻 extract_exact_names）
    列表含自名（消费方各自 != card.cname 跳过，保 TI 首名跳自名语义）。
    """
    cond_or_effect, cost, cost_exact = [], [], []
    _ti_text = eff.condition_text or eff.effect_text or ""
    for _m in re.finditer(r'「([^」]+)」', _ti_text):
        cond_or_effect.append(_m.group(1))
    if eff.cost_text:
        for _m in re.finditer(r'「([^」]+)」', eff.cost_text):
            _name = _m.group(1)
            cost.append(_name)
            if re.match(r'(?:怪兽|卡|魔法|陷阱|字段)', eff.cost_text[_m.end():_m.end() + 5]):
                continue
            cost_exact.append(_name)
    if not (cond_or_effect or cost or cost_exact):
        return None
    return {"cond_or_effect": cond_or_effect, "cost": cost, "cost_exact": cost_exact}


def detect_self_reference(eff, card):
    """自身指代（这张卡）位置标志（icp 5 消费点各不同拼接，逐字复刻）。

    - in_cond_effect：'这张卡' in condition+effect（无空格）→ _frequency:58
    - destroy_self：'这张卡破坏' in condition+effect → _frequency:59
    - banish_self：正则 这张卡.{0,40}除外 in condition+effect → _frequency:117
    - in_effect：'这张卡' in effect → _self_destruct:52
    - summon_success_self：正则 这张卡...召唤成功 in condition+' '+effect（带空格）→ _timing:182
    """
    cond = eff.condition_text or ""
    efft = eff.effect_text or ""
    payload = {}
    if "这张卡" in (cond + efft):
        payload["in_cond_effect"] = True
    if ("这张卡" in cond) or ("这张卡" in efft):  # 4b-15: _has_self_constraint_trigger 同款（cond/eff 各自 OR）
        payload["in_cond_or_effect"] = True
    if "这张卡破坏" in (cond + efft):
        payload["destroy_self"] = True
    if _SELF_BANISH_RE.search(cond + efft):
        payload["banish_self"] = True
    if "这张卡" in efft:
        payload["in_effect"] = True
    if _SELF_SUMMON_SUCCESS_RE.search(cond + " " + efft):
        payload["summon_success_self"] = True
    return ("SELF_REFERENCE", payload) if payload else None


def detect_from_hand_activation(eff, card):
    """手卡发动相关标志（mat/eff 4 站点忠实原子化，各保现状零漂移）。

    - mentions_hand：'手卡' in condition+effect（无空格）→ mat/_common:23 + db_phase1:63（SS≥2 门控留消费端）
    - from_hand_any：'从手卡' in condition+cost+effect 或 '手卡' in 前50字符 → mat/_api:91
    - can_activate_from_hand：'可以从手卡' in effect → eff/_retention:90
    """
    cond = eff.condition_text or ""
    efft = eff.effect_text or ""
    payload = {}
    if "手卡" in (cond + efft):
        payload["mentions_hand"] = True
    full3 = cond + (eff.cost_text or "") + efft
    if "从手卡" in full3 or "手卡" in full3[:50]:
        payload["from_hand_any"] = True
    if "可以从手卡" in efft:
        payload["can_activate_from_hand"] = True
    return ("FROM_HAND_ACTIVATION", payload) if payload else None


def detect_from_hand_mention(eff, card):
    """从手卡提及（syn/_roles_core:99 handtrap 同款；'从手卡' in condition+cost）。

    勿用 FROM_HAND_ACTIVATION.from_hand_any（superset 含 effect+[:50]，会误判 handtrap）。
    """
    if "从手卡" in (eff.condition_text or '') + (eff.cost_text or ''):
        return "FROM_HAND_MENTION", True
    return None


def detect_self_equip_ability(eff, card):
    """装备能力提及（isd/dual_state:137 union 装备态同款；逐字复刻宽松正则）。

    正则本身会过匹配（给.*装备 跨从句），消费端 TYPE_UNION 门控兜底。
    """
    if _SELF_EQUIP_RE.search(eff.effect_text or ''):
        return "SELF_EQUIP_ABILITY", True
    return None


def detect_counter_atk_scaling(eff, card):
    """指示物驱动 ATK（isd/xyz_change:56 counter_atk_estimate 同款；逐字复刻）。"""
    if _COUNTER_ATK_RE.search(eff.effect_text or ''):
        return "COUNTER_ATK_SCALING", True
    return None


def detect_opponent_turn_mention(eff, card):
    """对方回合提及（syn/_ti_matching:184 同款；effect+condition 无空格，effect 在前）。

    消费端 get_trigger_probability 须保留 spell_speed>=2 门控（SPELL_SPEED 原子读）。
    """
    if '对方回合' in (eff.effect_text or '') + (eff.condition_text or ''):
        return "OPPONENT_TURN_MENTION", True
    return None


def detect_semantic_atoms(eff, card):
    """全部 Step A-5 语义原子检测；返回 [(type, payload), ...]（未命中过滤）。"""
    atoms = []
    _r = detect_ritual_material_source_restriction(eff, card)
    if _r:
        atoms.append(_r)
    atoms.extend(detect_self_attack_activation_blocked(eff, card))
    _r = detect_self_exile_end_phase(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_self_return_hand_end_phase(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_symmetric_effect(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_field_count_condition(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_gy_banish_immune(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_self_reference(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_from_hand_activation(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_from_hand_mention(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_opponent_turn_mention(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_self_equip_ability(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_counter_atk_scaling(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_mentions_card_name(eff, card)
    if _r:
        atoms.append(("MENTIONS_CARD_NAME", _r))
    _r = detect_opponent_zone_set(eff, card)
    if _r:
        atoms.append(("IMPLICIT_ZONE_OPERATION", _r))
    return atoms
