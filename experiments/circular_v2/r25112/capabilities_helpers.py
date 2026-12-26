"""Predicate helpers for terminal capability evaluation (R25.11.2)."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112.constants import EXTRA_BASE

LINK_IDS = (2463794, 49867899)
REQ = 2463794
SEQ = 49867899


def _feat(pool, cid):
    return pool.feat(int(cid))


def _is_light_fiend(pool, cid):
    f = _feat(pool, cid)
    return bool(f.get("is_monster")) and f.get("race") == 8 and \
        f.get("attr") == 16


def _is_link(pool, cid):
    return bool(int(_feat(pool, cid).get("type") or 0) & C.TYPE_LINK)


def _link_rating(pool, cid):
    return int(_feat(pool, cid).get("level") or 0)


def _equips(st):
    return [e for e in ((st.get("flags") or {}).get("equips") or [])
            if e.get("equip") is not None and e.get("target") is not None]


def _link_sum_on(pool, st, target):
    tot = 0
    for e in _equips(st):
        if int(e["target"]) != int(target):
            continue
        ec = int(e["equip"])
        if _is_link(pool, ec):
            tot += max(0, _link_rating(pool, ec))
    return tot


def _steps(st):
    return st.get("steps") or []


def _step_cards(st, key):
    out = []
    for s in _steps(st):
        for c in s.get(key) or ():
            if c is not None:
                out.append(int(c))
    return out


def _step_values(st, key):
    return [int(s[key]) for s in _steps(st)
            if s.get(key) is not None]


def _used_effect(st, cid, eid):
    for s in _steps(st):
        if s.get("op") in ("activate", "trigger") and \
                int(s.get("card") or 0) == int(cid) and \
                s.get("effect") == eid:
            return True
    return False


def _used_normal(st):
    return bool(st.get("normal_used")) or any(
        s.get("op") == "normal_summon" for s in _steps(st))


def _extra_component_cost(st):
    """Component card spent only as another card's discard/hand cost."""
    comp = set(K.COMPONENTS)
    for s in _steps(st):
        own = int(s.get("card") or 0)
        for c in s.get("discard") or ():
            if c is not None and int(c) in comp and int(c) != own:
                return True
        for c in s.get("costs") or ():
            if c.get("self"):
                continue
            cid = c.get("cid")
            z = str(c.get("zone") or "").upper()
            if cid is not None and int(cid) in comp and \
                    int(cid) != own and z in ("HAND", ""):
                return True
    return False


def _hand_comp_left(st):
    return any(int(st["hand"].get(c, 0)) > 0 for c in K.COMPONENTS)


def _grave_light_fiends(pool, st):
    n = 0
    for cid, k in st["grave"].items():
        if int(k) > 0 and _is_light_fiend(pool, cid):
            n += int(k)
    return n


def _grave_usable(pool, st):
    g = {int(k): int(v) for k, v in st["grave"].items() if int(v) > 0}
    if REQ in g or SEQ in g:
        return True
    if 28803166 in g and (REQ in g or SEQ in g):
        return True
    if 60764609 in g and _grave_light_fiends(pool, st) >= 2:
        return True
    return False


def _has_zone_action(pool, st, opts=None):
    """Own-turn action from non-hand zones only (provenance-free cap)."""
    inert = set(int(x) for x in ((opts or {}).get("inert_cids") or ()))
    up = {"field": "MZONE", "grave": "GRAVE",
          "banished": "REMOVED", "szone": "SZONE"}
    from experiments.circular_v2.r25102 import capabilities as CAP
    for zn, code in up.items():
        for cid, n in st[zn].items():
            if int(n) <= 0 or int(cid) in inert:
                continue
            for e in CAP.static_card_caps(pool, int(cid)):
                if code not in e.get("zones") or e.get("tkind") or \
                        e.get("external"):
                    continue
                hk = e.get("hopt")
                if hk and int(st["hopt"].get(hk.split(":", 1)[1], 0)) >= 1:
                    continue
                return True
    return False



