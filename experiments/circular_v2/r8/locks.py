"""Generic extraction and evaluation of EFFECT_CANNOT_SPECIAL_SUMMON locks."""
import re

from .effect_common import dotted_names, resolve_func
from .filters import ATTR_BITS, RACE_BITS, TYPE_BITS, _bits

LOCK_TOKEN = "EFFECT_CANNOT_SPECIAL_SUMMON"


def _blocks(text):
    out, pos = [], 0
    text = text or ""
    while True:
        i = text.find(LOCK_TOKEN, pos)
        if i < 0:
            break
        start = text.rfind("Effect.CreateEffect", 0, i)
        end = text.find("RegisterEffect", i)
        if start < 0 or end < 0:
            pos = i + len(LOCK_TOKEN)
            continue
        end = text.find("\n", end)
        out.append(text[start:end if end >= 0 else len(text)])
        pos = end if end >= 0 else len(text)
    return out


def _resolve_target(block, funcs):
    m = re.search(r"SetTarget\(([^\n]*(?:\([^)]*\)[^\n]*)*)\)", block)
    if not m:
        return block
    arg = m.group(1)
    parts = [arg]
    for name in dotted_names(arg):
        t = resolve_func(name, funcs)
        if t:
            parts.append(t)
    return "\n".join(parts)


def parse_lock_block(block, funcs):
    """Return a normalized lock or None if the predicate is unrecognised."""
    text = _resolve_target(block, funcs)
    norm = re.sub(r"\s+", "", text)
    lock = {"token": LOCK_TOKEN, "unknown": False, "raw": block[:300]}
    extra_only = "c:IsLocation(LOCATION_EXTRA)" in norm or \
        "IsLocation(LOCATION_EXTRA)" in norm
    # not Race -> only that race may be special summoned
    race_neg = re.search(r"notc:IsRace\(([^)]*)\)", norm)
    type_neg = re.search(r"notc:IsType\(([^)]*)\)", norm)
    attr_neg = re.search(r"notc:IsAttribute\(([^)]*)\)", norm)
    code_eq = re.search(r"c:IsCode\((\d+)\)", norm)
    if race_neg:
        bits, _ = _bits(race_neg.group(1), RACE_BITS)
        if bits:
            lock["required_race"] = bits
            lock["extra_only"] = extra_only
    if type_neg:
        bits, _ = _bits(type_neg.group(1), TYPE_BITS)
        if bits:
            lock["required_type"] = bits
            lock["extra_only"] = extra_only
    if attr_neg:
        bits, _ = _bits(attr_neg.group(1), ATTR_BITS)
        if bits:
            lock["required_attribute"] = bits
            lock["extra_only"] = extra_only
    if code_eq and "sumtype" in norm:
        lock["required_code"] = int(code_eq.group(1))
        lock["summon_type_restricted"] = True
    if not any(k in lock for k in ("required_race", "required_type",
                                   "required_attribute", "required_code")):
        lock["unknown"] = True
    lock["duration"] = "turn" if "RESET_PHASE+PHASE_END" in block else "permanent"
    return lock


def extract_locks(lua_text, funcs, initial_text=None):
    """Split locks into static card locks and effect-resolution locks."""
    static, unknown = [], []
    init = initial_text if initial_text is not None else lua_text
    for block in _blocks(init):
        lock = parse_lock_block(block, funcs)
        if lock is None:
            continue
        lock["scope"] = "static_field"
        if lock.get("unknown"):
            unknown.append(lock)
        else:
            static.append(lock)
    return {"static": static, "unknown": unknown,
            "all": _dedupe(static + unknown)}


def lock_from_effect_text(op_text, funcs):
    out = []
    for block in _blocks(op_text):
        lock = parse_lock_block(block, funcs)
        if lock is None:
            continue
        lock["scope"] = "after_resolve"
        out.append(lock)
    return _dedupe(out)


def _key(lock):
    return tuple(sorted((k, str(v)) for k, v in lock.items()
                        if k not in ("raw",)))


def _dedupe(items):
    seen, out = set(), []
    for x in items:
        k = _key(x)
        if k in seen:
            continue
        seen.add(k)
        out.append(x)
    return out


def lock_allows(lock, db):
    """True when this lock permits special summoning the candidate card."""
    db = db or {}
    typ = int(db.get("type", 0))
    extra_types = 0x40 | 0x2000 | 0x800000 | 0x4000000
    if lock.get("extra_only") and not (typ & extra_types):
        return True
    if lock.get("required_race"):
        if int(db.get("race", 0)) & int(lock["required_race"]) == 0:
            return False
    if lock.get("required_type"):
        if int(typ) & int(lock["required_type"]) == 0:
            return False
    if lock.get("required_attribute"):
        if int(db.get("attribute", 0)) & int(lock["required_attribute"]) == 0:
            return False
    if lock.get("required_code") is not None:
        if int(db.get("id", 0)) != int(lock["required_code"]):
            return False
    return True
