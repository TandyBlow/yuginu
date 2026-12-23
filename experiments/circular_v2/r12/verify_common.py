"""Shared constants and helpers for directed-state scenarios."""
from .verify_engine import find, no_chain


FILL = 12580477          # 雷击 (filler spell)
WITCH = 36458063         # 魔女的一击
SHENZHI = 41420027       # 神之宣告
FORCE = 31036355         # 强制转移
MOON = 14087893          # 月之书
ZHIYAN = 7672244         # 紫炎的间者
ICE = 79473793           # 青冰白夜龙
DARKLORD = 47297616      # 光与暗之龙
GUARD = 65240384         # 巨盾守卫者
TEMPLE = 29762407        # 王家的神殿



def _spec(name, **kw):
    base = {
        "name": name, "seed": 7, "self_player": 0, "lp": 8000,
        "opp_lp": 8000, "hand": [], "deck": [FILL] * 35, "extra": [],
        "mzone": [], "szone": [], "fzone": [], "grave": [],
        "opp_hand": [FILL, FILL], "opp_deck": [FILL] * 40,
        "opp_extra": [], "opp_grave": [], "opp_mzone": [], "opp_szone": [],
    }
    base.update(kw)
    return base


def _chain_take_witch(raw, st, i):
    c = find(raw, substr="c%d" % WITCH)
    if c is not None:
        st["witch"] = True
        st["witch_i"] = i
        return c
    return None


def _stop_after_witch(st, snap2, session, i):
    return bool(st.get("witch")) and not snap2.get("chain") and \
        i >= st.get("witch_i", 10 ** 9)


def _has_code(events, kind, code=None):
    return any(e.get("kind") == kind and
               (code is None or e.get("code") == code) for e in events)


def _count_code(events, kind, code):
    return sum(1 for e in events if e.get("kind") == kind and
               e.get("code") == code)
