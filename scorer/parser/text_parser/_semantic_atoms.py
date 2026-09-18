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
# 4b-21 起 mat 批：vul_phaseD P1 连接状态保护（立即相邻，勿"修复"）
_LINK_STATE_IMMUNE_RE = re.compile(r'(?:不会|不被)(?:战斗|效果|成为)')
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
    # 4b-24: obb 原始拼接（mat/obb full_text 同款，cond+eff 无空格；供卡名子串匹配，deck 依赖不可解析期知）
    cond_effect_text = (eff.condition_text or '') + (eff.effect_text or '')
    if not (cond_or_effect or cost or cost_exact or cond_effect_text):
        return None
    return {"cond_or_effect": cond_or_effect, "cost": cost, "cost_exact": cost_exact,
            "cond_effect_text": cond_effect_text}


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


def detect_conditional_nsm(eff, card):
    """条件性通召豁免的场上条件分类（conditional_isd P(condition_met) 同款；仅 CONDITIONAL_NSM 触发发）。

    分支序逐字复刻：场上有+以上 → 对方场上有 → 自己场上没有怪兽 → else。
    """
    if eff._trigger_condition != TriggerCondition.CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
        return None
    _cond = eff.condition_text or ''
    if '场上有' in _cond and '以上' in _cond:
        _am = re.search(r'「([^」]+)」', _cond)
        _tm = re.search(r'(\d+)张以上', _cond)
        return "CONDITIONAL_NSM", {'mode': 'FIELD_COUNT',
                                   'archetype': _am.group(1) if _am else '',
                                   'threshold': int(_tm.group(1)) if _tm else 2}
    if '对方场上有' in _cond:
        return "CONDITIONAL_NSM", {'mode': 'OPPONENT_FIELD'}
    if '自己场上没有怪兽' in _cond:
        return "CONDITIONAL_NSM", {'mode': 'OWN_NO_MONSTER'}
    return "CONDITIONAL_NSM", {'mode': 'GENERIC'}


def detect_fusion_enabler(eff, card):
    """融合提及（acc/_isd_ed fusion_enablers 同款；'融合' in eff+cond）。"""
    if '融合' in (eff.effect_text or '') + (eff.condition_text or ''):
        return "FUSION_ENABLER", True
    return None


def detect_gy_hate(eff, card):
    """墓地针对（mat vul_prologue/vul_helpers 同款；墓地 in eff+cond，除外/不能 in eff 单独）。"""
    if '墓地' in (eff.effect_text or '') + (eff.condition_text or ''):
        if '除外' in (eff.effect_text or '') or '不能' in (eff.effect_text or ''):
            return "GY_HATE", True
    return None


def detect_draw_on_ss_handtrap(eff, card):
    """抽+特召手坑画像（mat vul_prologue/vul_helpers has_maxx_c_like 同款；SS>=2 门控留消费端）。"""
    if ('抽' in (eff.effect_text or '') + (eff.condition_text or '')
            and '特殊召唤' in (eff.effect_text or '') + (eff.condition_text or '')):
        return "DRAW_ON_SS_HANDTRAP", True
    return None


def detect_targets_opponent(eff, card):
    """目标指向对方（mat/db active_disruption 同款；对方/其他卡/另外的 in cond+eff）。"""
    _t = (eff.condition_text or '') + (eff.effect_text or '')
    if '对方' in _t or '其他卡' in _t or '另外的' in _t:
        return "TARGETS_OPPONENT", True
    return None


def detect_gy_involved(eff, card):
    """墓地涉入（mat/vul_phaseD GY-watcher 同款；墓地 in cond+eff）。"""
    if '墓地' in (eff.condition_text or '') + (eff.effect_text or ''):
        return "GY_INVOLVED", True
    return None


def detect_link_conditioned_protection(eff, card):
    """连接状态条件保护（mat/vul_phaseD P55-FIX-1 同款；仅 effect_text）。"""
    _e = eff.effect_text or ''
    payload = {}
    if '连接状态' in _e and _LINK_STATE_IMMUNE_RE.search(_e):
        payload['link_state_immune'] = True
    if '连接' in _e:
        payload['link_mention'] = True
    return ("LINK_CONDITIONED_PROTECTION", payload) if payload else None


def detect_conditional_protection(eff, card):
    """条件性保护脆弱性（mat/vul_phaseC P29-GAP-4 同款 pat1-4 elif 优先级；pat5 trigger_constraint 留消费端）。

    2026-09-18: 先要求同段确有自身保护语义——否则"怪兽存在的场合"这类发动条件会误标保护脆弱性。
    只认自身保护措辞（不受/不会被/不能成为对象…），"把对方效果无效化"不算。
    """
    _t = (eff.condition_text or '') + (eff.effect_text or '')
    if not re.search(r'不受|不会?被|不会?成为|不能成为|不能把|作为[^。，\n]{0,10}代替|为对象[^。]{0,20}无效', _t):
        return None
    if '有「' in _t and '」装备' in _t:
        return "CONDITIONAL_PROTECTION", {'fragility': 0.65, 'pattern': 'equip'}
    if '指示物' in _t and any(kw in _t for kw in ['有', '放置', '搭载']):
        fragility = 0.55 if ('魔力指示物' in _t or '武士道指示物' in _t) else 0.70
        return "CONDITIONAL_PROTECTION", {'fragility': fragility, 'pattern': 'counter'}
    if '场上有表侧表示的「' in _t or ('场上有「' in _t and '」存在' in _t):
        return "CONDITIONAL_PROTECTION", {'fragility': 0.50, 'pattern': 'named_field'}
    if '有X只以上' in _t or '怪兽存在的场合' in _t:
        return "CONDITIONAL_PROTECTION", {'fragility': 0.75, 'pattern': 'count_field'}
    return None


def detect_opponent_turn_mention(eff, card):
    """对方回合提及（syn/_ti_matching:184 同款；effect+condition 无空格，effect 在前）。

    消费端 get_trigger_probability 须保留 spell_speed>=2 门控（SPELL_SPEED 原子读）。
    """
    if '对方回合' in (eff.effect_text or '') + (eff.condition_text or ''):
        return "OPPONENT_TURN_MENTION", True
    return None


def detect_opponent_hand_disruption(eff, card):
    """对手手牌破坏威胁（mat/vul_phaseC2:37-45 同款；full_ot = condition+cost+effect 无空格）。

    - 丢弃类（丢弃对方手卡/确认对方手卡并选1张丢弃/随机丢弃/手卡.*丢弃）→ 威胁 1.0
    - 除外送墓回手类（对方手卡.*除外|送墓|回到）→ 威胁 0.8
    只发命中值（1.0 优先于 0.8，复刻原 elif 顺序）。
    """
    _t = (eff.condition_text or '') + (eff.cost_text or '') + (eff.effect_text or '')
    # P??-FIX: 旧 `手卡.*丢弃` 把"从手卡丢弃自己"（灰流丽/屋敷童自弃代价）误判为手牌破坏。
    # 收紧为"丢弃对方手卡/对方手卡被弃"（对方手卡语义），排除自弃代价。
    if (any(kw in _t for kw in ['确认对方手卡并选1张丢弃'])
            or re.search(r'对方.{0,8}手卡.{0,10}(?:丢弃|选)', _t)
            or re.search(r'(?:随机)?丢弃.{0,8}对方.{0,8}手卡', _t)):
        return "OPPONENT_HAND_DISRUPTION", {'threat': 1.0}
    if (re.search(r'对方手卡.*除外', _t) or re.search(r'对方手卡.*送墓', _t)
            or re.search(r'对方手卡.*回到', _t)):
        return "OPPONENT_HAND_DISRUPTION", {'threat': 0.8}
    return None


def detect_add_global_effect(eff, card):
    """'这个回合...以下效果适用 / 不能X' → 添加全局效果标记（增殖的G/小丑与锁鸟型）。

    外层效果的动作 = 添加一个本回合持续的全局效果（用户设计 2026-08-16）；子效果（bullet/LOCK）
    平铺同组。本原子是结构化标记（is_meta），子效果的动作原子已独立计分。
    """
    _t = (eff.condition_text or '') + (eff.effect_text or '')
    if '这个回合' in _t and ('以下效果适用' in _t or '不能' in _t):
        # player_scope 优先级：双方 > 自己 > 对方（增殖的G"自己抽1张"受益者=自己，
        # 不能从子句"对方把怪兽特殊召唤"误判为对方）
        _ps = 'BOTH' if '双方' in _t else ('SELF' if '自己' in _t else ('OPPONENT' if '对方' in _t else 'ANY'))
        return "ADD_GLOBAL_EFFECT", {
            'duration': 'THIS_TURN',
            'player_scope': _ps,
        }
    return None


def detect_trap_activation_grant(eff, card):
    """'可以把陷阱卡在盖放的回合发动' → 陷阱盖放当回合发动授予（白银之城的狂时钟①型）。

    规则修改类授予（类似 ADDITIONAL_NORMAL_SUMMON_GRANT 追加通召）：让通常陷阱卡
    盖放当回合就能发动。is_meta 标记，消费端可后续接线。
    """
    _t = (eff.condition_text or '') + (eff.effect_text or '')
    if re.search(r'(?:通常陷阱卡|陷阱卡)[^。，\n]{0,10}在盖放的回合[^。，\n]{0,10}(?:才)?能?发动', _t):
        return "TRAP_ACTIVATION_ON_SET_TURN", True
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
    _r = detect_opponent_turn_mention(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_self_equip_ability(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_counter_atk_scaling(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_fusion_enabler(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_conditional_nsm(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_gy_hate(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_draw_on_ss_handtrap(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_targets_opponent(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_gy_involved(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_link_conditioned_protection(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_conditional_protection(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_mentions_card_name(eff, card)
    if _r:
        atoms.append(("MENTIONS_CARD_NAME", _r))
    _r = detect_opponent_zone_set(eff, card)
    if _r:
        atoms.append(("IMPLICIT_ZONE_OPERATION", _r))
    _r = detect_opponent_hand_disruption(eff, card)
    if _r:
        atoms.append(("OPPONENT_HAND_DISRUPTION", _r))
    _r = detect_add_global_effect(eff, card)
    if _r:
        atoms.append(_r)
    _r = detect_trap_activation_grant(eff, card)
    if _r:
        atoms.append(_r)
    return atoms
