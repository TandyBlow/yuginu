"""Shared pool/deck/option builders for R25.11.2 workers."""
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r25112 import constants as K

_POOL = {}


def get_pool():
    if "p" not in _POOL:
        FP.patch_formal()
        HP.install()
        _POOL["p"] = DK.fresh_pool()
    return _POOL["p"]


def filler_sets(pool):
    if "f" not in _POOL:
        base = DK.neutral_fillers(pool, 160)
        _POOL["f"] = {"A": base[:45], "B": base[45:90],
                      "all": base}
    return _POOL["f"]


def fillers(pool, variant="A"):
    fs = filler_sets(pool)
    return fs.get(variant) or fs["A"]


def make_hand(hvec, fillers_list):
    hand = []
    for cid, n in zip(K.COMPONENTS, hvec):
        hand += [int(cid)] * int(n)
    need = K.HAND_SIZE - len(hand)
    hand += [int(c) for c in fillers_list[:need]]
    return hand


def build_deck(pool, vector, fillers_list, extra_variant="loose"):
    counts = {int(c): int(x) for c, x in zip(K.COMPONENTS, vector)
              if int(x) > 0}
    return DK.build_component_deck(
        pool, counts=counts, extra=K.extra_deck(extra_variant),
        size=K.DECK_SIZE, fillers=fillers_list)


def opts_for(deck, mode="strict", **over):
    fill = [int(c) for c in deck["fillers"]]
    o = {"inert_cids": fill, "inert_mode": mode,
         "forbid_deck_cids": fill, "forbid_extra_cids": fill}
    o.update(over)
    return o


def self_hand_fn(pool):
    cache = {}

    def fn(cid, eid):
        key = (int(cid), str(eid))
        if key not in cache:
            ok = False
            for a in pool.actions(int(cid)):
                if a.get("eid") == eid and any(
                        m.get("self") and m.get("op") == "to_hand"
                        for m in a.get("moves") or ()):
                    ok = True
                    break
            cache[key] = ok
        return cache[key]
    return fn
