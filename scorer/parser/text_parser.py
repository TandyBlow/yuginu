"""
parser/text_parser.py — 效果文本分段 + 触发条件 + 原子效果提取
"""

import re
from typing import Optional
from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition,
    FrequencyRestriction, TimingWord, TargetType, SummonOrigin,
    AtomEffect, CostAtom, Lock, ScopeCondition,
    TriggerConstraint, CompoundTrigger, AlternativeTrigger,
)

T = TriggerCondition  # shorthand

# ===== 效果文本分段 =====

def segment_effects(card: Card) -> list[Effect]:
    text = card.effect_text.strip()
    if not text:
        return []
    text = _normalize_newlines(text)
    if card.monster_type == MonsterType.NORMAL:
        return []
    # P47-SYSFIX-ISSUE5: 提取编号选择性HARD_OPT声明，在过滤前保存
    selective_hard_opts = _extract_selective_hard_opt(text)
    text = _filter_psct_notes(text)
    text = _strip_preamble(text, card)
    text = re.sub(r'\u300c[^\u300d]+\u300d\u964d\u4e34[\u3002\uff0c]?', '', text).strip()
    effects = _segment_text(card, text)
    # P47-SYSFIX-ISSUE5: 将选择性HARD_OPT应用到匹配的效果编号
    _apply_selective_hard_opt(effects, selective_hard_opts)
    return effects


def _normalize_newlines(text: str) -> str:
    return text.replace('\r\n', '\n').replace('\r', '\n')


def _filter_psct_notes(text: str) -> str:
    """过滤PSCT附注行、频率声明行、连锁限制行"""
    psct = re.compile(
        r'^●?(?:从卡组|从墓地|从手卡|从额外卡组|把场上|把墓地|把额外卡组)'
        r'.{0,30}的效果[。]?\s*$', re.MULTILINE)
    # 频率声明：覆盖 "这个卡名的①效果1回合只能使用1次" ~ "这个卡名的①②的效果1回合各能使用1次"
    freq = re.compile(
        r'^这个卡名的(?:[\u2460-\u2473]+的)?'
        r'(?:卡在1回合只能发动1张|效果(?:1回合(?:只能|各能)使用\d次))'
        r'(?:[，,].+)?[。]?\s*$', re.MULTILINE)
    # 连锁限制："同一连锁上不能发动"
    chain_lock = re.compile(r'^同一连锁上不能发动[。]?\s*$', re.MULTILINE)
    text = freq.sub('', text)
    text = psct.sub('', text)
    text = chain_lock.sub('', text)
    return text.strip()


def _segment_text(card: Card, text: str) -> list[Effect]:
    """按编号/CHOOSE_ONE/此外分段。
    
    先按编号①-⑳切分，再在每个编号段内检测CHOOSE_ONE/●子弹。
    这样做能正确处理"既有①又有②(含●)"的混合文本结构。
    """
    if not text.strip():
        return []

    # 1) 先按编号①-⑳切分
    segments = re.split(r'(?=[\u2460-\u2473])', text)
    segments = [s.strip() for s in segments if s.strip()]

    if not segments:
        # 2) 无编号时尝试"此外"分段
        parts = re.split(r'此外[，。]', text)
        segments = [p.strip() for p in parts if p.strip()]

    if not segments and text:
        segments = [text]

    effects: list[Effect] = []
    for idx, seg in enumerate(segments):
        # CHOOSE_ONE regex: "效果"可选，覆盖"从以下选择/从以下效果选择"两种变体
        choose = re.search(r'从以下(?:效果)?(?:选择|选)(\d+)个(?:发动|适用)', seg)
        has_bullets = bool(re.search(r'●', seg))

        if has_bullets and choose:
            bullet_effects = _parse_choose_one(card, seg, choose)
            for e in bullet_effects:
                e.id = len(effects) + 1
                effects.append(e)
        elif has_bullets:
            bullet_effects = _parse_bullets(card, seg)
            for e in bullet_effects:
                e.id = len(effects) + 1
                effects.append(e)
        else:
            e = _parse_single_effect(card, seg, idx + 1)
            if e:
                e.id = len(effects) + 1
                effects.append(e)

    return effects


def _parse_choose_one(card: Card, text: str, choose_match) -> list[Effect]:
    bullets = re.findall(r'●(.+?)(?=●|$)', text, re.DOTALL)
    if not bullets:
        return _parse_numbered(card, text)
    # 从前言判断bullet是否属于主动发动（否则tc=UNKNOWN的bullet会被丢弃）
    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用)', text))
    effects = []
    for i, bt in enumerate(bullets):
        e = _parse_single_effect(card, bt.strip(), i + 1)
        if e:
            if e.trigger_condition == T.UNKNOWN and preamble_ignition:
                e.trigger_condition = T.IGNITION
            effects.append(e)
    return effects


def _parse_bullets(card: Card, text: str) -> list[Effect]:
    bullets = re.findall(r'●(.+?)(?=●|$)', text, re.DOTALL)
    if not bullets:
        return _parse_numbered(card, text)
    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用)', text))
    effects = []
    for i, bt in enumerate(bullets):
        e = _parse_single_effect(card, bt.strip(), i + 1)
        if e:
            if e.trigger_condition == T.UNKNOWN and preamble_ignition:
                e.trigger_condition = T.IGNITION
            effects.append(e)
    return effects


def _parse_numbered(card: Card, text: str) -> list[Effect]:
    segments = re.split(r'(?=[\u2460-\u2473])', text)
    segments = [s.strip() for s in segments if s.strip()]
    if not segments and text:
        segments = [text]
    return [e for i, s in enumerate(segments)
            for e in [_parse_single_effect(card, s, i + 1)] if e]


def _strip_preamble(text: str, card: Card) -> str:
    """剥离前导句——仅剥离卡片级别的规则声明与召唤条件，不处理编号效果内的文本。
    
    P47-SYSFIX-EMP2: 移除'1回合1次...发动'模式——此模式常出现在编号效果内部
    (如'②：1回合1次，自己主要阶段才能发动')，剥离会导致IGNITION触发词丢失。
    频率限制由_frequency()独立处理。
    """
    patterns = [
        # === 召唤规则（卡片级前导） ===
        r'这张卡用.+才能从额外卡组特殊召唤[。，]?',
        r'这张卡不能通常召唤[。，]?必须用.+才能特殊召唤[。，]?',
        r'这张卡不能通常召唤[。，]?',
        r'这张卡不能特殊召唤[。，]?',
        r'只要这张卡在场上·墓地存在[，,]当作通常怪兽使用[。，]?',
        r'场上的当作通常怪兽使用的这张卡可以作为通常召唤再\d次召唤[。，]?',
        r'这张卡(?:也)?可以把自己场上.+?解放[，,]从手卡特殊召唤[。，]?',
        r'这张卡也能(?:把自己|通过).{0,30}(?:解放|送去墓地|除外)来发动[。，]?',
        r'自己场上没有卡存在的场合[，,]这张卡的发动从手卡也能进行[。，]?',
        r'自己·对方回合[，,]把这张卡从手卡送去墓地才能发动[。，]?',
        r'这张卡在灵摆区域存在[，,].{0,30}才能发动[。，]?',
        r'这张卡只要在场上·墓地存在[，,]当作通常怪兽使用[。，]?',
        # === 融合素材行剥离（P47-SYSFIX-INFRA1） ===
        # 模式A: 「指定卡名」＋「字段」怪兽×N
        r'\u300c[^\u300d]+\u300d[＋\+](?:\u300c[^\u300d]+\u300d)?(?:.{0,30})?怪兽[×x](\d+)',
        # 模式B: 「字段」怪兽×N 或 种族族怪兽×N（不指名素材）
        r'(?:.{0,20}(?:族|属性))?怪兽[×x](\d+)只',
        # 模式C: 怪兽(等级X)＋怪兽(XX)+... （同调素材行保留给_text_segment处理）
        # 同调素材行 & 超量素材行 保留（非融合怪兽才有）
        # 模式D: 链接素材行（已在_segment_text前处理）
        # === 二重怪兽前导 ===
        r'●.{0,10}(?:再度召唤|二重召唤).{0,20}[。，]?',
        # === 灵摆效果文本中的'自己不能灵摆召唤...'前导 ===
        r'^自己.{0,10}不能(?:灵摆|特殊)召唤[。，]?',
    ]
    for pat in patterns:
        text = re.sub(pat, '', text).strip()
    return text


def _parse_single_effect(card: Card, text: str, eid: int) -> Optional[Effect]:
    if not text.strip():
        return None
    rule = _detect_rule_declaration(text, card)
    if rule:
        rule.id = eid
        return rule

    eff = Effect(id=eid, effect_text=text)
    _parse_parts(eff, text)
    eff.trigger_condition = _detect_trigger(text, card)

    if eff.trigger_condition in (T.SUMMON_RULE, T.NAME_TREATED_AS_ARCHETYPE, T.NAME_TREATED_AS_SPECIFIC_CARD):
        return eff

    eff.spell_speed = _spell_speed(eff, card, text)
    eff.timing_word = _timing_word(text)
    eff.is_mandatory = _is_mandatory(text)
    eff.is_quick_effect = _quick_effect(text)
    eff.frequency_restriction = _frequency(text, card)
    eff.targets_how = _targeting(text)
    eff.trigger_constraint = _trigger_constraint(text)
    eff.self_lock = _extract_locks(text)
    eff.compound_trigger = _build_compound_trigger(text, eff)
    eff.alternative_trigger = _build_alternative_trigger(text)
    eff.atoms = extract_atoms(text, card)
    eff.costs = _extract_costs(text)
    # P47-SYSFIX-INFRA2: PASSIVE zone限定提取
    if eff.trigger_condition == T.PASSIVE:
        if re.search(r'在怪兽(?:卡)?区域存在', text):
            eff.trigger_constraint = TriggerConstraint(constraint_type="SELF_IN_MONSTER_ZONE")
    # P47-SYSFIX-INFRA4: ON_OTHER_CARD_ACTIVATE sub_type推断
    # 注意: 不覆盖已有的FIELD_CONDITION等约束，而是在其基础上添加sub_type
    if eff.trigger_condition == T.ON_OTHER_CARD_ACTIVATE:
        sub_type_ct = None
        if re.search(r'(?:怪兽的效果|怪兽效果)', text):
            sub_type_ct = "OPPONENT_MONSTER_EFFECT_ACTIVATION"
        elif re.search(r'魔法卡', text):
            sub_type_ct = "OPPONENT_SPELL_ACTIVATION"
        elif re.search(r'陷阱卡', text):
            sub_type_ct = "OPPONENT_TRAP_ACTIVATION"
        if sub_type_ct:
            if eff.trigger_constraint is None:
                eff.trigger_constraint = TriggerConstraint(constraint_type=sub_type_ct)
            elif eff.trigger_constraint.constraint_type in ("FIELD_CONDITION", "FIELD_CONDITION_CARDTYPE_COUNT"):
                # 复合约束: 保留FIELD_CONDITION, 将sub_type存储为scope
                eff.trigger_constraint.scope = ScopeCondition(
                    scope_type="TRIGGER_SUBTYPE", value=sub_type_ct)
    if eff.trigger_condition == TriggerCondition.UNKNOWN and not eff.atoms and not eff.costs:
        return None
    return eff


# ===== CompoundTrigger / AlternativeTrigger 构建 =====

def _build_compound_trigger(text: str, eff: Effect) -> Optional[CompoundTrigger]:
    """构建 CompoundTrigger 结构"""
    m = re.search(r'(被[^的]+)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', text)
    if m:
        return CompoundTrigger(
            primary_trigger=m.group(1),
            secondary_constraint=f"ON_{m.group(2).upper() if m.group(2) in ('结束阶段','准备阶段','战斗阶段','主要阶段') else 'END_PHASE'}",
            temporal_relation="SAME_TURN"
        )
    m = re.search(r'(?:这张卡|此卡)(?:召唤·反转|召唤·特殊召唤|召唤)的回合的(结束阶段|准备阶段)', text)
    if m:
        return CompoundTrigger(
            primary_trigger="ON_SELF_SUMMONED_OR_FLIPPED",
            secondary_constraint="ON_END_PHASE" if '结束' in m.group(1) else "ON_STANDBY_PHASE",
            temporal_relation="SAME_TURN"
        )
    return None

def _build_alternative_trigger(text: str) -> Optional[AlternativeTrigger]:
    """构建 AlternativeTrigger 结构 (P47)"""
    if '或者' not in text:
        return None
    # 查找"事件A的场合或者事件B的场合"模式
    m = re.search(r'(.+?)(?:的场合|成功时|时)\s*或者\s*(.+?)(?:的场合|成功时|时)', text)
    if not m:
        return None
    option_a = m.group(1).strip()
    option_b = m.group(2).strip()
    # 简化为两个TriggerOption
    return AlternativeTrigger(
        triggers=[
            {"trigger_condition": "ON_SUMMON" if '召唤' in option_a else "UNKNOWN",
             "timing_window": 0.45, "spell_speed": 1, "has_self_constraint": '这张卡' in option_a},
            {"trigger_condition": "ON_TRIBUTED" if '解放' in option_b else "UNKNOWN",
             "timing_window": 0.25, "spell_speed": 1, "has_self_constraint": '这张卡' in option_b},
        ],
        relation="OR"
    )

def _parse_parts(eff: Effect, text: str):
    """§2.6规则4-10: 效果文本分段边界情况"""
    # 规则4: '才能发动'分割
    if '才能发动' in text:
        parts = text.split('才能发动', 1)
        eff.condition_text = parts[0]
        eff.effect_text = parts[1] if len(parts) > 1 else ''
        if '把' in parts[0] and re.search(r'(?:送去墓地|解放|除外|丢弃|回到手卡)', parts[0]):
            eff.cost_text = parts[0]
        # 规则5a: '那之后，可以'可选后续
        if '那之后' in eff.effect_text and '可以' in eff.effect_text:
            pass  # 保留在effect_text中，由atom提取处理
    # 规则6: '的场合，'分割（无才能发动时）
    elif m := re.match(r'(.+?)的(?:场合|时)(?:，|,)\s*(.+)', text):
        eff.condition_text = m.group(1)
        eff.effect_text = m.group(2)
    else:
        eff.effect_text = text


# ===== 触发条件判定 =====

def _detect_rule_declaration(text: str, card: Card) -> Optional[Effect]:
    if re.search(r'(?:这张卡的)?卡名(?:只要在[^存]*存在)?当作\u300c([^\u300d]+)\u300d使用', text):
        return Effect(trigger_condition=T.NAME_TREATED_AS_SPECIFIC_CARD, spell_speed=0, atoms=[])
    if re.search(r'(?:在)?规则上也当作\u300c([^\u300d]+)\u300d卡使用', text):
        return Effect(trigger_condition=T.NAME_TREATED_AS_ARCHETYPE, spell_speed=0, atoms=[])
    return None


def _detect_trigger(text: str, card: Card) -> TriggerCondition:
    # 0. 仪式召唤条件
    if re.search(r'\u300c[^\u300d]+\u300d\u964d\u4e34', text):
        return T.SUMMON_RULE
    # 1. 召唤规则 — 扩展变体覆盖（补充23）
    if re.search(r'(?:才能从额外卡组特殊召唤|不能通常召唤.{0,20}必须用)', text):
        return T.SUMMON_RULE
    if re.search(r'不用.{0,10}(?:召唤|特殊召唤).{0,5}不能(?:特殊召唤|召唤)', text):
        return T.SUMMON_RULE
    if re.search(r'(?:这张卡|此卡)不能(?:特殊召唤|被特殊召唤|召唤·特殊召唤)', text):
        return T.SUMMON_RULE
    if re.search(r'只能通过.{0,20}(?:来召唤|才能特殊召唤|来特殊召唤)', text):
        return T.SUMMON_RULE
    if re.search(r'这张卡用.{0,10}才能(?:从.{0,10})?特殊召唤', text):
        return T.SUMMON_RULE
    # 补充23扩展："解放/除外的场合才能特殊召唤/通常召唤"型召唤规则
    if re.search(r'(?:解放|除外|送去墓地).{0,20}的场合才能(?:特殊召唤|通常召唤|召唤)', text):
        return T.SUMMON_RULE
    # 补充23扩展："把...解放的场合才能..."
    if re.search(r'把自己场上.*?解放.{0,20}才能(?:特殊召唤|通常召唤)', text):
        return T.SUMMON_RULE
    # 2. USE_RESTRICTION
    if re.search(r'(?:不能作为|不能当作).{0,10}(?:素材|召唤)', text):
        return T.USE_RESTRICTION
    # 2b. USE_FACILITATION
    if re.search(r'(?:可以作为|可以当作)\d+只(?:的)?(?:数量解放|解放|祭品)', text):
        return T.USE_FACILITATION

    # 3. PASSIVE / PASSIVE_SUBSTITUTE — P47-SYSFIX-INFRA2: 提取zone限定
    if ('作为代替' in text or '可以作为代替' in text) and '才能发动' not in text:
        return T.PASSIVE_SUBSTITUTE
    if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and '才能发动' not in text:
        # 提取passive_zone: MONSTER_ZONE vs FIELD (generic)
        if re.search(r'在怪兽(?:卡)?区域存在', text):
            # 标记到effect的passive_zone，在_parse_single_effect中处理
            pass  # 由调用方设置
        return T.PASSIVE

    # 4. FLIP
    if re.match(r'^反转[：:]', text):
        return T.ON_FLIP

    # 5. CompoundTrigger
    if re.search(r'(?:被[^的]+)的回合的(?:结束阶段|准备阶段)才能发动', text):
        return T.AUTO_APPLY_FLAG_THEN_TRIGGER

    # 6. 手坑/从手卡发动 — 最高优先级
    if re.search(r'(?:从手卡|把这张卡从手卡).{0,10}(?:丢弃|送去墓地).{0,20}才能发动', text):
        if re.search(r'(?:怪兽效果|魔法|陷阱).{0,5}发动', text) and '之际' in text:
            return T.ON_ANY  # Ash-type: 之际 OR 效果发动
        if '之际' in text and '特殊召唤' in text:
            return T.ON_SPECIAL_SUMMON_ATTEMPT
        if re.search(r'(?:怪兽效果|魔法|陷阱).{0,5}发动', text):
            return T.ON_OTHER_CARD_ACTIVATE
        return T.ON_ANY

    # 6b. P47-SYSFIX-INFRA4: 检测ON_OTHER_CARD_ACTIVATE的子类型
    # "对方场上的怪兽的效果发动时" → MONSTER_EFFECT_ONLY
    # "对方把魔法卡发动时" → SPELL_ONLY
    # "对方把陷阱卡发动时" → TRAP_ONLY
    if re.search(r'对方.{0,15}(?:怪兽的效果|怪兽效果).{0,5}发动', text):
        return T.ON_OTHER_CARD_ACTIVATE  # sub_type将在_parse_single_effect中设置

    # 7. 召唤事件
    summon = [
        (r'通常召唤成功', T.ON_NORMAL_SUMMON), (r'反转召唤成功', T.ON_FLIP_SUMMON),
        (r'仪式召唤成功', T.ON_RITUAL_SUMMON), (r'融合召唤成功', T.ON_FUSION_SUMMON),
        (r'同调召唤成功', T.ON_SYNCHRO_SUMMON), (r'超量召唤成功', T.ON_XYZ_SUMMON),
        (r'链接召唤成功|连接召唤成功', T.ON_LINK_SUMMON), (r'灵摆召唤成功', T.ON_PENDULUM_SUMMON),
        (r'特殊召唤成功', T.ON_SPECIAL_SUMMON), (r'召唤成功', T.ON_SUMMON),
    ]
    for pat, tc in summon:
        if re.search(pat, text):
            return tc

    # 8. 之际（仅非手坑）
    if '之际' in text and '才能发动' not in text and '特殊召唤之际' in text:
        return T.ON_SPECIAL_SUMMON_ATTEMPT

    # 9. AUTO_APPLY
    if re.search(r'(?:召唤|特殊召唤)(?:时|的回合)适用', text):
        return T.AUTO_APPLY_ON_SUMMON

    # 10. 离场事件（按精确度从高到低排列，先匹配带owner/handler修饰的）
    events = [
        # -- Owner细分（P45-GAP-OWNER）--
        (r'被对方的效果破坏', T.ON_DESTROYED),  # 无独立枚举，通过TriggerConstraint细分
        (r'被对方战斗破坏', T.ON_BATTLE_DESTROYED),
        (r'因对方从场上离开', T.ON_LEAVE_FIELD),
        (r'因对方.{0,5}送去墓地', T.ON_SENT_TO_GY),
        (r'被对方除外', T.ON_BANISHED),
        # -- 来源细分（P25-GAP-5）--
        (r'从手卡被除外|从手卡除外', T.ON_BANISHED),
        (r'从墓地除外', T.ON_BANISHED),
        (r'从场上除外', T.ON_BANISHED),
        (r'从卡组除外', T.ON_BANISHED),
        # -- 通用 --
        (r'被战斗破坏', T.ON_BATTLE_DESTROYED),
        # P48-FIX-1: 被效果破坏的句法变体泛化
        # 原正则 (?:对方)? 仅覆盖空/对方，遗漏被卡/被怪兽/被魔法卡等泛指名词
        # 泛化后 .{0,8} 接受任意0-8字符的施动者名词嵌入
        (r'被.{0,8}的?效果破坏', T.ON_EFFECT_DESTROYED),
        (r'被破坏', T.ON_DESTROYED),
        (r'被送去墓地', T.ON_SENT_TO_GY),
        (r'从场上离开', T.ON_LEAVE_FIELD),
        (r'被除外', T.ON_BANISHED),
        (r'被解放', T.ON_TRIBUTED),
        (r'回到手卡', T.ON_RETURNED_TO_HAND),
        (r'回到卡组|返回卡组', T.ON_RETURNED_TO_DECK),
        (r'作为(?:同调|融合|链接|连接|超量)素材', T.ON_USED_AS_MATERIAL),
        # -- 战斗 --
        (r'攻击宣言', T.ON_ATTACK_DECLARED),
        (r'给予战斗伤害', T.ON_BATTLE_DAMAGE),
        (r'战斗破坏.{0,5}(?:对方)?怪兽', T.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
        (r'伤害计算时', T.ON_DAMAGE_STEP_CALC),
        (r'伤害步骤开始时', T.ON_DAMAGE_STEP_START),
        (r'伤害步骤结束时', T.ON_DAMAGE_STEP_END),
        (r'伤害计算后', T.ON_DAMAGE_STEP_AFTER),
        (r'伤害步骤', T.ON_DAMAGE_STEP),
        # -- 交互 --
        (r'成为(?:攻击|效果)的?对象', T.ON_TARGETED),
        (r'连锁\d+以上', T.ON_CHAIN),
        (r'受到.{0,5}效果伤害', T.ON_EFFECT_DAMAGE),
        (r'被装备卡装备|卡被装备', T.ON_EQUIPPED),
        # -- 阶段触发条件（仅匹配被动触发式，主动发动的"才能发动"归IGNITION处理） --
        #   "结束阶段时" / "结束阶段的场合" → ON_END_PHASE
        #   "直到结束阶段" / "主要阶段才能发动" → 不匹配（分别属于持续时间/IGNITION窗口）
        (r'结束阶段(?:时|的场合)', T.ON_END_PHASE),
        (r'准备阶段(?:时|的场合|开始)', T.ON_STANDBY_PHASE),
        (r'战斗阶段(?:时|的场合|开始)', T.ON_BATTLE_PHASE),
        # -- 其他 --
        (r'抽卡(?:时|的场合|阶段)', T.ON_DRAW),
        (r'被丢弃(?:时|的场合)', T.ON_DISCARD),
        # 对方作为主动方：排除"对方的主要阶段"等时机窗口，仅匹配对手实际行动
        #   "对方的效果"=对方+的效果, "对方把怪兽"=对方+把, "对方怪兽"=对方+怪兽
        (r'对方(?:把|怪兽|魔法|陷阱|从|在|卡组|场上|墓地|的效果|手卡).{0,15}(?:发动|召唤|特殊召唤)', T.ON_OTHER_CARD_ACTIVATE),
        (r'超量素材被取除', T.ON_DETACHED_AS_XYZ_MATERIAL),
        (r'成为超量素材', T.ON_ATTACHED_AS_XYZ_MATERIAL),
        # -- 自身特召触发(P23) --
        (r'自己把.{0,10}特殊召唤的场合', T.SELF_SPECIAL_SUMMONS_EXACT_NAME),
    ]
    for pat, tc in events:
        if re.search(pat, text):
            return tc

    # 11. CONDITIONAL_IGNITION — 补充22扩展：旧卡非PSCT回退
    # 不仅检测"才能发动"，还检测"可以发动"、"1回合1次"等旧卡主动语义标志
    has_activation = (
        '才能发动' in text or
        '可以发动' in text or
        bool(re.search(r'可以.{0,20}(?:特殊召唤|加入手卡|破坏|除外|送去墓地|回到)', text)) or
        '1回合1次' in text or
        '自己的主要阶段' in text or
        bool(re.search(r'发动[。]', text))
    )
    if has_activation:
        if re.search(r'(?:这张卡|此卡)在手卡.{0,10}墓地', text):
            return T.CONDITIONAL_IGNITION_FROM_HAND_GY
        if re.search(r'(?:这张卡|此卡)在手卡', text):
            return T.CONDITIONAL_IGNITION_FROM_HAND
        if re.search(r'(?:这张卡|此卡)在墓地', text):
            return T.CONDITIONAL_IGNITION_FROM_GY
        if re.search(r'(?:这张卡|此卡)在除外', text):
            return T.CONDITIONAL_IGNITION_FROM_BANISH
        if re.search(r'这张卡在灵摆区域存在', text):
            return T.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE
        if re.search(r'(?:自己|对方)场上.{0,15}的场合才能发动', text):
            return T.ON_ACTIVATION_CONDITIONAL
        return T.IGNITION

    # 12. IGNITION_FROM_HAND
    if re.search(r'(?:这张卡|此卡).{0,10}从手卡特殊召唤', text) and not re.search(r'(?:场合|时|召唤成功)', text):
        return T.IGNITION_FROM_HAND

    # 13. 补充17：魔法·陷阱卡默认触发条件继承
    # 魔陷卡无"召唤""被破坏"等怪兽事件，其触发条件由卡片类型天然决定
    if card.card_type in (CardType.SPELL, CardType.TRAP):
        # 有场上条件 → ON_ACTIVATION_CONDITIONAL（补充20）
        if re.search(r'(?:场上|自己|对方).{0,15}(?:存在|的场合|时).{0,10}才能发动', text):
            return T.ON_ACTIVATION_CONDITIONAL
        # 有被动持续效果关键词但无"发动" → PASSIVE
        if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and '才能发动' not in text and '可以发动' not in text:
            # 如果已有 PASSIVE 判定在步骤3，这里只处理漏掉的魔陷
            return T.PASSIVE
        # 默认：魔法·陷阱卡发动 = IGNITION
        return T.IGNITION

    # 14. P47-SYSFIX: 融合素材行未剥离 → 剩余文本为空或纯素材格式 → UNKNOWN
    if re.match(r'^[\u300c\+×x\d\s怪兽只族属性]+$', text):
        return T.SUMMON_RULE  # 素材行残余，按召唤规则处理

    return T.UNKNOWN


def _spell_speed(eff: Effect, card: Card, text: str) -> int:
    tc = eff.trigger_condition
    if tc in (T.PASSIVE, T.PASSIVE_SUBSTITUTE, T.SUMMON_RULE, T.AUTO_APPLY_ON_SUMMON,
              T.USE_RESTRICTION, T.USE_FACILITATION,
              T.NAME_TREATED_AS_ARCHETYPE, T.NAME_TREATED_AS_SPECIFIC_CARD):
        return 0
    if card.card_type == CardType.TRAP and card.trap_type and card.trap_type.name == "COUNTER":
        return 3
    if card.card_type == CardType.SPELL and card.spell_type and card.spell_type.name == "QUICKPLAY":
        return 2
    if card.card_type == CardType.TRAP:
        return 2
    if card.card_type == CardType.MONSTER:
        quick = [r'对方回合也能发动', r'自己·对方回合', r'双方回合',
                 r'任一方的回合', r'自己·对方的(?:回合|主要阶段|战斗阶段)']
        for p in quick:
            if re.search(p, text): return 2
    if tc == T.ON_SPECIAL_SUMMON_ATTEMPT: return 2
    if card.card_type == CardType.MONSTER and '对方' in text:
        # P47-SYSFIX-EMP3: 允许"对方"与动作词之间有最多15个中间修饰文本
        # 覆盖"对方场上的怪兽的效果发动时"等语序（"场上"位于"对方"和"发动"之间）
        if re.search(r'对方.{0,15}(?:特殊召唤|召唤|把怪兽|把卡|发动|进行)', text): return 2
    return 1


def _timing_word(text: str) -> TimingWord:
    if '之际' in text: return TimingWord.AT_THE_MOMENT_OF
    if '场合' in text: return TimingWord.IF
    if '时' in text: return TimingWord.WHEN
    return TimingWord.IF

def _is_mandatory(text: str) -> bool:
    return '可以' not in text.split('。')[0]

def _quick_effect(text: str) -> bool:
    return any(re.search(p, text) for p in
               [r'对方回合也能发动', r'自己·对方', r'双方回合', r'任一方的回合'])

# P47-SYSFIX-ISSUE5: 选择性HARD_OPT声明提取与应用

def _extract_selective_hard_opt(text: str) -> dict[int, FrequencyRestriction]:
    """从卡片文本中提取编号选择性频率声明
    如 "这个卡名的③的效果1回合只能使用1次" → {3: HARD_OPT_CARDNAME}
    如 "这个卡名的①②的效果1回合各能使用1次" → {1: HARD_OPT_PER_EFFECT, 2: HARD_OPT_PER_EFFECT}
    """
    result = {}
    # 模式A: "这个卡名的③的效果1回合只能使用1次" (单编号)
    m = re.search(r'这个卡名的([\u2460-\u2473])的效果1回合只能使用1次', text)
    if m:
        num = ord(m.group(1)) - ord('\u2460') + 1
        result[num] = FrequencyRestriction.HARD_OPT_CARDNAME
    # 模式B: "这个卡名的①②的效果1回合各能使用1次" (多编号)
    m = re.search(r'这个卡名的([\u2460-\u2473]+)的效果1回合各能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT
    return result


def _apply_selective_hard_opt(effects: list[Effect], selective_map: dict[int, FrequencyRestriction]):
    """将选择性HARD_OPT应用到对应编号的效果"""
    if not selective_map:
        return
    for eff in effects:
        if eff.id in selective_map:
            eff.frequency_restriction = selective_map[eff.id]

def _frequency(text: str, card: Card) -> FrequencyRestriction:
    # P47-SYSFIX-ISSUE5: 选择性HARD_OPT检测
    # "这个卡名的③的效果1回合只能使用1次" → 仅③受限制
    # 此模式在卡片前导中声明（被_filter_psct_notes过滤），不在effect文本内
    # 若effect_text自身含完整的"这个卡名的X的效果..." → 仍应为HARD_OPT_CARDNAME
    if '这个卡名的效果1回合只能使用1次' in text:
        return FrequencyRestriction.HARD_OPT_CARDNAME
    # P47-SYSFIX-ISSUE5: 检测"这个卡名的③的效果1回合只能使用1次"（选择性）
    if re.search(r'这个卡名的[\u2460-\u2473]的效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME  # 该effect文本含自身编号=此effect受限
    if '这个卡名的卡在1回合只能发动1张' in text:
        return FrequencyRestriction.HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF
    if re.search(r'\u300c[^\u300d]+\u300d在1回合只能发动1张', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME_VARIANT_LAUNCH
    if re.search(r'这个卡名的[\u2460-\u2473]+效果1回合各能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT
    if '1回合1次' in text: return FrequencyRestriction.SOFT_OPT
    if card.card_type in (CardType.SPELL, CardType.TRAP):
        return FrequencyRestriction.ONE_TIME_USE
    return FrequencyRestriction.NO_RESTRICTION

def _targeting(text: str) -> TargetType:
    if '选择' in text or '选' in text:
        if re.search(r'以.{0,15}为对象', text): return TargetType.OBJECT
        if '选' in text and '发动' in text: return TargetType.OBJECT
    return TargetType.NOT_APPLICABLE

def _trigger_constraint(text: str) -> Optional[TriggerConstraint]:
    """提取触发约束 — 覆盖框架§2.4.2全部14种"""
    # 1. 对方魔法发动限定
    if re.search(r'对方把魔法卡发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_SPELL_ACTIVATION")
    # 2. 对方陷阱发动限定
    if re.search(r'对方把陷阱卡发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_TRAP_ACTIVATION")
    # 3. 对方怪兽效果限定
    if re.search(r'对方把怪兽效果发动|对方怪兽的效果发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_MONSTER_EFFECT_ACTIVATION")
    # 4. 对方恰好特召1只
    if re.search(r'对方只把怪兽1只|只把怪兽1只特殊召唤', text):
        return TriggerConstraint(constraint_type="OPPONENT_SS_EXACTLY_ONE")
    # 5. 召唤方式过滤
    if re.search(r'(?:同调召唤成功|融合召唤成功|超量召唤成功|链接召唤成功|仪式召唤成功)', text):
        return TriggerConstraint(constraint_type="SUMMON_TYPE_FILTER")
    # 6. LP条件
    if re.search(r'自己基本分比对方(?:少|多)', text):
        return TriggerConstraint(constraint_type="SELF_LP_LOWER")
    # 7. 场上存在特定卡名
    if re.search(r'场上有表侧表示的.{0,5}存在的场合', text):
        return TriggerConstraint(constraint_type="FIELD_HAS_SPECIFIC_CARD")
    # 8. 墓地字段+卡片类型
    if re.search(r'自己墓地有.{0,20}存在的场合', text):
        return TriggerConstraint(constraint_type="GY_HAS_ARCHETYPE_CARDTYPE")
    # 9. 被本家效果破坏
    if re.search(r'被名字带有.{0,10}的卡的效果破坏|被.{0,10}卡的效果破坏', text):
        return TriggerConstraint(constraint_type="DESTROYED_BY_ARCHETYPE_EFFECT")
    # 10. 触发源scope过滤(P43)
    trigger_source_patterns = [
        r'(?:灵魂怪兽|调整怪兽|二重怪兽|反转怪兽|卡通怪兽|同盟怪兽)',
        r'(?:[一-鿿]+族怪兽)',
        r'(?:[光暗地水炎风神]属性怪兽)',
    ]
    for pat in trigger_source_patterns:
        if re.search(pat, text):
            return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE")
    # 11. 回合限定
    if re.search(r'对方回合', text) and '才能发动' in text:
        return TriggerConstraint(constraint_type="OPPONENT_TURN")
    if re.search(r'(?:自己回合|自己主要阶段)', text) and '才能发动' in text:
        return TriggerConstraint(constraint_type="OWN_TURN")
    # 12. 自身位置约束
    if re.search(r'这张卡在墓地存在的', text):
        return TriggerConstraint(constraint_type="SELF_IN_GY")
    if re.search(r'这张卡在除外(?:状态|中)', text):
        return TriggerConstraint(constraint_type="SELF_IN_BANISH")
    if re.search(r'(?:这张卡|此卡)在怪兽区域存在', text):
        return TriggerConstraint(constraint_type="SELF_IN_MONSTER_ZONE")
    # 13. 战斗相关
    if re.search(r'攻击力\d+以上.{0,10}(?:怪兽|进行战斗)', text):
        return TriggerConstraint(constraint_type="BATTLE_OPPONENT_ATK_RANGE")
    if re.search(r'自己怪兽进行战斗', text):
        return TriggerConstraint(constraint_type="SELF_MONSTER_IN_BATTLE")
    if re.search(r'这张卡以外的(?:自己)?怪兽', text):
        return TriggerConstraint(constraint_type="EXCLUDES_SELF_AS_PARTICIPANT")
    # 14. 通用场上条件 — P47-SYSFIX-EMP4: 接受逗号/句号/分号结尾，不强制要求"的场合"或"时"
    if re.search(r'(?:自己|对方)场上有.{0,20}(?:存在的场合|时|存在[，,。；;]|存在$)', text):
        constraint = TriggerConstraint(constraint_type="FIELD_CONDITION")
        # P47-SYSFIX-GAP7: 检测"融合怪兽N只以上"等复合条件，细化折扣
        type_count = re.search(r'(融合|同调|超量|链接|仪式)怪兽(\d+)只以上', text)
        if type_count:
            constraint.constraint_type = "FIELD_CONDITION_CARDTYPE_COUNT"
            constraint.min_value = int(type_count.group(2))
            constraint.scope = ScopeCondition(scope_type="MONSTER_CARD_TYPE_SINGLE",
                value={'融合':'FUSION','同调':'SYNCHRO','超量':'XYZ','链接':'LINK','仪式':'RITUAL'}.get(type_count.group(1), ''))
        return constraint
    return None

def _extract_locks(text: str) -> list[Lock]:
    locks = []
    lp = {
        r'不能把怪兽特殊召唤': "LOCK_NO_SS_AT_ALL",
        r'不能从卡组特殊召唤': "LOCK_NO_SS_FROM_DECK",
        r'不能从额外卡组特殊召唤': "LOCK_NO_SS_FROM_EXTRA",
        r'不能从墓地特殊召唤': "LOCK_NO_SS_FROM_GY",
        r'不能发动怪兽的效果': "LOCK_NO_MONSTER_EFFECT",
        r'不能攻击': "LOCK_NO_ATTACK",
        r'不能通常召唤': "LOCK_NO_NORMAL_SUMMON",
    }
    for pat, lt in lp.items():
        if re.search(pat, text):
            dur = "THIS_TURN"
            if '只要这张卡在场上存在' in text: dur = "WHILE_ON_FIELD"
            elif '这个效果的发动后' in text: dur = "POST_ACTIVATION"
            locks.append(Lock(lock_type=lt, duration=dur))
    return locks


# ===== Scope条件提取 =====

def _extract_scope(text: str, card: Card) -> list[list[ScopeCondition]]:
    """从文本中提取作用域条件（§3.1）"""
    scopes = []
    primary = []

    # SELF_ONLY — P48-FIX-7: 触发条件主语不应污染效果scope
    # "这张卡被破坏时，从卡组特召XXX" — "这张卡"是触发主语，非特召目标
    is_passive_aura = bool(re.search(r'(?:只要|若)(?:这张卡|此卡).{0,30}(?:存在|限).{0,10}(?:自己|对方|场上)', text))
    if not is_passive_aura:
        # P48-FIX-7: 检测"这张卡"是否为触发条件的主语（被/送去/除外/解放/作为素材/回到）
        is_trigger_subject = bool(re.search(
            r'(?:这张卡|此卡).{0,15}(?:被|送去|除外|解放|作为|回到|成为|召唤|特殊召唤|反转)', text))
        if re.search(r'(?:这张卡|此卡)(?:自身|本身)', text):
            primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.name))
        elif re.search(r'(?:这张卡|此卡)', text) and '对方' not in text[:20] and '场上的' not in text[:20]:
            # 仅当"这张卡"不是触发主语时才添加SELF_ONLY
            if not is_trigger_subject:
                primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.name))

    # EXACT_NAME — P48-FIX-8: 字段引用(名字带有「XX」)不应同时加EXACT_NAME
    # 先检测ARCHETYPE关键词，提取字段引用名，后续EXACT_NAME跳过它们
    archetype_ref_names: set[str] = set()
    archetype_keywords = ['字段', '卡名带有', '名字带有']
    for kw in archetype_keywords:
        if kw in text:
            for m in re.finditer(r'「([^」]+)」', text):
                archetype_ref_names.add(m.group(1))
                primary.append(ScopeCondition(scope_type="ARCHETYPE", value=m.group(1)))

    # EXACT_NAME — 仅当「名称」不是字段引用时才添加
    for m in re.finditer(r'「([^」]+)」', text):
        name = m.group(1)
        if name != card.name and name not in archetype_ref_names:
            primary.append(ScopeCondition(scope_type="EXACT_NAME", value=name))

    # ARCHETYPE (deduplicated, already added above)

    # RACE
    race_patterns = [
        r'(龙族|战士族|魔法师族|天使族|恶魔族|不死族|机械族|水族|炎族|'
        r'岩石族|鸟兽族|植物族|昆虫族|雷族|兽族|兽战士族|恐龙族|鱼族|'
        r'海龙族|爬虫类族|念动力族|幻龙族|电子界族|幻神兽族|创造神族|幻想魔族)'
    ]
    for pat in race_patterns:
        m = re.search(pat, text)
        if m:
            primary.append(ScopeCondition(scope_type="RACE", value=m.group(1)))
            break

    # ATTRIBUTE
    attr_m = re.search(r'([光暗地水炎风神])属性', text)
    if attr_m:
        primary.append(ScopeCondition(scope_type="ATTRIBUTE", value=attr_m.group(1)))

    # LEVEL — P48-FIX-2: 扩展匹配 "X星" 格式（如"5星以上"），补充范围检测
    level_m = re.search(r'(?:等级|星级)(\d+)', text)
    if level_m:
        primary.append(ScopeCondition(scope_type="LEVEL_EXACT", value=level_m.group(1)))
    elif '星' in text:
        # 匹配 "X星" 格式：数字前置+星+可选范围后缀
        star_m = re.search(r'(\d+)星(以上|以下|的)?', text)
        if star_m:
            lv = int(star_m.group(1))
            suffix = star_m.group(2) or ''
            if '以上' in suffix:
                primary.append(ScopeCondition(scope_type="LEVEL_RANGE", value={"min": lv, "max": None}))
            elif '以下' in suffix:
                primary.append(ScopeCondition(scope_type="LEVEL_RANGE", value={"min": None, "max": lv}))
            else:
                primary.append(ScopeCondition(scope_type="LEVEL_EXACT", value=str(lv)))

    # MONSTER_CARD_TYPE
    card_type_m = re.search(r'(仪式|融合|同调|超量|链接|灵摆|通常)(?:怪兽|召唤)', text)
    if card_type_m:
        type_map = {'仪式': 'RITUAL', '融合': 'FUSION', '同调': 'SYNCHRO', '超量': 'XYZ', '链接': 'LINK', '灵摆': 'PENDULUM', '通常': 'NORMAL'}
        primary.append(ScopeCondition(scope_type="MONSTER_CARD_TYPE_SINGLE", value=type_map.get(card_type_m.group(1), card_type_m.group(1))))

    # ABILITY
    ability_m = re.search(r'(灵魂|调整|二重|反转|卡通|同盟)怪兽', text)
    if ability_m:
        ability_map = {'灵魂': 'SPIRIT', '调整': 'TUNER', '二重': 'GEMINI', '反转': 'FLIP', '卡通': 'TOON', '同盟': 'UNION'}
        primary.append(ScopeCondition(scope_type="ABILITY", value=ability_map.get(ability_m.group(1), ability_m.group(1))))

    # ATK_RANGE
    atk_m = re.search(r'攻击力(\d+)以上', text)
    if atk_m:
        primary.append(ScopeCondition(scope_type="ATK_RANGE", value=atk_m.group(1)))

    # CARD_TYPE
    if re.search(r'魔法卡', text): primary.append(ScopeCondition(scope_type="CARD_TYPE", value="SPELL"))
    if re.search(r'陷阱卡', text): primary.append(ScopeCondition(scope_type="CARD_TYPE", value="TRAP"))
    if re.search(r'怪兽卡|怪兽', text) and not any(s.scope_type == "CARD_TYPE" for s in primary):
        primary.append(ScopeCondition(scope_type="CARD_TYPE", value="MONSTER"))

    # self_excluded检测
    if re.search(r'(?:这张卡|此卡)以外', text):
        for s in primary:
            s.self_excluded = True

    if primary:
        scopes.append(primary)

    return scopes if scopes else []


# ===== 原子效果提取 =====

def _is_negate_context(text: str) -> bool:
    """补充21：精确判定否定语义上下文
    
    仅当"无效"+"破坏"在同一否定语境中返回True。
    "那些卡破坏"等独立去除句不触发。
    """
    # 模式A：无效+破坏在同一语义单元
    if re.search(r'(?:那个|该|那次).{0,5}(?:效果|发动|召唤).{0,5}无效', text):
        if re.search(r'破坏', text):
            return True
    if re.search(r'(?:无效|不能发动).{0,10}(?:那个|该|那次)', text):
        return True
    # 模式B：召唤无效
    if re.search(r'(?:那次|那个).{0,5}(?:特殊召唤|召唤).{0,5}无效', text):
        return True
    # 模式C：Anti-chain
    if re.search(r'不能对应.{0,10}发动', text):
        return True
    return False


def extract_atoms(text: str, card: Card) -> list[AtomEffect]:
    atoms: list[AtomEffect] = []

    # 否定语义检测 — 这是一张无效/响应对方效果的卡
    # 补充21修正：仅当"无效"+"破坏"在同一否定上下文中才阻止去除原子提取
    # "那些卡破坏"等独立去除句不应触发is_negate
    is_negate = _is_negate_context(text)

    # A. 抽卡
    m = re.search(r'(?:从(?:自己)?卡组)?(?:抽|抽出|抽取)(\d+)张', text)
    if m and not is_negate:
        scopes = _extract_scope(text, card)
        atoms.append(AtomEffect(type="DRAW_PURE", base_value=1.0, quantity=int(m.group(1)), scopes_groups=scopes))

    # B. 检索
    if re.search(r'(?:从卡组).{0,15}(?:加入手卡)', text) and not is_negate:
        st = "SEARCH_ANY_CARD"; base = 1.6
        if re.search(r'\u300c[^\u300d]+\u300d', text): st = "SEARCH_EXACT_NAME"; base = 1.5
        qty = int(m.group(1)) if (m := re.search(r'(\d+)张', text)) else 1
        scopes = _extract_scope(text, card)
        atoms.append(AtomEffect(type=st, base_value=base, quantity=qty, source_locations={"DECK"}, scopes_groups=scopes))

    # C. 堆墓
    if re.search(r'从卡组.{0,20}(?:送去墓地|送入墓地)', text) and '不能' not in text[:30]:
        qty = int(m.group(1)) if (m := re.search(r'(\d+)张', text)) else 1
        atoms.append(AtomEffect(type="MILL_DECK_TOP", base_value=0.6, quantity=qty))

    # D. 回收
    if re.search(r'从(?:自己)?墓地.{0,20}(?:加入手卡|回到手卡)', text):
        atoms.append(AtomEffect(type="RECOVER_TO_HAND", base_value=1.5, source_locations={"GY"}))
    elif re.search(r'从除外.{0,20}(?:加入手卡|回到手卡)', text):
        atoms.append(AtomEffect(type="RECOVER_TO_HAND", base_value=1.5, source_locations={"BANISH"}))
    elif re.search(r'从(?:自己)?墓地.{0,20}(?:回到卡组|返回卡组)', text):
        atoms.append(AtomEffect(type="RECOVER_TO_DECK", base_value=0.8, source_locations={"GY"}))

    # E. 特殊召唤 (handtrap否定语义下仅保留NEGATE原子)
    if '特殊召唤' in text:
        if not is_negate:
            _extract_ss(atoms, text, card)
        # else: skip — the 特殊召唤 is describing what's being negated, not C's own effect

    # F. 去除
    _extract_removal(atoms, text, is_negate, card)

    # G. 无效
    _extract_negate(atoms, text, card)

    # H. 封锁
    _extract_lock(atoms, text, card)

    # I. LP
    m = re.search(r'给予(?:\D*?)(\d+)伤害', text)
    if m: atoms.append(AtomEffect(type="LP_DAMAGE", base_value=min(int(m.group(1)) / 1000 * 0.5, 2.0)))
    if '回复' in text and '基本分' in text: atoms.append(AtomEffect(type="LP_RECOVER", base_value=0.3))
    if re.search(r'攻击力数值的伤害', text): atoms.append(AtomEffect(type="LP_DAMAGE_EQUAL_TO_ATK", base_value=1.0))

    # J. ATK/DEF — 补充25扩展：双向匹配+临时vs永久区分
    if re.search(r'(?:攻击力|ATK).{0,20}(?:上升|提升|增加|变成|变为)', text) or \
       re.search(r'(?:上升|提升|增加|变成).{0,20}(?:攻击力|ATK)', text):
        base = 0.25 if re.search(r'直到(?:回合|结束阶段)', text) else 0.38
        atoms.append(AtomEffect(type="ATK_GAIN", base_value=base))
    if re.search(r'(?:守备力|DEF).{0,20}(?:上升|提升|增加|变成|变为)', text) or \
       re.search(r'(?:上升|提升|增加|变成).{0,20}(?:守备力|DEF)', text):
        base = 0.20 if re.search(r'直到(?:回合|结束阶段)', text) else 0.30
        atoms.append(AtomEffect(type="DEF_GAIN", base_value=base))

    # K. 代破
    if re.search(r'(?:可以作为代替|的代替)', text):
        atoms.append(AtomEffect(type="DESTROY_SUBSTITUTE", base_value=1.8))

    # L. 保护 — P47-SYSFIX-GAP1: 检测授予型保护(光环效果)
    # 当PASSIVE效果scope不含SELF_ONLY时→protection_target=SCOPE_OTHERS/SCOPE_ALL
    _is_aura = not any(
        s.scope_type == 'SELF_ONLY'
        for sg in (_extract_scope(text, card) or [])
        for s in sg
    ) and bool(re.search(r'(?:只要|若).{0,40}(?:存在|限)', text))
    _prot_target = "SCOPE_ALL" if _is_aura else "SELF"
    # P47-SYSFIX-GAP2: 检测per-beneficiary频率 "各1回合各有1次"
    _per_ben_freq = -1
    _pbf_m = re.search(r'(?:各1回合)?各有(\d)次', text)
    if _pbf_m:
        _per_ben_freq = int(_pbf_m.group(1))
    
    if re.search(r'不会成为(?:效果)?的?对象', text):
        atoms.append(AtomEffect(type="TARGET_IMMUNE", base_value=1.5, protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不能(?:把|选择).{0,10}作为(?:效果)?的?对象', text):
        atoms.append(AtomEffect(type="TARGET_IMMUNE_CANNOT_BE_TARGETED", base_value=1.6, protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被效果破坏', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.0, protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被战斗破坏', text):
        atoms.append(AtomEffect(type="BATTLE_DESTROY_IMMUNE", base_value=1.2, protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不受.{0,10}的效果影响', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.5, protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    # 附录A 保护变体
    if re.search(r'不能(?:把|将|选择).{0,5}作为.{0,5}对象', text) and not any(a.type in ('TARGET_IMMUNE','TARGET_IMMUNE_CANNOT_BE_TARGETED') for a in atoms):
        atoms.append(AtomEffect(type="TARGET_IMMUNE_CANNOT_BE_TARGETED", base_value=1.6, protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被战斗.{0,3}效果破坏', text):
        atoms.append(AtomEffect(type="EFFECT_DESTROY_IMMUNE", base_value=2.0, protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
        atoms.append(AtomEffect(type="BATTLE_DESTROY_IMMUNE", base_value=1.2, protection_target=_prot_target, per_beneficiary_frequency=_per_ben_freq))
    if re.search(r'不会被解放', text):
        atoms.append(AtomEffect(type="TRIBUTE_IMMUNE", base_value=1.5))
    if re.search(r'不能解放', text) and '这张卡' in text:
        atoms.append(AtomEffect(type="TRIBUTE_IMMUNE", base_value=1.5))

    # M. 控制权 — 双向匹配："得到...控制权" 或 "控制权...得到"
    if re.search(r'(?:得到|获得).{0,10}控制权|控制权.{0,10}(?:得到|获得)', text) and '对方' in text:
        atoms.append(AtomEffect(type="TAKE_CONTROL_FROM_OPPONENT", base_value=2.5))
    elif re.search(r'(?:控制权|得到这张卡).{0,10}对方', text):
        atoms.append(AtomEffect(type="GIVE_CONTROL_TO_OPPONENT", base_value=-0.5))

    # N. 卡名变更
    if re.search(r'(?:这张卡的)?卡名当作\u300c([^\u300d]+)\u300d使用', text):
        atoms.append(AtomEffect(type="NAME_CHANGE", base_value=1.0))

    # O. 补充24：新增原子类型
    # LEVEL_CHANGE
    if re.search(r'(?:等级|星级).{0,5}(?:变成|上升|下降|变化|变更)', text) or \
       re.search(r'(?:变成|变为).{0,5}(?:等级|星级)', text):
        atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=0.5))
    # SET_FACEDOWN
    if re.search(r'变成里侧', text):
        atoms.append(AtomEffect(type='SET_FACEDOWN', base_value=1.2))
    # RETURN_TO_EXTRA_DECK
    if re.search(r'回到(?:持有者)?(?:的)?额外卡组', text):
        atoms.append(AtomEffect(type='RETURN_TO_EXTRA_DECK', base_value=1.5))
    # DICE_ROLL / COIN_TOSS
    if re.search(r'掷.*?骰子', text):
        atoms.append(AtomEffect(type='DICE_ROLL', base_value=0.4))
    if re.search(r'投.*?硬币', text):
        atoms.append(AtomEffect(type='COIN_TOSS', base_value=0.4))
    # BATTLE_POSITION_CHANGE
    if re.search(r'变成(?:表侧攻击|表侧守备|里侧守备|攻击表示|守备表示)', text):
        atoms.append(AtomEffect(type='BATTLE_POSITION_CHANGE', base_value=0.6))
    # COUNTER_PLACE
    if re.search(r'放置.*?指示物', text) and not any(a.type == 'COUNTER_PLACE' for a in atoms):
        qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
        atoms.append(AtomEffect(type='COUNTER_PLACE', base_value=0.3, quantity=qty))
    # COUNTER_REMOVE
    if re.search(r'取除.*?指示物', text):
        qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
        atoms.append(AtomEffect(type='COUNTER_REMOVE', base_value=-0.3, quantity=qty))

    # 补充25扩展：BOUNCE简化措辞 — P47-SYSFIX: 排除BOUNCE_MASS避免重复
    if not any(a.type in ('BOUNCE', 'BOUNCE_MASS') for a in atoms):
        if re.search(r'(?:那只|那些|这些|对方场上).{0,10}(?:回到|返回).{0,5}手卡', text):
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner="OPPONENT"))
    
    # 补充25扩展：LP_DAMAGE 无具体数值
    if re.search(r'给与.*?(?:伤害|效果伤害)', text) and not any(a.type in ('LP_DAMAGE','LP_DAMAGE_EQUAL_TO_ATK') for a in atoms):
        m = re.search(r'(\d+)', text)
        if m:
            atoms.append(AtomEffect(type='LP_DAMAGE', base_value=min(int(m.group(1)) / 1000 * 0.5, 2.0)))
        else:
            atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.8))

    # 补充25扩展：LP_RECOVER 双向语序
    if (re.search(r'回复.*?基本分', text) or re.search(r'基本分.*?回复', text)) and \
       not any(a.type == 'LP_RECOVER' for a in atoms):
        atoms.append(AtomEffect(type='LP_RECOVER', base_value=0.3))

    # 补充25扩展：PIERCING_DAMAGE
    if (re.search(r'贯穿', text) or re.search(r'(?:守备力|守备|防御).{0,10}(?:超过|大于|高于).{0,10}(?:给与|给予)', text)) and \
       not any(a.type == 'PIERCING_DAMAGE' for a in atoms):
        atoms.append(AtomEffect(type='PIERCING_DAMAGE', base_value=0.5))

    # 补充25扩展：DIRECT_ATTACK 简化措辞
    if (re.search(r'可以直接攻击', text) or re.search(r'直接攻击(?:对方)?(?:玩家)?', text)) and \
       not any(a.type == 'DIRECT_ATTACK' for a in atoms):
        atoms.append(AtomEffect(type='DIRECT_ATTACK', base_value=0.3))

    # 补充25扩展：MULTI_ATTACK
    if re.search(r'(?:向|对).{0,5}(?:怪兽|对方).{0,5}(?:攻击|次).{0,5}(?:2|两|3|三|多)', text) and \
       not any(a.type == 'MULTI_ATTACK' for a in atoms):
        atoms.append(AtomEffect(type='MULTI_ATTACK', base_value=0.5))

    # 补充18：简化措辞回退原子提取（仅当前述精确模式均未命中时生效）
    _extract_bare_atoms(atoms, text, card)

    return atoms


def _extract_bare_atoms(atoms: list[AtomEffect], text: str, card: Card):
    """补充18：提取简化措辞的原子（bare destruction/search/SS等）"""
    existing = {a.type for a in atoms if a.type}
    
    # BARE_DESTROY: 不依赖is_negate（_is_negate_context已在外部判定）
    if 'DESTROY' not in existing:
        if re.search(r'(?:那张|那些|这些|场上的|对方场上|自己场上).{0,10}破坏', text):
            atoms.append(AtomEffect(type='DESTROY', base_value=1.8))
    
    # BARE_SEARCH: "加入手卡" 无"从卡组"前缀
    if not any(t and t.startswith('SEARCH') for t in existing):
        if re.search(r'(?:加入手卡|加入到手卡|拿回手卡)', text) and '从卡组' not in text:
            atoms.append(AtomEffect(type='SEARCH_ANY_CARD', base_value=1.2))
    
    # BARE_SS: "特殊召唤" 无来源区域
    if not any(t and (t.startswith('SS_') or 'SUMMON' in t) for t in existing):
        if '特殊召唤' in text and not re.search(r'从(?:卡组|手卡|墓地|除外|额外卡组)', text):
            if '自己场上' in text:
                atoms.append(AtomEffect(type='SS_FROM_HAND', base_value=0.8, source_locations={'HAND'}))
            elif '对方场上' in text:
                atoms.append(AtomEffect(type='SS_FROM_GY', base_value=0.6, source_locations={'GY'}))
            else:
                atoms.append(AtomEffect(type='SS_UNSPECIFIED', base_value=1.0, source_locations={'UNKNOWN'}))
    
    # BARE_SPIN: "回到卡组" 无明确限定
    if 'SPIN' not in existing:
        if re.search(r'(?:回到|返回)卡组', text):
            atoms.append(AtomEffect(type='SPIN', base_value=1.5))
    
    # BARE_BOUNCE: "回到手卡" + 对方
    if 'BOUNCE' not in existing and 'BOUNCE_MASS' not in existing:
        if re.search(r'(?:回到|返回).{0,5}手卡', text) and '对方' in text:
            atoms.append(AtomEffect(type='BOUNCE', base_value=1.3, target_owner="OPPONENT"))


def _extract_ss(atoms: list[AtomEffect], text: str, card: Card):
    """完整特殊召唤子类型区分"""
    scopes = _extract_scope(text, card)

    # 正规召唤（优先级最高）
    if '融合召唤' in text and '无视召唤条件' not in text:
        atoms.append(AtomEffect(type="FUSION_SUMMON", base_value=1.8, scopes_groups=scopes))
    elif '同调召唤' in text and '无视召唤条件' not in text:
        atoms.append(AtomEffect(type="SYNCHRO_SUMMON", base_value=1.8, scopes_groups=scopes))
    elif '超量召唤' in text and '无视召唤条件' not in text:
        atoms.append(AtomEffect(type="XYZ_SUMMON", base_value=2.0, scopes_groups=scopes))
    elif re.search(r'(?:链接召唤|连接召唤)', text) and '无视召唤条件' not in text:
        atoms.append(AtomEffect(type="LINK_SUMMON", base_value=1.8, scopes_groups=scopes))
    elif '仪式召唤' in text and '无视召唤条件' not in text:
        if '从手卡' in text or re.search(r'(?:这张卡|此卡).{0,10}(?:仪式|仪式召唤)', text):
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND", base_value=1.8, scopes_groups=scopes))
        elif '从卡组' in text:
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_DECK", base_value=2.2, scopes_groups=scopes))
        elif '无需' in text and '仪式魔法' in text:
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND_NO_SPELL", base_value=2.0, scopes_groups=scopes))
        else:
            atoms.append(AtomEffect(type="SS_RITUAL_FROM_HAND", base_value=1.8, scopes_groups=scopes))

    # 非正规召唤 — 按来源区分
    elif re.search(r'从(?:自己)?卡组.{0,20}特殊召唤', text):
        atoms.append(AtomEffect(type="SS_FROM_DECK", base_value=2.5, source_locations={"DECK"}, scopes_groups=scopes))
    elif re.search(r'(?:从|以)(?:自己|对方)?墓地.{0,20}特殊召唤', text):
        atoms.append(AtomEffect(type="SS_FROM_GY", base_value=2.0, source_locations={"GY"}, scopes_groups=scopes))
    elif '在自己场上特殊召唤' in text and ('墓地' in text or '墓' in text):
        atoms.append(AtomEffect(type="SS_FROM_GY", base_value=2.0, source_locations={"GY"}, scopes_groups=scopes))
    elif re.search(r'从除外.{0,20}特殊召唤', text):
        atoms.append(AtomEffect(type="SS_FROM_BANISH", base_value=1.8, source_locations={"BANISH"}, scopes_groups=scopes))
    elif re.search(r'从额外卡组.{0,20}特殊召唤', text):
        rider = "IGNORE_SUMMON_COND" if '无视召唤条件' in text else ""
        atoms.append(AtomEffect(type="SS_FROM_EXTRA_DECK", base_value=2.2, source_locations={"EXTRA_DECK"}, scopes_groups=scopes, rider=rider))
    elif re.search(r'从手卡.{0,20}特殊召唤', text) and not re.search(r'(?:这张卡|此卡).{0,5}从手卡', text):
        atoms.append(AtomEffect(type="SS_FROM_HAND", base_value=1.0, source_locations={"HAND"}, scopes_groups=scopes))

    # 自身特召（从手卡/墓地/除外）
    elif re.search(r'(?:这张卡|此卡).{0,15}(?:从手卡|可以).{0,10}特殊召唤', text):
        if '手卡·墓地' in text or ('手卡' in text and '墓地' in text):
            atoms.append(AtomEffect(type="SS_SELF_FROM_HAND_GY", base_value=1.5, source_locations={"HAND","GY"}, scopes_groups=scopes))
        elif '墓地' in text:
            atoms.append(AtomEffect(type="SS_SELF_FROM_GY", base_value=1.5, source_locations={"GY"}, scopes_groups=scopes))
        elif '除外' in text:
            atoms.append(AtomEffect(type="SS_SELF_FROM_BANISH", base_value=1.8, source_locations={"BANISH"}, scopes_groups=scopes))
        elif '灵摆区域' in text or '灵摆区' in text:
            atoms.append(AtomEffect(type="SS_SELF_FROM_PENDULUM_ZONE", base_value=1.1, source_locations={"FIELD"}, scopes_groups=scopes))
        else:
            atoms.append(AtomEffect(type="SS_SELF_FROM_HAND", base_value=0.8, source_locations={"HAND"}, scopes_groups=scopes))

    # Token / 衍生物
    elif '衍生物' in text or 'token' in text.lower():
        qty = int(m.group(1)) if (m := re.search(r'(\d+)只', text)) else 1
        atoms.append(AtomEffect(type="SS_TOKEN", base_value=1.3, quantity=qty, scopes_groups=scopes))

    # 守备表示特召
    if '守备表示特殊召唤' in text and atoms:
        atoms[-1].battle_position = "FACEUP_DEFENSE"
    elif '里侧守备表示特殊召唤' in text and atoms:
        atoms[-1].battle_position = "FACEDOWN_DEFENSE"


def _extract_removal(atoms: list[AtomEffect], text: str, is_negate: bool, card: Card):
    if is_negate: return
    # P47-SYSFIX-EMP1: 否定词预检——"不会/不能/免疫/免受"的保护声明不应提取为去除原子
    if re.search(r'(?:不会|不能|免疫|免受|防止).{0,10}(?:破坏|除外|回到|解放)', text):
        return  # 这是保护声明，非去除效果
    scopes = _extract_scope(text, card)
    if '里侧表示除外' in text:
        atoms.append(AtomEffect(type="BANISH_FACEDOWN", base_value=3.2, scopes_groups=scopes))
    elif re.search(r'除外(?!.*无效)', text):
        qty_all = 3 if '全部' in text else 1  # P47-SYSFIX-GAP4: 全部→期望3
        atoms.append(AtomEffect(type="BANISH", base_value=2.5, quantity=qty_all, scopes_groups=scopes))
    elif re.search(r'破坏(?!.*无效)', text):
        # P48-FIX-6: 被动被破坏不应提取为主动去除原子
        # "被...破坏"是自身被破坏(被动语态),非C对目标的去除动作
        if re.search(r'被.{0,10}破坏', text):
            # 文本含被动"被破坏"→仅当同时含主动去除的指示词时才提取
            # (如"这张卡被破坏时，选对方场上1张卡破坏"这种有独立主动去除的)
            # 保守处理:若破坏前仅出现"被"→视为纯被动，跳过
            active_destroy = re.search(r'(?<!被)(?:选|选择|把|将|那些|那张|对方场上|自己场上).{0,10}破坏', text)
            if not active_destroy:
                pass  # 纯被动被破坏，不提取DESTROY原子
            else:
                atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes))
        else:
            # P47-SYSFIX-GAP4: 全部→使用期望值模型
            if '全部' in text:
                atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes))
            else:
                # P47-SYSFIX-GAP8: 响应型去除检测
                is_resp = bool(re.search(r'对方.{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏', text))
                atoms.append(AtomEffect(type="DESTROY", base_value=2.0, quantity=1, scopes_groups=scopes, is_responsive_removal=is_resp))
    elif re.search(r'(?:回到卡组|返回卡组)', text):
        atoms.append(AtomEffect(type="SPIN", base_value=1.8))
    elif '回到持有者手卡' in text and '对方' in text:
        # P47-SYSFIX-GAP4/GAP5: 全体BOUNCE使用独立类型，填充target_owner
        if '全部' in text:
            atoms.append(AtomEffect(type="BOUNCE_MASS", base_value=3.2, quantity=3, scopes_groups=scopes, target_owner="OPPONENT"))
        else:
            atoms.append(AtomEffect(type="BOUNCE", base_value=1.5, scopes_groups=scopes, target_owner="OPPONENT"))
    elif '解放' in text and '对方场' in text:
        atoms.append(AtomEffect(type="TRIBUTE", base_value=2.5))
    elif '送去墓地' in text and '对方' in text and '破坏' not in text:
        atoms.append(AtomEffect(type="SEND_TO_GY", base_value=2.0))
    if re.search(r'(?:这张卡|此卡).{0,10}(?:回到持有者手卡|返回手卡)', text) and '才能发动' not in text:
        atoms.append(AtomEffect(type="SELF_RETURN_TO_HAND", base_value=-2.5))


def _extract_negate(atoms: list[AtomEffect], text: str, card: Card):
    # 补充19：PASSIVE上下文不提取NEGATE原子
    # "只要这张卡在场上存在，对方不能发动XX"是持续阻止，非反应式无效
    if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and '才能发动' not in text and '的场合' not in text:
        return
    # 补充19：PASSIVE_SUBSTITUTE上下文也不提取NEGATE
    if ('作为代替' in text or '可以作为代替' in text) and '才能发动' not in text:
        return
    
    scopes = _extract_scope(text, card)
    if re.search(r'(?:无效|不能发动)', text) and '发动' in text:
        if re.search(r'(?:那次|这个)(?:特殊召唤|召唤)无效.{0,10}破坏', text):
            atoms.append(AtomEffect(type="NEGATE_SUMMON", base_value=3.5, scopes_groups=scopes))
        elif '破坏' in text:
            atoms.append(AtomEffect(type="NEGATE_EFFECT_AND_DESTROY", base_value=3.5, scopes_groups=scopes))
        elif re.search(r'那个(?:效果|发动).{0,5}无效', text):
            atoms.append(AtomEffect(type="NEGATE_EFFECT_ONLY", base_value=2.5, scopes_groups=scopes))
        else:
            atoms.append(AtomEffect(type="NEGATE_EFFECT_ONLY", base_value=2.5, scopes_groups=scopes))


def _extract_lock(atoms: list[AtomEffect], text: str, card: Card):
    locks = [
        (r'不能从卡组把卡加入手卡', "LOCK_SEARCH_DECK", 2.5),
        (r'不能从卡组特殊召唤', "LOCK_SS_FROM_DECK", 2.5),
        (r'不能从额外卡组特殊召唤', "LOCK_SS_FROM_EXTRA", 3.0),
        (r'不能从墓地特殊召唤', "LOCK_SS_FROM_GY", 2.0),
        (r'不能从卡组把卡送去墓地', "LOCK_DECK_TO_GY", 2.0),
        (r'不能把.{0,5}魔法卡发动', "LOCK_ACTIVATE_SPELL", 2.0),
        (r'不能把.{0,5}陷阱卡发动', "LOCK_ACTIVATE_TRAP", 2.0),
        (r'不能把魔法.{0,3}陷阱卡发动', "LOCK_ACTIVATE_SPELL_TRAP", 3.0),
        (r'不能把怪兽特殊召唤', "LOCK_NO_SS_AT_ALL", 4.0),
    ]
    scopes = _extract_scope(text, card)
    for pat, lt, bv in locks:
        if re.search(pat, text): atoms.append(AtomEffect(type=lt, base_value=bv, scopes_groups=scopes))
    # P46-ISSUE-1: 区分不能攻击和不能直接攻击
    if re.search(r'不能(?:向|对).{0,5}(?:直接|玩家)攻击', text):
        pass  # RIDER_CANNOT_DIRECT_ATTACK — 不添加ATTACK_LOCK
    elif '不能攻击' in text and '直接攻击' not in text:
        atoms.append(AtomEffect(type="ATTACK_LOCK_TARGET", base_value=1.2))


def _extract_costs(text: str) -> list[CostAtom]:
    costs = []
    if m := re.search(r'(?:把自己场上|把(?:自己|对方)场上)(\d+)只怪兽解放', text):
        costs.append(CostAtom(type="COST_TRIBUTE", quantity=int(m.group(1))))
    if m := re.search(r'从手卡(?:把|将)(\d+)张卡?丢弃', text):
        costs.append(CostAtom(type="COST_DISCARD", quantity=int(m.group(1))))
    if '送去墓地才能发动' in text: costs.append(CostAtom(type="COST_SEND_TO_GY", quantity=1))
    if m := re.search(r'支付(\d+)基本分', text):
        costs.append(CostAtom(type="COST_LP", quantity=int(m.group(1))))
    if '除外才能发动' in text: costs.append(CostAtom(type="COST_BANISH", quantity=1))
    if re.search(r'(?:把超量素材取除|把这张卡的超量素材)', text):
        m = re.search(r'(\d+)个取除', text)
        costs.append(CostAtom(type="COST_DETACH_XYZ_MATERIAL", quantity=int(m.group(1)) if m else 1))
    if re.search(r'(?:自己场上|这张卡)(?:的)?回到手卡才能发动', text):
        costs.append(CostAtom(type="COST_RETURN_TO_HAND", quantity=1))
    # 补充cost类型
    if m := re.search(r'(?:从手卡|把手卡).{0,5}(\d+)张.{0,5}(?:除外|从游戏中除外)', text):
        costs.append(CostAtom(type="COST_BANISH_FROM_HAND", quantity=int(m.group(1))))
    if re.search(r'把(?:这张卡|此卡)解放', text):
        costs.append(CostAtom(type="COST_TRIBUTE_SELF", quantity=1))
    if re.search(r'把自己场上的卡.{0,5}破坏', text):
        costs.append(CostAtom(type="COST_DESTROY_OWN", quantity=1))
    if m := re.search(r'取除(\d+)个.{0,5}指示物', text):
        costs.append(CostAtom(type="COST_REMOVE_COUNTERS", quantity=int(m.group(1))))
    if re.search(r'把(?:这张卡|此卡)从游戏中除外', text):
        costs.append(CostAtom(type="COST_BANISH_SELF", quantity=1))
    return costs
