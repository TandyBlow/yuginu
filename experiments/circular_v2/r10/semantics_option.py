"""Option-text classification and multi-selection extraction helpers."""
import re
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=None)
def system_strings():
    out = {}
    base = Path("D:/software/MDPro3/Data/locales")
    for lang in ("zh-CN", "en-US"):
        path = base / lang / "strings.conf"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\s*!system\s+(\d+)\s+(.+)$", line)
            if m and int(m.group(1)) not in out:
                out[int(m.group(1))] = m.group(2).strip()
    return out


def classify_option_text(text):
    t = (text or "").lower()
    if "特殊召唤" in t or "special summon" in t:
        return "special_summon"
    if "加入手卡" in t or "add to hand" in t:
        return "to_hand"
    if "盖放" in t or t.strip() == "set":
        return "set"
    if "送去墓地" in t or "send to gy" in t:
        return "send_to_grave"
    if "破坏" in t or "destroy" in t:
        return "destroy"
    if "除外" in t or "banish" in t:
        return "banish"
    if "回到手卡" in t or "return to hand" in t:
        return "to_hand"
    if "回到卡组" in t or "return to deck" in t:
        return "to_deck"
    return None


def option_map_from_lua(lua):
    ids = set()
    for m in re.finditer(r"SelectOption\s*\(([^)]*)\)", lua or ""):
        for tok in m.group(1).split(","):
            if tok.strip().isdigit():
                ids.add(int(tok.strip()))
    strings = system_strings()
    return {i: classify_option_text(strings.get(i, "")) for i in ids
            if classify_option_text(strings.get(i, ""))}


def multi_selections(lua, eff_id):
    from ..r7.semantics_lua import extract_functions
    from ..r8.effect_parse import selection_calls
    from ..r8.lua_raw import _effect_blocks, _parse_block
    if not lua:
        return None
    funcs = extract_functions(lua)
    init_key = next((k for k in funcs if k.endswith("initial_effect")), None)
    if init_key is None:
        return None
    for var, block in _effect_blocks(funcs[init_key]):
        if var != eff_id:
            continue
        pb = _parse_block(var, block, funcs)
        text = pb["role_texts"].get("operation", "") + "\n" + \
            pb["role_texts"].get("target", "")
        calls = selection_calls(text, funcs, pb.get("label"))
        selects = [c for c in calls if c["call"].startswith("Duel.Select")]
        if len(selects) >= 2:
            return {"send": selects[0], "add": selects[1]}
    return None
