"""Demand selection and generic extra-deck actions for discovery."""
from . import discover_roles as R
from . import discover_state as S
from . import layers as LY
from . import model as M


def _field_terminal_units(cid):
    m = R.card_meta(cid)
    if m.get("spell") and not (m.get("quickplay") or m.get("continuous")
                              or m.get("field_spell")):
        return 0
    seen, n = set(), 0
    for c in LY.card_caps_field(cid):
        if not (M.is_impedance(c) and c.counted):
            continue
        k = c.activation_group or (c.effect_id, c.kind)
        if k in seen:
            continue
        seen.add(k)
        n += 1
    return n


def demand_cards(deck, hand, target_units=6):
    pool = sorted(set(deck.get("main") or ()) | set(deck.get("extra") or ()))
    hs = set(hand)
    scored = []
    for cid in pool:
        u = _field_terminal_units(cid)
        if u <= 0:
            continue
        a = len(R.access_kinds(cid))
        r = R.roles(cid)
        play = 1 if r["hand_play"] else 0
        scored.append((u, a, play, 1 if cid in hs else 0, cid))
    scored.sort(key=lambda x: (-x[0], -x[1], -x[2], -x[3], x[4]))
    out, total = [], 0
    for u, a, play, inh, cid in scored:
        out.append(cid)
        total += u
        if total >= target_units:
            break
    return out


def generic_score(cid, s):
    return (R.terminal_units(cid) * 5 + len(R.access_kinds(cid)) * 2
            + (1 if cid in s["hand"] else 0))


def provider_score(providers):
    ps = set(providers)

    def fn(cid, s):
        v = (R.terminal_units(cid) * 3
             + len(R.access_kinds(cid)) * 4
             + (1 if cid in s["hand"] else 0))
        if cid in ps:
            v += 50 + R.terminal_units(cid) * 10
        return v
    return fn


def generic_extra_actions(s, score_fn, limit=3, protect=()):
    if S.field_n(s) < 2:
        return []
    protect = set(protect)
    avail = [(cid, n) for cid, n in s["field"].items()
             if n > 0 and cid not in protect]
    if sum(n for _, n in avail) < 2:
        return []
    extra = [c for c, n in s["extra"].items() if n > 0]
    extra.sort(key=lambda c: (-score_fn(c, s), c))
    out = []
    for t in extra[:limit]:
        c = S.clone(s)
        mats = sorted(avail, key=lambda kv: (score_fn(kv[0], s), kv[0]))
        used, n = [], 0
        for cid, cnt in mats:
            while cnt > 0 and n < 2:
                S.take(c["field"], cid)
                c["grave"][cid] += 1
                used.append(cid)
                cnt -= 1
                n += 1
            if n >= 2:
                break
        if n < 2:
            continue
        S.take(c["extra"], t)
        c["field"][t] += 1
        c["assumptions"].append("generic_extra_deck_materials_unmodeled")
        c["steps"].append({"type": "generic_extra_summon", "target": t,
                           "materials": used})
        out.append({"type": "generic_extra_summon", "target": t,
                    "state": c, "score": score_fn(t, s) + 1,
                    "assume": list(c["assumptions"])})
    return out
