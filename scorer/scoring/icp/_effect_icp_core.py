"""_effect_icp_core — 效果链：按原子顺序读，规则循环。

2026-08-16 用户链模型：
    effect_icp = 频率 × 条件因子 × 时机词 × 代价 × 入连锁 × 动作权重和 + 加法尾件
动作原子 = category 非 effect_meta/trigger/frequency/declaration 且有 base_value 的原子。
"""

from model.card import meta_value
from probability_tables import ATOM_BASE_VALUES

from ._effect_icp_cond import _condition_factor
from ._effect_icp_chain import (
    _freq_atom_value, _freq_default, _cost_value, _chain_mult, _timing_word_value,
)
from ._effect_icp_group import _accumulate_conditional_group_icp
from ._effect_icp_post import _accumulate_conditional_amplification_icp, _apply_effect_level_finalizers

# 非动作原子类别（元数据/触发/频率/声明）
_NON_ACTION_CATEGORIES = frozenset({'effect_meta', 'trigger', 'frequency', 'declaration'})


def calculate_effect_icp(full, atoms, card, deck=None):
    freq = 1.0
    cond = 1.0
    tword = 1.0
    cost = 1.0
    action_sum = 0.0
    global_mult = 1.0  # ADD_GLOBAL_EFFECT：全局/永续效果动作无次数限制 ×2
    has_freq = False
    for a in full:
        t = a.type
        if t == 'FREQUENCY_RESTRICTION':
            has_freq = True
            freq = _freq_atom_value(a)
        elif a.category == 'trigger':
            cond = _condition_factor(a)
        elif t == 'TIMING_WORD':
            tword = _timing_word_value(a)
        elif t == 'COSTS':
            cost = _cost_value(a)
        elif t == 'ADD_GLOBAL_EFFECT':
            global_mult = 2.0  # 完整效果：无次数限制 ×2（增殖的G 全局抽卡）
        elif t == 'MANDATORY':
            pass  # 选发/必发 ×1
        elif a.is_multiplier:
            continue
        elif a.category in _NON_ACTION_CATEGORIES:
            continue  # 其余元数据原子（SPELL_SPEED/ACTIVATION_SOURCE/...）不参与
        else:
            base = a.base_value
            if base == 0.0 and t in ATOM_BASE_VALUES:
                base = ATOM_BASE_VALUES[t]
            if base != 0.0:
                action_sum += base
    if not has_freq:
        freq = _freq_default(full)
    chain = _chain_mult(full)
    total = freq * cond * tword * cost * chain * (action_sum * global_mult)
    # 条件组/放大（加法项，乘数用新链值）
    mults = (freq, 1.0, 1.0, tword, 1.0, 1.0, 0)
    if meta_value(full, 'CONDITIONAL_GROUPS', None):
        total += _accumulate_conditional_group_icp(full, card, mults)
    total += _accumulate_conditional_amplification_icp(full, card, mults[:5])
    return _apply_effect_level_finalizers(full, atoms, card, total)
