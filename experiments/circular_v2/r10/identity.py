"""Unified card identity: codes from DB, aliases for display only."""
import sqlite3
import zipfile
from functools import lru_cache
from pathlib import Path

from ..r8 import core

# Display/experiment aliases only; never used by scoring or optimization.
ALIASES = {
    "小红": 13597785, "小蓝": 59581480, "小绿": 56651978,
    "小黄": 85976588, "小鸡": 12375297, "学弟": 97556336,
    "红阵": 24092792, "绿阵": 64491754, "鲜花": 84815190,
    "水晶翼": 50954680, "电光赛道名将": 33158448,
    "狱神影精": 10266279, "混绝狱神": 70488851,
    "绝解狱神门": 25661743, "调狱神": 5914858,
    "狱花大耀圣": 42302563, "耀圣诗": 5559570,
}
ALIAS_BY_CODE = {v: k for k, v in ALIASES.items()}


@lru_cache(maxsize=None)
def _script_names(root=None):
    engine = Path(root or "D:/software/MDPro3")
    path = engine / "Data/script.zip"
    if not path.exists():
        return frozenset()
    with zipfile.ZipFile(path) as z:
        return frozenset(z.namelist())


def script_path(code):
    return f"script/c{int(code)}.lua"


def script_present(code, root=None):
    return script_path(code) in _script_names(root)


def card_row(code, cards=None):
    cards = cards if cards is not None else core.load_cards()
    return cards.get(int(code))


def db_name(code, cards=None):
    row = card_row(code, cards)
    return row["name"] if row else None


def setcode_words(row):
    sc = int((row or {}).get("setcode", 0))
    return [int((sc >> (16 * i)) & 0xFFFF) for i in range(4)]


def has_setcode(code, value, cards=None):
    return int(value) in setcode_words(card_row(code, cards))


def alias_for(code):
    return ALIAS_BY_CODE.get(int(code))


def resolve(name, cards=None):
    """Resolve official DB name or display alias to a code; None if ambiguous."""
    if isinstance(name, int):
        return int(name)
    cards = cards if cards is not None else core.load_cards()
    aliases = [c for c, n in cards.items() if n["name"] == name]
    if len(aliases) == 1:
        return int(aliases[0])
    if name in ALIASES:
        return int(ALIASES[name])
    return None


def audit_card(code, cards=None, root=None, declared_name=None):
    cards = cards if cards is not None else core.load_cards()
    row = card_row(code, cards)
    name = row["name"] if row else None
    issues = []
    if row is None:
        issues.append("missing_in_cards_cdb")
    if not script_present(code, root):
        issues.append("missing_script")
    if declared_name is not None:
        ok = declared_name in (name, alias_for(code))
        if not ok:
            issues.append(f"declared_name_mismatch:{declared_name}")
    return {
        "code": int(code), "db_name": name,
        "alias": alias_for(code), "declared_name": declared_name,
        "type": int(row["type"]) if row else None,
        "setcode_words": setcode_words(row),
        "script": script_path(code),
        "script_present": script_present(code, root),
        "consistent": not issues, "issues": issues,
    }


def audit_declared(pairs, cards=None, root=None):
    """Audit [(declared_name, code)] pairs against DB names/aliases/scripts."""
    cards = cards if cards is not None else core.load_cards()
    out = []
    for declared, code in pairs:
        rec = audit_card(int(code), cards=cards, root=root,
                         declared_name=declared)
        resolved = resolve(declared, cards)
        if resolved is None:
            rec["issues"].append("unknown_declared_name")
            rec["consistent"] = False
        elif resolved != int(code):
            rec["issues"].append(f"name_resolves_to:{resolved}")
            rec["consistent"] = False
        out.append(rec)
    return out


def audit_codes(codes, cards=None, root=None):
    cards = cards if cards is not None else core.load_cards()
    return [audit_card(int(c), cards=cards, root=root) for c in codes]


def name_map(codes, cards=None):
    cards = cards if cards is not None else core.load_cards()
    return {int(c): db_name(c, cards) for c in codes}


def names_for_report():
    return {k: {"code": v, "db_name": db_name(v), "alias": k}
            for k, v in sorted(ALIASES.items())}


def db_lookup_by_text(text, cards=None):
    cards = cards if cards is not None else core.load_cards()
    return [{"code": int(c), "name": n["name"]} for c, n in cards.items()
            if text in n["name"]]
