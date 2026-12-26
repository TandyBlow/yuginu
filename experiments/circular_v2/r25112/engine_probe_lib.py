"""Shared real-engine probe helpers bound to R25.11.2 card identities."""
import json

from experiments.circular_v2.r2510 import engine_bind as EB
from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r255.engine_verify import _zones
from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import route_lib as RL
from experiments.circular_v2.r25112 import runtime as RT

CAESAR = 79559912
DESIRAE = 82135803
REX = 11464648
SEQ = 49867899
REQ = 2463794
LACRIMA_F = 46640168
LURRIE = 97651498
ENGRAVER = 60764609
TRACT = 98567237
LACRIMA = 28803166
REBORN = 83764718
MST = 5318639
DARK_HOLE = 53129443
VEILER = 97268402
ASH = 14558127
MAXXC = 23434538
CHAI = 89631139


def load_evidence(mode, hvec, cap, variant="loose", tag="main", filler="A"):
    p = RL.hand_file(mode, tuple(hvec), tag, filler)
    d = json.loads(p.read_text(encoding="utf-8"))
    r = ((d.get("evidence") or {}).get(variant) or {}).get(cap)
    if r is None:
        raise KeyError("%s %s %s %s" % (mode, hvec, variant, cap))
    return r


def source_deck(hvec, variant="loose", filler="A"):
    pool = RT.get_pool()
    fill = RT.fillers(pool, filler)
    return RT.build_deck(pool, (3, 3, 3, 3), fill,
                         extra_variant=("base" if variant == "base" else "loose"))


def make_driver(deck, hand, opp_hand=(), opp_mzone=(), opp_szone=(),
                seed=7, opp_deck=(CHAI,), mzone=(), szone=(), grave=()):
    EB._patch_choose()
    sp = EE.make_controlled_spec(
        deck, list(hand), mzone=list(mzone), szone=list(szone),
        grave=list(grave),
        opp_hand=list(opp_hand), opp_mzone=list(opp_mzone),
        opp_szone=list(opp_szone), opp_deck=[CHAI] * 30,
        opp_extra=[], seed=seed)
    sp["turn_limit"] = 20
    root = EE.root_path()
    corpus = EE.make_overlay_corpus(root=root)
    return EE.Driver(sp, root, corpus), corpus


def labels(raw):
    return [str(c.get("label", "")) for c in raw or ()]


def find(raw, needle, prefixes=("",)):
    for pref in prefixes:
        for c in raw or ():
            lab = str(c.get("label", ""))
            if lab.startswith(pref) and needle in lab:
                return c
    return None


def pass_choice(raw):
    for pref in ("no_chain", "no:", "cancel", "finish", "no", "to_ep"):
        for c in raw or ():
            if str(c.get("label", "")).startswith(pref):
                return c
    return raw[0] if raw else None


def zone_snap(d, pl="0"):
    z = (_zones(d).get(pl) or {})
    return {"hand": z.get("hand"), "mzone": z.get("mzone"),
            "szone": z.get("szone"), "grave": z.get("grave"),
            "removed": z.get("removed")}


def card_list(d, pl="0", zone="mzone"):
    snap = d.session.snapshot2()
    out = []
    for x in snap["zones"][str(pl)][zone]:
        out.append({"code": x.get("code"), "disabled": x.get("disabled"),
                    "overlays": [o.get("code") for o in
                                 x.get("overlays") or []],
                    "position": x.get("position")})
    return out


def lp(d, pl="0"):
    snap = d.session.snapshot2()
    try:
        return int(snap["players"][str(pl)]["lp"])
    except Exception:
        return snap.get("players", {}).get(str(pl), {}).get("lp")


def events_since(d, start):
    out = []
    for e in d.session.events[start:]:
        out.append({k: e.get(k) for k in
                    ("kind", "code", "desc_code", "controller", "value")})
    return out


def replay_route(d, route, max_prompts=300):
    from experiments.circular_v2.r25111 import probe_engine_lib as PEL
    return PEL._replay_to_end(d, route, max_prompts=max_prompts)


def hand_with_component(comp_cid, extras, filler="A"):
    pool = RT.get_pool()
    fill = RT.fillers(pool, filler)
    h = [int(comp_cid)] + [int(x) for x in extras]
    while len(h) < K.HAND_SIZE:
        h.append(int(fill[(len(h) + 3) % len(fill)]))
    return h[:K.HAND_SIZE]


def close(d, corpus):
    try:
        d.close()
        corpus.close()
    except Exception:
        pass


def write_probe(name, doc):
    P.ensure()
    P.write_json(name, doc)
    return doc
