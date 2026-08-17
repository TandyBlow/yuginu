"""_effect_atoms — self_lock, atom extraction, targets_how propagation, cost extraction"""
import re
from typing import Optional
from model.card import Card, EffectMeta, TriggerCondition, TargetType
T = TriggerCondition
from parser.atom_extractor import extract_atoms
from parser.lock_extractor import extract_locks
from parser.cost_extractor import extract_costs
from parser.trigger_detector import (
    build_compound_trigger, build_alternative_trigger,
)

def _extract_effect_atoms(eff: EffectMeta, card: Card, text: str, eid: int) -> None:
    """Extract atoms, self_lock, costs, and propagate targets_how to atoms."""

    eff.self_lock = extract_locks(text)

    eff._compound_trigger = build_compound_trigger(text, eff)

    eff._alternative_trigger = build_alternative_trigger(text, card)

    # P??-FIX: 使用effect_text（去除了cost部分）而非原始text进行原子提取，
    # 避免cost动词（如"丢弃"）在原子提取中被误匹配为效果原子
    # 传入condition_text供隐式来源推断（如"以...墓地...为对象才能发动。那只怪兽特殊召唤"）
    eff.atoms = extract_atoms(eff.effect_text if eff.effect_text else text, card,
                              condition_text=eff.condition_text, trigger_condition=eff._trigger_condition)

    # P??-FIX: 从 optional_effect_text（"那之后，可以"拆分出的后半段）中提取原子
    if eff.optional_effect_text:
        opt_atoms = extract_atoms(eff.optional_effect_text, card, trigger_condition=eff._trigger_condition)
        eff.atoms.extend(opt_atoms)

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
    if eff._trigger_condition in _battle_triggers and re.search(r'那只怪兽', text):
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

    # COST_REVEAL_WITH_ATTRIBUTE: 观看手卡怪兽的发动前置常落在 condition_text
    #（蛟龙①"把手卡给人观看的场合"类，无「才能发动」边界）→ 补充检测。
    if eff.condition_text and not any(c.type == 'COST_REVEAL_WITH_ATTRIBUTE' for c in eff.costs):
        _rev = [c for c in extract_costs(eff.condition_text) if c.type == 'COST_REVEAL_WITH_ATTRIBUTE']
        if _rev:
            eff.costs = list(eff.costs) + _rev
