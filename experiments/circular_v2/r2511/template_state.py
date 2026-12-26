"""Template-constant terminal profile evaluation (R25.11).

Model convention: initial-hand cards not consumed by a route are retained
resources (hand_remaining) but are not treated as capability sources in the
template profile.  The profile state therefore contains only the route's
final zones plus the cards the route itself added to hand (hand_add).
The retained resource count is added analytically.
"""
from collections import Counter

from experiments.circular_v2.r2510 import state as ST

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import profile as PR

_CTX = {}
_CACHE = {}


def context(pool):
    if "ctx" not in _CTX:
        fillers = DK.neutral_fillers(pool, 80)
        deck = DK.build_component_deck(
            pool, counts={c: 3 for c in K.COMPONENTS},
            extra=list(K.EXTRA_FIXED), size=40, fillers=fillers)
        _CTX["ctx"] = {
            "fillers": [int(c) for c in fillers],
            "deck_fill": sorted(set(int(c) for c in deck["fillers"])),
            "deck": deck,
        }
    return _CTX["ctx"]


def retained_count(template):
    return K.HAND_SIZE - sum(template["hand_req"]) - int(
        template.get("filler_req") or 0)


def build_state(template, hand_override=None, hand_extra=None):
    zones = {"field": Counter(), "grave": Counter(), "banished": Counter(),
             "szone": Counter(), "hand": Counter()}
    for z, m in (template.get("zones") or {}).items():
        zones[z] = Counter({int(k): int(v) for k, v in m.items()})
    if hand_override is not None:
        for cid, n in (hand_override or {}).items():
            zones["hand"][int(cid)] += int(n)
    else:
        for k, v in (template.get("hand_add") or {}).items():
            zones["hand"][int(k)] += int(v)
    for cid, n in (hand_extra or {}).items():
        zones["hand"][int(cid)] += int(n)
    st = ST.new_state()
    st["turn"] = 1
    st["phase"] = "MAIN1"
    st["pending"] = []
    for z in zones:
        st[z] = zones[z]
    st["normal_used"] = bool(template.get("normal_used"))
    for k, v in (template.get("hopt") or {}).items():
        st["hopt"][str(k)] = int(v)
    for k, v in (template.get("sp_used") or {}).items():
        st["sp_used"][int(k)] = int(v)
    for lk in template.get("locks") or ():
        st["locks"].append(dict(lk) if isinstance(lk, dict)
                           else {"kind": str(lk), "source": None})
    for k, v in (template.get("deck_req") or {}).items():
        st["deck_req"][int(k)] = int(v)
    for k, v in (template.get("extra_req") or {}).items():
        st["extra_req"][int(k)] = int(v)
    st["flags"]["snapshot"] = True
    if template.get("equips"):
        st["flags"]["equips"] = [dict(e) for e in template["equips"]]
    if template.get("xyz_mats"):
        st["flags"]["xyz_mats"] = {
            str(k): [int(x) for x in v]
            for k, v in template["xyz_mats"].items()}
    return st


def make_opts(pool, template, mode, presence):
    ctx = context(pool)
    fillers = ctx["fillers"]
    deck = ctx["deck"]
    o = HP.hand_opts(deck, [], **{
        "inert_cids": sorted(set(fillers)),
        "inert_mode": mode,
        "forbid_deck_cids": ctx["deck_fill"],
        "forbid_extra_cids": ctx["deck_fill"],
        "extra_pool": sorted(set(int(c) for c in K.EXTRA_FIXED)),
        "allow_extra": True})
    dav = Counter({int(k): int(v) for k, v in
                   (template.get("deck_req") or {}).items()})
    for i, cid in enumerate(K.COMPONENTS):
        if presence & (1 << i):
            dav[int(cid)] += 1
    o["deck_avail"] = dav
    o["extra_avail"] = Counter({int(c): int(v) for c, v in
                                 Counter(K.EXTRA_FIXED).items()})
    return o


def _cache_key(template, mode, presence):
    return (
        tuple(sorted((z, tuple(sorted((int(k), int(v)) for k, v in m.items())))
                     for z, m in (template.get("zones") or {}).items())),
        tuple(sorted((int(k), int(v)) for k, v in
                     (template.get("hand_add") or {}).items())),
        tuple(sorted((str(k), int(v)) for k, v in
                     (template.get("hopt") or {}).items())),
        tuple(sorted((int(k), int(v)) for k, v in
                     (template.get("sp_used") or {}).items())),
        repr(template.get("equips") or []),
        repr(sorted((template.get("xyz_mats") or {}).items())),
        bool(template.get("normal_used")),
        repr(template.get("locks") or []),
        tuple(sorted((str(k), int(v)) for k, v in
                     (template.get("extra_req") or {}).items())),
        mode, int(presence))


def eval_template(pool, template, mode="strict", presence=127, cache=None):
    cache = _CACHE if cache is None else cache
    key = _cache_key(template, mode, presence)
    if key in cache:
        base = cache[key]
    else:
        st = build_state(template)
        o = make_opts(pool, template, mode, presence)
        base = PR.profile_features(pool, st, o)
        cache[key] = base
    feat = dict(base)
    feat["hand_remaining"] = int(feat.get("hand_remaining", 0)) + \
        retained_count(template)
    return feat
