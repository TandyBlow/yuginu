"""_trigger_access — 读取 Effect 的 TRIGGER_<NAME> 原子（统一表示后的触发读入口）。

2026-08-11: Effect.trigger_condition 迁移为 TRIGGER_<NAME> 原子后，所有消费方经此读触发。
主枚举编码在原子类型名（单真源），payload 携带触发家族结构（TriggerDecl）。
"""

from ._enums_trigger import TriggerCondition
from ._dataclass_triggers import TriggerDecl

_PREFIX = "TRIGGER_"


def get_trigger_atom(eff):
    """返回效果的第一个 TRIGGER_* 原子；输入 EffectMeta（.atoms）或原子列表；无 → None。"""
    atoms = eff.atoms if hasattr(eff, 'atoms') else eff
    for a in atoms:
        if a.type.startswith(_PREFIX):
            return a
    return None


def get_trigger_condition(eff_or_meta) -> TriggerCondition:
    """反解触发条件枚举；输入 EffectMeta 直读 meta.trigger_condition，输入原子列表从 TRIGGER_* 反解；无 → UNKNOWN。"""
    tc = getattr(eff_or_meta, 'trigger_condition', None)
    if tc is not None:
        return tc
    atom = get_trigger_atom(eff_or_meta)
    if atom is None:
        return TriggerCondition.UNKNOWN
    name = atom.type[len(_PREFIX):]
    try:
        return TriggerCondition[name]
    except KeyError:
        return TriggerCondition.UNKNOWN


def get_trigger_decl(eff_or_meta) -> TriggerDecl:
    """读取触发家族结构；输入 EffectMeta 直读 meta.trigger_decl，输入原子列表读 TRIGGER payload。

    返回空 TriggerDecl 而非 None：消费方直接 `.trigger_subject` / `.compound_trigger` 等
    字段访问不炸；需判"是否有触发原子"用 get_trigger_atom / get_trigger_condition。
    """
    td = getattr(eff_or_meta, 'trigger_decl', None)
    if td is not None:
        return td
    atom = get_trigger_atom(eff_or_meta)
    if atom is None:
        return TriggerDecl()
    return atom.declaration_payload or TriggerDecl()


def has_trigger(eff_or_meta, name: str) -> bool:
    """是否含指定触发；EffectMeta 比对 trigger_condition，原子列表查 TRIGGER_* 原子。"""
    tc = getattr(eff_or_meta, 'trigger_condition', None)
    if tc is not None:
        try:
            return tc == TriggerCondition[name]
        except KeyError:
            return False
    atoms = eff_or_meta.atoms if hasattr(eff_or_meta, 'atoms') else eff_or_meta
    return any(a.type == _PREFIX + name for a in atoms)
