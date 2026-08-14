"""_trigger_access — 读取 Effect 的 TRIGGER_<NAME> 原子（统一表示后的触发读入口）。

2026-08-11: Effect.trigger_condition 迁移为 TRIGGER_<NAME> 原子后，所有消费方经此读触发。
主枚举编码在原子类型名（单真源），payload 携带触发家族结构（TriggerDecl）。
"""

from ._enums_trigger import TriggerCondition
from ._dataclass_triggers import TriggerDecl

_PREFIX = "TRIGGER_"


def get_trigger_atom(eff):
    """返回效果的第一个 TRIGGER_* 原子；无触发原子 → None。"""
    for a in eff.atoms:
        if a.type.startswith(_PREFIX):
            return a
    return None


def get_trigger_condition(eff) -> TriggerCondition:
    """从 TRIGGER_* 原子类型反解触发条件枚举；无原子 → UNKNOWN。"""
    atom = get_trigger_atom(eff)
    if atom is None:
        return TriggerCondition.UNKNOWN
    name = atom.type[len(_PREFIX):]
    try:
        return TriggerCondition[name]
    except KeyError:
        return TriggerCondition.UNKNOWN


def get_trigger_decl(eff) -> TriggerDecl:
    """读取触发原子的 payload（触发家族结构）；无原子 → 空 TriggerDecl（空安全）。

    返回空 TriggerDecl 而非 None：消费方直接 `.trigger_subject` / `.compound_trigger` 等
    字段访问不炸；需判"是否有触发原子"用 get_trigger_atom / get_trigger_condition。
    """
    atom = get_trigger_atom(eff)
    if atom is None:
        return TriggerDecl()
    return atom.declaration_payload or TriggerDecl()


def has_trigger(eff, name: str) -> bool:
    """效果是否含指定触发原子（如 has_trigger(eff, 'ON_SPECIAL_SUMMON')）。"""
    return any(a.type == _PREFIX + name for a in eff.atoms)
