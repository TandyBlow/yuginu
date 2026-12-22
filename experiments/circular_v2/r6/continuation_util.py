"""Shared helpers for driving controlled duels past turn boundaries."""
from ..r5 import specs

PASS_PREF = ("no_chain", "no:", "cancel", "finish", "no", "to_ep", "to_bp")


def _pref_choice(raw):
    for pref in PASS_PREF:
        for c in raw:
            if c["label"] == pref or c["label"].startswith(pref + ":"):
                return c
    return None


def _find_code_choice(raw, codes, prefixes=None):
    order = list(prefixes or (None,))
    for want in order:
        for c in raw:
            label = c["label"]
            pref = label.split(":", 1)[0]
            if want is not None and pref != want:
                continue
            if any(f"c{g}" in label for g in codes) or any(
                    x["code"] in codes for x in c.get("cards", ())
                    if isinstance(x, dict) and "code" in x):
                return c
    return None


def _end_choice(p, raw):
    labs = [c["label"] for c in raw]
    if p["name"] == "SELECT_IDLECMD":
        for pref in ("to_ep", "to_bp"):
            if pref in labs:
                return next(c for c in raw if c["label"] == pref)
    pref = _pref_choice(raw)
    return pref or raw[0]


def make_controlled_spec(deck, hand, mzone=(), szone=(), grave=(), extra=None,
                         opp_hand=(), opp_mzone=(), opp_szone=(), opp_deck=None,
                         opp_extra=(), seed=7, name="r6_fulfill"):
    main = list(deck["main"])
    for c in list(hand) + list(grave):
        if c in main:
            main.remove(c)
    ex = list(deck["extra"] if extra is None else extra)
    for e in list(mzone) + list(szone):
        code = e["code"] if isinstance(e, dict) else e
        if code in ex:
            ex.remove(code)
        elif code in main:
            main.remove(code)
    od = list(opp_deck if opp_deck is not None else [89631139] * 40)
    for c in list(opp_hand):
        if c in od:
            od.remove(c)
    sp = specs.make_spec(list(hand), main, ex,
                         opp_deck={"main": od, "extra": [], "side": []},
                         seed=seed, opp_hand=list(opp_hand),
                         opp_seed=seed + 33, name=name)
    sp["mzone"] = [dict(e) if isinstance(e, dict) else
                   {"code": e, "position": 0x01, "sequence": i}
                   for i, e in enumerate(mzone)]
    sp["szone"] = [dict(e) if isinstance(e, dict) else
                   {"code": e, "position": 0x0A, "sequence": i}
                   for i, e in enumerate(szone)]
    sp["grave"] = list(grave)
    sp["opp_mzone"] = [dict(e) for e in opp_mzone]
    sp["opp_szone"] = [dict(e) for e in opp_szone]
    sp["opp_extra"] = list(opp_extra)
    return sp
