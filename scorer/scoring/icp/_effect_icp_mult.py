from model.card import get_trigger_condition, get_trigger_decl, meta_value

"""_effect_icp_mult — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""


from database.card_db import TYPE_MONSTER
from model.card import (
     TriggerCondition, TimingWord,

)
from probability_tables import (
    TIMING_WORD, SPELL_SPEED,
)


from ._frequency import _aggregate_frequency
from ._timing import _get_timing_window
from ._effect_icp_mult_helpers import _apply_cond_timing_discount, _compute_opponent_self_select

def _compute_effect_multipliers(meta, full, atoms, card):
    freq_mult = _aggregate_frequency(meta, full, atoms, card)
    timing_mult = _get_timing_window(meta, full, card)
    # §2.4.3: AlternativeTrigger的spell_speed = max(各子选项spell_speed)
    if get_trigger_decl(full).alternative_trigger and get_trigger_decl(full).alternative_trigger.triggers:
        alt_ss = max(opt.spell_speed for opt in get_trigger_decl(full).alternative_trigger.triggers)
        effective_spell_speed = max(meta_value(full, 'SPELL_SPEED', 1), alt_ss)
    else:
        effective_spell_speed = meta_value(full, 'SPELL_SPEED', 1)
    speed_mult = SPELL_SPEED.get(effective_spell_speed, 1.0)
    # P45-GAP-SURPRISE: 对方回合惊喜/干扰溢价
    if effective_spell_speed >= 2 and card.ctype & TYPE_MONSTER:
        speed_mult *= 1.12  # 怪兽Quick Effect额外溢价

    tword_key = "IF"
    _tw = meta_value(full, 'TIMING_WORD', TimingWord.IF)
    if _tw == TimingWord.WHEN: tword_key = "WHEN"
    elif _tw == TimingWord.AT_THE_MOMENT_OF: tword_key = "AT_THE_MOMENT_OF"
    tword_mult = TIMING_WORD.get(tword_key, 1.0)
    # P51-FIX-2: ON_ATTACK_DECLARED + WHEN → 豁免（攻击宣言是单一事件时点，不会错过）
    if tword_key == "WHEN" and get_trigger_condition(full) == TriggerCondition.ON_ATTACK_DECLARED:
        tword_mult = 1.0
    # §2.4.0.2: ON_TARGETED + WHEN — 子类型拆分WHEN乘数
    if tword_key == "WHEN" and get_trigger_condition(full) == TriggerCondition.ON_TARGETED:
        if get_trigger_decl(full).on_targeted_sub_type in ("ATTACK_TARGET", "BOTH"):
            tword_mult = 0.95  # 攻击步骤不可跳过，miss timing概率极低
    # §2.4.1.3: AUTO_APPLY_ON_SUMMON 召唤时自动适用 → timing_word_multiplier=1.0
    if get_trigger_condition(full) == TriggerCondition.AUTO_APPLY_ON_SUMMON:
        tword_mult = 1.0
    # P30-ISSUE-4: IGNITION 起动效果 timing_word_multiplier 强制 ×1.0
    # IGNITION 类效果无触发时机词(文本不含时场合), 无miss timing风险
    if get_trigger_condition(full) in (
        TriggerCondition.IGNITION,
        TriggerCondition.IGNITION_FROM_HAND,
        TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
    ):
        tword_mult = 1.0
    # §2.6: is_mandatory必发效果触发概率=1.0, 不受timing_word惩罚
    # 选发效果触发概率=0.9默认玩家会在有利时发动, 受timing_word惩罚
    is_mandatory = bool(meta_value(full, 'MANDATORY', False))
    mandatory_mult = 1.0 if is_mandatory else 0.9
    if is_mandatory:
        tword_mult = 1.0  # 不受 timing_word 惩罚

    # P53-ARCH-9: SPECIALLY_SUMMONED_BY_OWN_RULE出场方式条件折扣×0.7
    # 通过自身SUMMON_RULE特殊召唤的怪兽, 其PASSIVE/AUTO_APPLY效果受出场方式条件约束
    from model.card import SummonOrigin
    if meta_value(full, 'SUMMON_ORIGIN_REQUIREMENT', SummonOrigin.ANY) == SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE:
        timing_mult *= 0.70  # 出场方式条件折扣

    # PASSIVE_SUBSTITUTE 特殊处理
    if get_trigger_condition(full) == TriggerCondition.PASSIVE_SUBSTITUTE:
        timing_mult = 1.0  # 代破始终适用
        speed_mult = 1.0
    # 2026-08-11 Type2 非连锁自召溢价：INHERENT_SUMMON 不入连锁，只能被"召唤无效"类
    # （神宣/神警）拦截，不能被效果无效（灰流丽/泡影/遮蒙）拦截 → 比入连锁自召更可靠
    # → 含 SS 自召原子的固有召唤效果 timing ×1.1（"非连锁自招 > 连锁自招"）。
    if (get_trigger_condition(full) == TriggerCondition.INHERENT_SUMMON
            and any(a.type and a.type.startswith("SS_") for a in atoms)):
        timing_mult *= 1.1
    # IGNITION型效果：怪兽被召唤后可立即发动，对手战破无法阻止
    igniton_vul_exemption = (
        get_trigger_condition(full) in (
            TriggerCondition.IGNITION, TriggerCondition.IGNITION_FROM_HAND,
            TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
        )
        and get_trigger_decl(full).compound_trigger is None  # 无CompoundTrigger（无需存活到特定阶段）
    )
    if igniton_vul_exemption:
        # 场上生存性维度惩罚归零
        speed_mult = max(speed_mult, 1.0)  # 不受VUL低值的speed折扣

    # P56-ARCH-2/FIX-7: TriggerSubject timing_window修正
    if get_trigger_decl(full).trigger_subject is not None:
        from probability_tables import TRIGGER_SUBJECT_TIMING_MODIFIERS
        subj_key = get_trigger_decl(full).trigger_subject.name if hasattr(get_trigger_decl(full).trigger_subject, 'name') else str(get_trigger_decl(full).trigger_subject)
        timing_mult *= TRIGGER_SUBJECT_TIMING_MODIFIERS.get(subj_key, 1.0)
    # 当触发条件是PASSIVE（或连续型PASSIVE变体）时，timing_window应受C自身VUL影响
    # C越脆弱，PASSIVE效果的有效持续时间越短
    _passive_vul_triggers = frozenset({
        TriggerCondition.PASSIVE,
        TriggerCondition.PASSIVE_CONDITIONAL_SELF_DESTROY,
        TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION,
        TriggerCondition.PASSIVE_META_GRANT,
        TriggerCondition.PENDULUM_SCALE_PASSIVE,
    })
    if get_trigger_condition(full) in _passive_vul_triggers:
        # 估算VUL因子——基于ATK粗略估算（避免循环依赖）
        atk = card.catk or 1500
        if atk >= 3000: vul_factor = 0.95
        elif atk >= 2500: vul_factor = 0.90
        elif atk >= 2000: vul_factor = 0.80
        elif atk >= 1500: vul_factor = 0.70
        else: vul_factor = 0.55
        # PASSIVE光环怪兽额外脆弱：被去除=全队失保
        for a in atoms:
            if a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                vul_factor *= 0.85  # 光环怪兽战略价值高→对手优先去除
                break
        timing_mult *= vul_factor
    # P45-GAP-DIV-5: PASSIVE区域失效场景补充
    passive_zone = meta_value(full, 'PASSIVE_ZONE', '')
    if passive_zone and passive_zone != "FIELD":
        if passive_zone == "MONSTER_ZONE":
            timing_mult *= 0.95  # 仅怪兽区→被移动到魔陷区时失效
        elif passive_zone == "SPELL_TRAP_ZONE":
            timing_mult *= 0.90  # 仅魔陷区→被移动到怪兽区时失效

    _apply_cond_timing_discount(full, atoms)  # CONDITION_CLASS 原子读（Step A 发射后禁读原文）
    self_select_discount, opponent_self_select = _compute_opponent_self_select(full, atoms)  # 原子读
    return (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,
            self_select_discount, opponent_self_select)
