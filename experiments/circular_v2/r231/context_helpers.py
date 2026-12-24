"""Context construction helpers for R23.1 states."""
from experiments.circular_v2.r23 import effect_parse as EP
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import state as ST

FILLER_CID = -1
VIRTUAL_BODY_CID = -2


def filler_ident():
    flags = {k: False for k in (
        "monster", "spell", "trap", "normal", "effect", "fusion", "synchro",
        "tuner", "xyz", "link", "pendulum", "extra_deck", "vanilla")}
    return {
        "code": 0, "name": "虚拟填充卡", "desc": "", "name_key": "__filler__",
        "flags": flags, "type": 0, "race": 0, "attr": 0, "race_id": 0,
        "attr_id": 0, "level": 0, "rank": 0, "link": 0, "atk": 0, "def": 0,
        "atk_raw": 0, "def_raw": 0, "setcode": 0, "archetypes": [],
        "archetype_ids": [], "scales": (0, 0), "arrows": [],
    }


def virtual_body_ident():
    return {
        "code": 0, "name": "虚拟通常怪兽", "desc": "",
        "name_key": "__neutral_body__",
        "flags": {"monster": True, "spell": False, "trap": False,
                  "normal": True, "effect": False, "fusion": False,
                  "synchro": False, "tuner": False, "xyz": False,
                  "link": False, "pendulum": False, "extra_deck": False,
                  "vanilla": True},
        "type": ID.TYPE_MONSTER | ID.TYPE_NORMAL, "race": "WARRIOR",
        "attr": "EARTH", "race_id": 1, "attr_id": 1, "level": 4,
        "rank": 0, "link": 0, "atk": 1800, "def": 1200, "atk_raw": 1800,
        "def_raw": 1200, "setcode": 0, "archetypes": [], "archetype_ids": [],
        "scales": (0, 0), "arrows": [],
    }


def neutral_body_card(deck, exclude=()):
    best, best_score = None, None
    for cid in sorted(set(deck.get("main") or [])):
        if cid in exclude:
            continue
        ident = ID.identity(cid)
        f = ident["flags"]
        if not f.get("monster") or f.get("extra_deck"):
            continue
        if not (1 <= (ident.get("level") or 0) <= 4):
            continue
        cs = EP.card_semantics(cid)
        neff = len(cs.get("effects") or [])
        kind_rank = 0 if f.get("normal") else 1
        score = (kind_rank, neff, cid)
        if best_score is None or score < best_score:
            best, best_score = cid, score
    return best


def _add_filler(state):
    inst = state.new_inst(FILLER_CID, ident=filler_ident(), prov="filler",
                          faceup=True)
    state.hand.append(inst)
    return inst


def _put_field(state, cid, prov="setup"):
    ident = ID.identity(cid)
    inst = state.new_inst(cid, prov=prov, faceup=True)
    if ident["flags"].get("link") and len(state.emz) < 1:
        inst["origin_extra"] = True
        state.emz.append(inst)
    else:
        state.mzone.append(inst)
    return inst


def _put_grave(state, cid, prov="setup_grave"):
    inst = state.new_inst(cid, prov=prov, faceup=True)
    state.grave.append(inst)
    return inst


def _put_removed(state, cid, prov="setup_removed"):
    inst = state.new_inst(cid, prov=prov, faceup=True)
    state.removed.append(inst)
    return inst


def _base(deck, hand, extra_override=None):
    main = list(deck.get("main") or [])
    extra = list(deck.get("extra") or ()) if extra_override is None else \
        list(extra_override)
    return ST.make_initial(main, hand, extra_cids=extra)
