"""Generic material-grant target rule from raw Lua/effect metadata."""
import re

from experiments.circular_v2.r251 import cards as C


def grant_target_ok(source_cid, target_cid):
    raw = C.raw_lua(source_cid) or ""
    m = re.search(r"\.effcon\s*\([^)]*\)(.*?)end", raw, re.S)
    if m:
        sc = re.findall(r"IsSetCard\(\s*(0x[0-9a-fA-F]+|\d+)", m.group(1))
        if sc:
            want = int(sc[0], 0)
            return want in C.setcodes(target_cid)
    return True


def grant_sources(cid):
    from experiments.circular_v2.r25 import cap_cache as CC
    return [c for c in CC.caps_for(int(cid))
            if str(c.effect_id or "").startswith("granted:") and
            c.kind == "negate"]
