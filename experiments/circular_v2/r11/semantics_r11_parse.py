"""Text/Lua parse helpers for R11 semantic enrichment."""
import re

from ..r7.semantics_lua import extract_functions
from ..r8 import lua_raw

_ORIG_FILTER = None


def bind_orig(fn):
    global _ORIG_FILTER
    _ORIG_FILTER = fn


def analyze_filter_text_r11(text):
    out = _ORIG_FILTER(text)
    cards = sorted({int(tok, 0) for m in re.finditer(
        r"IsSetCard\(([^)]*)\)", text or "")
        for tok in re.findall(r"0x[0-9a-fA-F]+|\d+", m.group(1))})
    if cards:
        merged = set(out.get("setcards") or ())
        merged.update(cards)
        out["setcards"] = sorted(merged)
    if "IsFaceupEx" in (text or ""):
        out["is_faceup"] = True
    return out


def _blocks(source, cid):
    lua = source.raw_lua(cid) if source is not None else ""
    if not lua:
        return None, {}
    funcs = extract_functions(lua)
    init_key = next((k for k in funcs if k.endswith("initial_effect")), None)
    if init_key is None:
        return None, funcs
    out = {}
    for var, block in lua_raw._effect_blocks(funcs[init_key]):
        out[var] = lua_raw._parse_block(var, block, funcs)
    return out, funcs


def _option_choice(pb, funcs):
    """Map SelectFromOptions order to op labels using spop GetLabel branches."""
    target = pb["role_texts"].get("target", "")
    op = pb["role_texts"].get("operation", "")
    m = re.search(r"SelectFromOptions\s*\((.*)\)", target, re.S)
    if not m:
        return None
    groups = re.findall(r"\{([^{}]*)\}", m.group(1))
    if len(groups) < 2:
        return None
    values = []
    for g in groups:
        toks = [t.strip() for t in g.split(",")]
        vals = [int(t) for t in toks if t.isdigit()]
        values.append(vals[-1] if vals else None)
    ss_val = None
    for vm in re.finditer(r"GetLabel\(\)\s*==\s*(\d+)", op):
        v = int(vm.group(1))
        tail = op[vm.end():]
        nxt = re.search(r"GetLabel\(\)\s*==", tail)
        seg = tail[:nxt.start()] if nxt else tail
        if "SpecialSummon" in seg:
            ss_val = v
            break
    out = {"special_summon": 0, "destroy": 1}
    if ss_val is not None and ss_val in values:
        out["special_summon"] = values.index(ss_val)
        out["destroy"] = 1 - out["special_summon"]
    return out


