"""_effect — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
T = TriggerCondition  # shorthand

from parser.trigger_detector import (
    detect_trigger, detect_rule_declaration,
    spell_speed, timing_word, is_mandatory, is_quick_effect,
    frequency, targeting, trigger_constraint,
    build_compound_trigger, build_alternative_trigger,
    parse_effect_parts, classify_trigger_subject,
    restriction_duration,
)
from parser.atom_extractor import extract_atoms
from parser.scope_extractor import extract_scope
from parser.cost_extractor import extract_costs
from parser.lock_extractor import extract_locks
from parser.legacy_parser import apply_legacy_fallback
from parser.meta_effect_detector import detect_passive_meta_grant

from ._post_amplification import extract_amplification_condition, extract_conditional_amplification
from ._post_meta import _default_meta_base_value
from ._post_activation import _extract_activation_source

def _parse_single_effect(card: Card, text: str, eid: int) -> Optional[Effect]:

    """解析单个效果文本为Effect对象（委派到子模块）"""

    if not text.strip():

        return None

    # 规则声明

    rule = detect_rule_declaration(text, card)

    if rule:

        rule.id = eid

        return rule

    # §2.4.1.9: NAME_TREATED_AS_ARCHETYPE / NAME_TREATED_AS_SPECIFIC_CARD 非效果，不生成 Effect

    if re.search(r'(?:在)?规则上也当作(?:「[^」]+」卡?[、，]?)+使用', text):
        # 若文本还含有效果关键词（才能发动等），说明是效果+规则声明的混合文本，不应丢弃
        if not re.search(r'才能发动', text):
            return None
    if re.search(r'(?:这张卡的卡名(?:只要在[^存]*存在)?|卡名只要在[^存]*存在)当作「[^」]+」使用', text):
        return None

    eff = Effect(id=eid, effect_text=text)

    # 分段条件/效果文本

    parse_effect_parts(eff, text)

    # P22: 发动时状态条件检测——互相连接状态/额外连接状态/属性条件
    # 当condition/effect文本包含这类条件时，标记has_activation_state_condition=True
    # 供ICP阶段调用estimate_P_state进行概率估算
    _check_text = eff.condition_text + ' ' + eff.effect_text if eff.condition_text else text
    if re.search(r'互相连接状态', _check_text) or re.search(r'额外连接状态', _check_text) or re.search(r'场上有.*属性怪兽存在的场合', _check_text):
        eff.has_activation_state_condition = True

    # P47: AlternativeTrigger 优先级高于 ON_FLIP 和 ON_* (§2.4.3)

    alt = build_alternative_trigger(text, card)

    if alt:

        eff.alternative_trigger = alt

        eff.trigger_condition = T.ON_ANY  # AlternativeTrigger 覆盖具体触发条件

    else:

        # 触发条件 — 使用原始文本（含"才能发动"等分割关键词）

        eff.trigger_condition = detect_trigger(text, card)

    if eff.trigger_condition in (T.NAME_TREATED_AS_ARCHETYPE, T.NAME_TREATED_AS_SPECIFIC_CARD):

        return eff

    # §2.4.1.7: IGNITION边界——cost含"手卡"来源 且 无显式位置声明

    # 例: "把手卡·场上的这张卡送去墓地才能发动"→IGNITION+isd_modifier

    if eff.trigger_condition == T.IGNITION:

        has_hand_cost = bool(re.search(r'把手卡[^，。]*?(?:送去墓地|解放|除外|丢弃|回到|返回)', text))

        has_explicit_position = bool(re.search(r'(?:这张卡|此卡)(?:在手卡|在墓地|在除外|在灵摆)', text))

        if has_hand_cost and not has_explicit_position:

            eff.isd_modifier = "can_activate_from_hand"

    # 效果属性

    eff.spell_speed = spell_speed(eff, card, text)

    eff.timing_word = timing_word(text)

    eff.is_mandatory = is_mandatory(text, eff.trigger_condition)

    eff.is_quick_effect = is_quick_effect(text)

    eff.frequency_restriction = frequency(text, card)

    from model.card import FrequencyRestriction

    if eff.frequency_restriction in (

        FrequencyRestriction.ONE_TIME_USE,

    ):

        eff.is_one_time_use = True

    # P5-FIX: 效果自身抗性——"这个效果不会被无效化" / "this effect cannot be negated"
    if re.search(r'这个效果不会被无效化|this effect cannot be negated', text, re.IGNORECASE):
        eff.is_negation_immune = True

    eff.targets_how = targeting(text)

    # === 召唤方式条件（summon_origin_requirement）===
    # 检查效果文本中的召唤方式条件，匹配时设置 summon_origin_requirement
    from model.card import SummonOrigin
    from parser.regex_library import REGEX_ZH as _REGEX_ZH
    if eff.summon_origin_requirement == SummonOrigin.ANY:
        _summon_origin_patterns = [
            ('RITUAL_SUMMONED', SummonOrigin.RITUAL_SUMMONED),
            ('FUSION_SUMMONED', SummonOrigin.FUSION_SUMMONED),
            ('SYNCHRO_SUMMONED', SummonOrigin.SYNCHRO_SUMMONED),
            ('XYZ_SUMMONED', SummonOrigin.XYZ_SUMMONED),
            ('LINK_SUMMONED', SummonOrigin.LINK_SUMMONED),
            ('SPECIAL_SUMMONED_FROM_EXTRA', SummonOrigin.SPECIAL_SUMMONED_FROM_EXTRA),
            ('NORMAL_SUMMONED', SummonOrigin.NORMAL_SUMMONED),
            ('SPECIAL_SUMMONED_BY_OWN_RULE', SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE),
        ]
        for _key, _origin in _summon_origin_patterns:
            _pat = _REGEX_ZH.get(_key)
            if _pat and re.search(_pat, text):
                eff.summon_origin_requirement = _origin
                break

    # === 召唤素材条件（summon_material_condition）===
    # 检测"只使用XX怪兽作仪式/融合/同调召唤的这张卡"模式
    if eff.summon_material_condition is None:
        _material_patterns = [
            ('ALL_RITUAL_MATERIAL', 'ALL_RITUAL_MONSTERS', None),
            ('ALL_NORMAL_MATERIAL', 'ALL_NORMAL_MONSTERS', None),
            ('ALL_EFFECT_MATERIAL', 'ALL_EFFECT_MONSTERS', None),
            ('ALL_ARCHETYPE_MATERIAL', 'ALL_ARCHETYPE', 1),
        ]
        for _key, _filter_type, _val_group in _material_patterns:
            _pat = _REGEX_ZH.get(_key)
            if _pat:
                _m = re.search(_pat, text)
                if _m:
                    _filter_value = _m.group(_val_group) if _val_group is not None else None
                    eff.summon_material_condition = SummonMaterialCondition(
                        material_filter_type=_filter_type,
                        filter_value=_filter_value,
                    )
                    break

    eff.trigger_constraint = trigger_constraint(text)

    # P53008933-FIX: 自召唤触发→TRIGGER_SOURCE_SCOPE(EXACT_NAME)
    # 当触发效果使用「这张卡召唤·特殊召唤的场合」等自主语模式时，
    # 添加TRIGGER_SOURCE_SCOPE约束，使TI仅匹配此卡自身召唤事件，
    # 防止TI膨胀（将泛用监听者误算为可被任意召唤触发）。
    _SELF_SUMMON_TCS = frozenset({
        T.ON_SUMMON, T.ON_SPECIAL_SUMMON, T.ON_NORMAL_SUMMON,
        T.ON_FLIP_SUMMON, T.ON_RITUAL_SUMMON, T.ON_FUSION_SUMMON,
        T.ON_SYNCHRO_SUMMON, T.ON_XYZ_SUMMON, T.ON_LINK_SUMMON,
        T.ON_PENDULUM_SUMMON,
    })
    if eff.trigger_condition in _SELF_SUMMON_TCS:
        if (re.search(r'这张卡[^，。\n]{0,20}?(?:召唤·特殊召唤|召唤·反转|召唤|通常召唤|特殊召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤).{0,5}(?:的场合|时|的回合)', text)
            # P60187739-FIX: effect-body self-summon (e.g. 自己对怪兽的召唤成功的回合，这张卡可以从手卡特殊召唤)
            or re.search(r'这张卡[^，。\n]{0,30}(?:从手卡|从墓地|从卡组|从额外卡组)[^，。\n]{0,15}特殊召唤', text)
            # P69303178-FIX: anaphoric self-summon (e.g. 这个方法召唤的场合 — refers to self-summon method from previous sentence)
            or re.search(r'这个方法(?:召唤|特殊召唤|通常召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤).{0,5}(?:的场合|时)', text)
            # P70975131-FIX: self-summon with result complement "成功" (e.g. "这张卡特殊召唤成功的自己回合の结束阶段")
            # "成功" as verb complement adds 2+ chars after verb, pushing "回合" past the .{0,5} bound above
            or re.search(r'这张卡[^，。\n]{0,30}?(?:召唤·特殊召唤|召唤|通常召唤|特殊召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤)成功[的]', text)):
            _existing = eff.trigger_constraint
            _has_tss = _existing and getattr(_existing, 'constraint_type', '') == 'TRIGGER_SOURCE_SCOPE'
            if not _has_tss:
                from model.card import TriggerConstraint as TC, ScopeCondition as SC
                eff.trigger_constraint = TC(
                    constraint_type='TRIGGER_SOURCE_SCOPE',
                    scope=SC(scope_type='EXACT_NAME', value=card.name)
                )

    eff.self_lock = extract_locks(text)

    # P28: USE_RESTRICTION 时效维度提取

    if eff.trigger_condition == T.USE_RESTRICTION:

        eff.restriction_duration = restriction_duration(text)

    eff.compound_trigger = build_compound_trigger(text, eff)

    eff.alternative_trigger = build_alternative_trigger(text, card)

    # P??-FIX: 使用effect_text（去除了cost部分）而非原始text进行原子提取，
    # 避免cost动词（如"丢弃"）在原子提取中被误匹配为效果原子
    # 传入condition_text供隐式来源推断（如"以...墓地...为对象才能发动。那只怪兽特殊召唤"）
    eff.atoms = extract_atoms(eff.effect_text if eff.effect_text else text, card, condition_text=eff.condition_text)

    # P??-FIX: 从 optional_effect_text（"那之后，可以"拆分出的后半段）中提取原子
    if eff.optional_effect_text:
        opt_atoms = extract_atoms(eff.optional_effect_text, card)
        eff.atoms.extend(opt_atoms)

    from model.card import TargetType

    for a in eff.atoms:

        if not hasattr(a, 'targets_how') or a.targets_how == TargetType.NOT_APPLICABLE:

            a.targets_how = eff.targets_how

    # 战斗对象指代特殊规则：ON_DAMAGE_STEP/ON_BATTLE_DAMAGE/ON_ATTACK_DECLARED中
    # "那只怪兽"指代已确定的战斗对象，不取对象（OCG规则：战斗破坏效果不取对象）
    _battle_triggers = frozenset({
        T.ON_DAMAGE_STEP, T.ON_DAMAGE_STEP_START, T.ON_DAMAGE_STEP_CALC,
        T.ON_DAMAGE_STEP_AFTER, T.ON_DAMAGE_STEP_END,
        T.ON_BATTLE_DAMAGE, T.ON_ATTACK_DECLARED,
    })
    if eff.trigger_condition in _battle_triggers and re.search(r'那只怪兽', text):
        for a in eff.atoms:
            if hasattr(a, 'targets_how'):
                a.targets_how = TargetType.NON_OBJECT

    # P45新增·GAP-18修复: 使用cost_text（如有）或特殊标记无cost时跳过cost提取
    if eff.cost_text == 'GAP18_NO_COST':
        eff.costs = []
    elif eff.cost_text:
        # cost_text has been explicitly set by parse_effect_parts (found "才能发动" + cost keywords)
        eff.costs = extract_costs(eff.cost_text)
    elif eff.condition_text and eff.effect_text and eff.cost_text != 'GAP18_NO_COST':
        # P??-FIX: 有condition但无「才能发动」边界时，从effect_text尝试提取cost
        # 例：「当自己场上存在3只表侧表示的XX时，祭掉其中2只，就可以抽3张卡」
        # 此处的「祭掉」是cost动作，但旧卡无「才能发动」标记。
        # 仅当effect_text含cost类关键词时尝试，避免误提取效果动词为cost。
        _has_cost_keywords = bool(re.search(r'(?:祭|解放|作为祭品|丢弃|送去墓地|除外才能发动)', eff.effect_text))
        if _has_cost_keywords:
            eff.costs = extract_costs(eff.effect_text)
        else:
            eff.costs = []
    elif eff.effect_text and re.search(r'(?:每祭|祭掉|做祭品|作为祭品)', eff.effect_text):
        # 旧卡无「才能发动」时，从effect_text提取old-style成本（如「每祭掉…」）
        eff.costs = extract_costs(eff.effect_text)
    else:
        # No cost boundary found — don't fall back to full effect text, as that
        # can cause the cost extractor's P65-FIX pattern to misidentify effect
        # "送去墓地" as a cost (e.g., foam collapse 61622107).
        eff.costs = []

    # P56-ARCH-2: TriggerSubject分类

    eff.trigger_subject = classify_trigger_subject(text)

    # P49-FIX-1: activation_source——效果发动源位置提取

    eff.activation_source = _extract_activation_source(text, eff)

    # P54-FIX-7: PASSIVE_META_GRANT自动检测——赋予他者属性的PASSIVE效果

    if eff.trigger_condition == TriggerCondition.PASSIVE_META_GRANT:

        meta_type, meta_scope, target_type = detect_passive_meta_grant(text)

        if meta_type is not None:

            # 为PASSIVE_META_GRANT效果构建MetaEffectGrant原子

            atom = AtomEffect(

                type='META_EFFECT_GRANT',

                base_value=_default_meta_base_value(meta_type),

                meta_effect_type=meta_type,

                meta_effect_scope=meta_scope,

                meta_effect_target_type=target_type,

                data_source_layer='L0_TEXT_EXTRACTABLE',

            )

            eff.atoms.append(atom)

    # P52-ARCH-3: 旧卡文本回退解析器

    legacy_applied = apply_legacy_fallback(eff, card, text)

    if legacy_applied:

        # 回退解析成功后，从清理后的effect_text重新提取原子效果

        # （原始text混有cost动词，可导致原子误提取或遗漏）

        eff.atoms = extract_atoms(eff.effect_text, card)

        # 同时重新提取scope（原子可能依赖新的effect_text）

        # atoms已通过extract_atoms内部的scope提取重新获得scope信息

    # P21-P22: "再"语义消歧——"用X为素材的场合，再"=素材条件附加（非时序依赖）

    if '再' in text:

        prefix = text.split('再')[0]

        if re.search(r'用.{0,30}为素材', prefix):

            eff.no_sequential_discount = True  # 素材条件附加→"再"不触发时序依赖折扣

        elif re.search(r'这个效果的发动时.{0,30}的场合', prefix):

            eff.no_sequential_discount = True  # 发动时状态条件附加→"再"不触发时序依赖折扣

        # P22: "再"后接"可以"→后段原子选发（is_mandatory=False）

        post_text = text.split('再', 1)[1] if '再' in text else ''

        if '可以' in post_text:

            # P??-FIX(91434208): 排除多段攻击模式——"再N次可以[继续]攻击"中的
            # "再"表示"再次/追加"（语意单原子），而非独立效果分隔。
            # 若"再"后接数字+次+可以+攻击，说明是 MULTI_ATTACK 原子的一部分，
            # 不应触发 P22 分离逻辑（否则 post_text 无"再"前缀无法匹配 MULTI_ATTACK）。
            if re.search(r'再.{0,5}(?:\d+|[一二两三四五六七八九十百])(?:次|回|度).{0,20}(?:可以|能).{0,15}(?:继续攻击|攻击)', text):
                pass
            else:
                # extract_atoms 已在模块顶部导入，此处使用模块级绑定
                pre_text = text.split('再')[0]

                pre_atoms = extract_atoms(pre_text, card)

                post_atoms = extract_atoms(post_text, card)

                for a in post_atoms:

                    a.is_mandatory = False

                eff.atoms = pre_atoms + post_atoms

    # P53-FIX-2: PASSIVE隐式出场条件——"这个方法特殊召唤的这张卡的XX变成N"

    from parser.atom_missing import _detect_passive_implicit_summon_condition

    if _detect_passive_implicit_summon_condition(text):

        eff.trigger_condition = T.PASSIVE

        eff.spell_speed = 0

        eff.is_mandatory = True

        eff.summon_origin_requirement = SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE

    # §2.6 规则6: ConditionalEnhancement——"用X为素材的场合，再Y"

    # 将"再"之后的效果标记为素材条件增强

    m = re.search(r'用(.+?)为素材(?:作(?:融合|同调|链接|超量|仪式)召唤)?的场合[,，]再(.+)', text)

    if m:

        from model.card import ConditionalEffectAmplification, AmplificationCondition, AmplificationConditionType

        # extract_atoms 已在模块顶部导入
        from probability_tables import estimate_P_material

        # 从"再Y"部分提取增强原子

        zaipart = m.group(2).strip()

        amplified_atoms = extract_atoms(zaipart, card)

        if eff.conditional_enhancement is None:

            mat_cond_text = m.group(1)

            ca = ConditionalEffectAmplification(

                base_atoms=eff.atoms.copy(),

                amplification_condition=AmplificationCondition(

                    condition_text=mat_cond_text,

                    condition_type=AmplificationConditionType.MATERIAL_CONDITION,

                    P_condition_met=estimate_P_material(mat_cond_text, None),

                    is_per_activation=False,  # 召唤时一次性判定

                ),

                amplification_condition_text=mat_cond_text,

                amplified_atoms=amplified_atoms,

                P_amplification_condition_met=estimate_P_material(mat_cond_text, None),

            )
            eff.conditional_enhancement = ca
            eff.conditional_amplification = ca

    # P55-ARCH-4 规则11: ConditionalEffectAmplification提取
    # 优先级4（最低）：检测"对方场上/自己墓地有X存在的场合，那些Y"模式
    # 仅当未匹配更高优先级的条件结构时触发
    extract_conditional_amplification(eff, card)

    # §2.6 规则5a/规则10: "那之后，可以"——后段可选（必发/选发混合语义）
    # 拆分前段（必发）和后段（选发）原子，各自赋予对应的is_mandatory

    m = re.search(r'那之后[,，]可以(.+?)(?:。|$)', text)

    if m:

        post_text = m.group(1).strip()
        pre_text = text[:m.start()].strip()
        # extract_atoms 已在模块顶部导入
        pre_atoms = extract_atoms(pre_text, card)
        post_atoms = extract_atoms(post_text, card)

        for a in post_atoms:
            a.is_mandatory = False
            # §2.6 规则5a/规则10: 可选后续——后段原子 ×0.5（可选性折扣，玩家50%场景选择执行）
            a.base_value *= 0.5
            # §2.6 规则5c: 时序依赖——"那之后"后段原子 ×0.85
            a.sequential_dependency_discount = 0.85

        eff.atoms = pre_atoms + post_atoms

    # §2.6 规则5c-2: 隐式时序依赖检测（P21修复）

    # 检测模式：atom[i].type ∈ REMOVAL 且 atom[i+1].type ∈ {LP_DAMAGE, LP_DAMAGE_EQUAL_TO_ATK}

    # 且后段文本含指代（"那只怪兽"/"那些卡"/"那张卡"）

    _REMOVAL_TYPES = {"DESTROY", "BANISH", "BOUNCE", "SEND_TO_GY", "SPIN", "TRIBUTE", "DESTROY_MASS", "BOUNCE_MASS", "BANISH_FACEDOWN", "SPIN_TO_BOTTOM"}

    _LP_TYPES = {"LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK"}

    _PRONOUN_RE = re.compile(r'(?:那只怪兽|那些卡|那张卡|那只|那些|那张)')

    if '那之后' not in text:

        # 仅当无显式"那之后"标记时，才应用隐式时序依赖检测

        # 显式"那之后"匹配优先（5a/5b/5c），避免双重折扣

        for i in range(len(eff.atoms) - 1):

            if eff.atoms[i].type in _REMOVAL_TYPES and eff.atoms[i+1].type in _LP_TYPES:

                if eff.atoms[i+1].sequential_dependency_discount == 1.0:

                    if _PRONOUN_RE.search(text):

                        eff.atoms[i+1].sequential_dependency_discount = 0.85

    # §2.6 规则12: OptionalAlternativeActivationCost（P46新增·GAP-6修复）
    # 检测两种发动模式：(A) 免费发动(baseline); (B) 支付追加cost发动(enhanced)
    # 最终ICP = max(baseline_icp, enhanced_icp - cost_penalty)
    m = re.search(r'(?:这张卡|此卡)也能(.{0,40}(?:解放|送去墓地|除外))来发动', text)
    if not m:
        m = re.search(r'也能通过(.{0,20})来发动', text)
    if m:
        cost_text_raw = m.group(1).strip()
        if '解放' in cost_text_raw:
            cost_penalty = 2.0
            cost_type = 'COST_TRIBUTE'
        elif '除外' in cost_text_raw:
            cost_penalty = 1.5
            cost_type = 'COST_BANISH'
        else:
            cost_penalty = 1.0
            cost_type = 'COST_SEND_TO_GY'
        # 解析enhancement_type：如果是CHOOSE_ONE模式，标记为CHOOSE_ONE_UPGRADE
        enh_type = 'EFFECT_BOOST'
        if re.search(r'(?:选择|选).*(?:两方|双方|全部|适用)', text):
            enh_type = 'CHOOSE_ONE_UPGRADE'
        eff.optional_alt_cost = OptionalAlternativeActivationCost(
            cost_text=cost_text_raw,
            cost_atoms=[CostAtom(type=cost_type, quantity=1)],
            enhancement_effect_id=eff.id,
            enhancement_type=enh_type,
            baseline_icp=0.0,  # 由ICP计算阶段填充
            enhanced_icp=0.0,  # 由ICP计算阶段填充
            cost_penalty=cost_penalty,
        )
        # baseline路径：已计算的eff.atoms即为免费路径原子
        # enhanced路径：若为CHOOSE_ONE_UPGRADE，各bullet无需取max，可直接求和
        # 具体ICP计算在scoring/icp.py中处理

    # §2.6 规则13: ConditionalChoiceUpgrade（P46新增·GAP-3修复）
    # CHOOSE_ONE的选择数可在满足条件时升级（从"选1个"→"选两方"/"选全部"）
    # 增强路径 ICP = Σ(各bullet ICP) - condition_cost + enhanced_flexibility_bonus(+0.5)
    m = re.search(r'(?:(把.{0,20}(?:解放|送去墓地|除外)来|支付.{0,20}来)).{0,20}(?:发动|把这张卡发动)的场合.{0,10}可以选(两方|双方|全部|(\d+)方)(?:适用|发动)', text)
    if m:
        cond_desc = m.group(1).strip() if m.group(1) else ''
        upgraded = 2 if m.group(2) == '' or m.group(2) is None else int(m.group(2))
        # 检测condition对应的cost类型
        cond_cost = 'COST_TRIBUTE'
        if '支付' in cond_desc:
            cond_cost = 'COST_LP'
        elif '除外' in cond_desc:
            cond_cost = 'COST_BANISH'
        elif '送去墓地' in cond_desc:
            cond_cost = 'COST_SEND_TO_GY'
        eff.conditional_choice_upgrade = ConditionalChoiceUpgrade(
            condition=cond_desc,
            condition_cost=cond_cost,
            upgraded_count=upgraded,
            baseline_count=1,
        )

    # PASSIVE zone限定

    if eff.trigger_condition == T.PASSIVE:

        if re.search(r'在怪兽(?:卡)?区域存在', text):

            from model.card import TriggerConstraint as TC, ScopeCondition as SC

            eff.trigger_constraint = TC(constraint_type="SELF_IN_MONSTER_ZONE")

            eff.passive_zone = "MONSTER_ZONE"

        if re.search(r'在(?:魔法·陷阱|魔陷)(?:卡)?区域存在', text):

            eff.passive_zone = "SPELL_TRAP_ZONE"

    # P26: triggered_passive——"一次性触发→持续生效"复合模式
    # 适用于PASSIVE(永续效果中的触发描述)和ON_FLIP(反转+持续描述)等复合情况
    if eff.trigger_condition in (T.PASSIVE, T.ON_FLIP):
        if re.search(r'(?:反转|被破坏|送去墓地|被除外).{0,30}(?:只要|限).{0,20}(?:存在|在场)', text):
            eff.triggered_passive = True
        # ON_FLIP专用："反转："格式后接持续描述（永续/只要等）
        if eff.trigger_condition == T.ON_FLIP:
            if re.search(r'永续|只要.{0,20}存在', text):
                eff.triggered_passive = True

    # ON_OTHER_CARD_ACTIVATE sub_type推断

    if eff.trigger_condition == T.ON_OTHER_CARD_ACTIVATE:

        sub_type_ct = None

        if re.search(r'(?:怪兽的效果|怪兽效果)', text):

            sub_type_ct = "OPPONENT_MONSTER_EFFECT_ACTIVATION"

        elif re.search(r'魔法卡', text):

            sub_type_ct = "OPPONENT_SPELL_ACTIVATION"

        elif re.search(r'陷阱卡', text):

            sub_type_ct = "OPPONENT_TRAP_ACTIVATION"

        if sub_type_ct:

            from model.card import ScopeCondition as SC

            if eff.trigger_constraint is None:

                from model.card import TriggerConstraint as TC

                eff.trigger_constraint = TC(constraint_type=sub_type_ct)

            elif eff.trigger_constraint.constraint_type in ("FIELD_CONDITION", "FIELD_CONDITION_CARDTYPE_COUNT"):

                eff.trigger_constraint.scope = SC(scope_type="TRIGGER_SUBTYPE", value=sub_type_ct)

    # §2.4.0.2: ON_TARGETED 子类型拆分

    if eff.trigger_condition == T.ON_TARGETED:

        if re.search(r'成为攻击[·.．]?效果的对象|成为攻击或效果的对象|被选择为攻击[·.．]?效果的对象', text):

            eff.on_targeted_sub_type = "BOTH"

        elif re.search(r'成为攻击的对象|被选择为攻击对象', text):

            eff.on_targeted_sub_type = "ATTACK_TARGET"

        elif re.search(r'成为效果的对象|被选择为效果的对象', text):

            eff.on_targeted_sub_type = "EFFECT_TARGET"

    # 当 trigger=UNKNOWN/SUMMON_RULE/RITUAL_CONDITION 且无原子/无cost时，
    # 仅在效果文本极短（<=15字符，合理推断为残余无意义文本）时才丢弃。
    # 旧式卡片可能使用非标准措辞导致无原子匹配但确有效果，不应静默丢弃。
    if eff.trigger_condition in (TriggerCondition.UNKNOWN, TriggerCondition.SUMMON_RULE, TriggerCondition.RITUAL_CONDITION) and not eff.atoms and not eff.costs:
        if len(text.strip()) <= 15:
            return None

    return eff

# ===== P49-FIX-1: activation_source提取 =====
