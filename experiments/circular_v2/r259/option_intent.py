"""Resolve SELECT_OPTION string ids to text for explicit branch intent."""
from functools import lru_cache

INTENT_WORDS = {
    "revive": ("特殊召唤",),
    "to_hand": ("加入手卡", "加入手牌", "回到手卡", "回到手牌", "加入手札"),
    "to_deck": ("回到卡组", "回到牌组"),
    "to_grave": ("送去墓地", "送进墓地"),
    "banish": ("除外",),
    "destroy": ("破坏",),
}


@lru_cache(maxsize=1)
def _strings():
    from experiments.circular_v2.r6.core import root_path
    out = {}
    p = root_path() / "strings.conf"
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or not s.startswith("!"):
            continue
        parts = s.split(None, 2)
        if len(parts) < 3 or not parts[1].isdigit():
            continue
        out[int(parts[1])] = parts[2]
    return out


def pick_option(raw, intent):
    words = INTENT_WORDS.get(str(intent or ""))
    if not words:
        return None
    texts = _strings()
    for c in raw or ():
        lab = c.get("label") or ""
        if not lab.startswith("option:"):
            continue
        sid = lab.split(":", 1)[1]
        if not sid.isdigit():
            continue
        t = texts.get(int(sid), "")
        if any(w in t for w in words):
            return c
    return None
