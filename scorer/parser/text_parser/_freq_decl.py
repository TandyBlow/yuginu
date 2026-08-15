"""_freq_decl — 频率/互斥组声明 → FREQUENCY_RESTRICTION 乘数原子 + TRIGGER 原子同步。

atomize_effect 调用：对分段后的效果列表，按频率声明优先级（选择性 > 构造期槽）与互斥组
身份（CHOOSE_ONE 负key / SHARED_OPT 正key），逐效果追加 FREQUENCY_RESTRICTION 乘数原子、
TRIGGER_<NAME> 触发原子，并应用 activation_source 覆盖。纯函数：返回新 EffectMeta 列表。
"""

import re
from dataclasses import replace as _dataclass_replace
from typing import Dict

from model.card import (
    ActivationSource, AtomEffect, EffectMeta, FrequencyRestriction, TriggerCondition,
)
from probability_tables import FREQUENCY

from ._head_atom import _build_trigger_atom, _replace_effect
from ._target_selection import apply_target_selection
from ._trigger_heuristics import apply_trigger_heuristics

# Step A: RESOURCE_BOUNDED/代破 "最多N次" 提取（与 _frequency.py 旧正则/拼接一致）
_MAX_USES_PAT = re.compile(r'最多[まで]?(\d+)')


def _extract_max_uses(eff: EffectMeta, floor: int) -> int:
    """从 effect_text+condition_text 提取最大使用次数；无命中 → 默认2。"""
    m = _MAX_USES_PAT.search(eff.effect_text + eff.condition_text)
    return max(int(m.group(1)), floor) if m else 2


def finalize_effect_atoms(
    effects: list[EffectMeta],
    _sel_freq: Dict[int, FrequencyRestriction],
    _sel_shared: Dict[int, int],
    activation_source: ActivationSource | None = None,
) -> list[EffectMeta]:
    # 频率声明 → FREQUENCY_RESTRICTION 乘数原子。
    # 优先级：选择性声明（_sel_freq，覆盖 _segment_text 构造期槽值）> _segment_text 内
    # _effect_props 逐效果 frequency() / _choose_one 强制 CHOOSE_ONE（eff._freq_decl 槽）。
    # 互斥组：_shared_opt_group_id 同时承担 CHOOSE_ONE(负key，构造期槽) 与 SHARED_OPT
    # (正key，_sel_shared) 两种检测模式的组身份，任一命中 → shared_effect_ids 写入原子。
    # None / NO_RESTRICTION 不建原子（= ×2.0 默认乘数，由 _aggregate_frequency 兜底）。
    freq_decls: Dict[int, FrequencyRestriction] = {}
    shared_groups: Dict[int, int] = {}
    for eff in effects:
        sel_freq = _sel_freq.get(eff.id)
        if sel_freq is not None:
            freq_decls[eff.id] = sel_freq
            if sel_freq == FrequencyRestriction.SHARED_OPT and eff.id in _sel_shared:
                shared_groups[eff.id] = _sel_shared[eff.id]
        elif eff._freq_decl is not None:
            freq_decls[eff.id] = eff._freq_decl
        if eff._shared_opt_group_id is not None:
            # 构造期槽（choose_one 负 key）仅在无选择性 SHARED_OPT 组时生效
            shared_groups.setdefault(eff.id, eff._shared_opt_group_id)
    _me_groups: Dict[int, list[int]] = {}
    for eid, gid in shared_groups.items():
        _me_groups.setdefault(gid, []).append(eid)

    new_effects = []
    for eff in effects:
        apply_trigger_heuristics(eff)  # Step A: TriggerDecl 文本启发式字段（finalize 前置）
        apply_target_selection(eff)  # Step A: 对方自选 → target_selection 字段（finalize 前置）
        _freq = freq_decls.get(eff.id)
        if _freq is not None and _freq != FrequencyRestriction.NO_RESTRICTION:
            shared_ids: list[int] = []
            gid = shared_groups.get(eff.id)
            if gid is not None:
                shared_ids = sorted(_me_groups.get(gid, []))
            # Step A: RESOURCE_BOUNDED 的 max_uses 提取进频率原子字段（禁读原文）
            _mu = _extract_max_uses(eff, 2) if _freq == FrequencyRestriction.RESOURCE_BOUNDED else 0
            eff = _replace_effect(eff, atoms=eff.atoms + [AtomEffect(
                type="FREQUENCY_RESTRICTION",
                base_value=FREQUENCY.get(_freq.name, 2.0),
                declaration_payload=_freq,
                is_multiplier=True,
                category="frequency",
                shared_effect_ids=shared_ids,
                max_uses=_mu,
            )])
        # Step A: PASSIVE_SUBSTITUTE 代破的 max_uses 附到 DESTROY_SUBSTITUTE 原子（floor=1）
        if eff._trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE:
            _mu = _extract_max_uses(eff, 1)
            if any(a.type.startswith("DESTROY_SUBSTITUTE") for a in eff.atoms):
                _new_atoms = [_dataclass_replace(a, max_uses=_mu)
                              if a.type.startswith("DESTROY_SUBSTITUTE") else a
                              for a in eff.atoms]
                eff = _replace_effect(eff, atoms=_new_atoms)
        # 触发声明 → TRIGGER_<NAME> 原子同步（UNKNOWN 不建原子 = 无触发机制，
        # get_trigger_condition 无原子时返回 UNKNOWN 兜底）
        if eff._trigger_condition is not None and eff._trigger_condition != TriggerCondition.UNKNOWN:
            eff = _replace_effect(eff, atoms=eff.atoms + [_build_trigger_atom(eff)])
        if activation_source is not None:
            eff = _replace_effect(eff, activation_source=activation_source)
        new_effects.append(eff)
    return new_effects
