"""P2 host resource model: G1-G10 concrete state-derived predicates."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT

LIGHT = 16
FIEND = 8
MUSKET_HOSTS = set(K.MUSKET_MONSTERS) | set(K.MUSKET_LINKS)


def is_light_fiend(cid):
    return C.is_monster(cid) and int(C.meta(cid).get("attribute") or 0) == LIGHT \
        and int(C.meta(cid).get("race") or 0) == FIEND


def _zone_list(state, z):
    return [int(x) for x in (state.get(z) or ())]


def _has_field_action(pool, cids, zone_keywords):
    for cid in cids:
        for act in pool.actions(cid):
            zs = [str(z).upper() for z in (act.get("zones") or ())]
            if not any(any(kw in z for kw in zone_keywords) for z in zs):
                continue
            for mv in act.get("moves") or ():
                if mv.get("op") in ("summon_self", "special_summon_other",
                                    "summon_deck", "revive"):
                    return True
    return False


def _searchable_light_fiend(pool, cids, deck_counts):
    for cid in cids:
        for act in pool.actions(cid):
            if act.get("external"):
                continue
            for mv in act.get("moves") or ():
                if mv.get("op") not in ("search", "to_hand", "send_to_grave"):
                    continue
                if "DECK" not in [str(x).upper() for x in mv.get("from") or ()]:
                    continue
                if mv.get("op") == "send_to_grave" and \
                        "search" not in (act.get("text") or ""):
                    continue
                cands = pool.query(mv.get("filter") or {}, zone="DECK")
                for t in cands:
                    if is_light_fiend(t) and deck_counts.get(t, 0) > 0:
                        return True
    return False


def evaluate(pool, state, deck_counts):
    hand = _zone_list(state, "hand")
    field = _zone_list(state, "mzone")
    grave = _zone_list(state, "grave")
    szone = _zone_list(state, "szone")
    all_cards = set(hand) | set(field) | set(grave) | set(szone)
    lf_hand = [c for c in hand if is_light_fiend(c)]
    lf_field = [c for c in field if is_light_fiend(c)]
    host_field = [c for c in field if c in MUSKET_HOSTS or
                  c in (5230799, 31629407, 32841045, 68024506, 68246154,
                        94418111, 30907810, 71791814, 3287359)]
    host_ability = bool(host_field)
    other_lf = [c for c in lf_field if c not in host_field]
    fieldable_alt = [c for c in lf_hand
                     if _has_field_action(pool, [c], ("HAND",))]
    providers = len(host_field) + len(other_lf)
    nf = int(state.get("normal_used", False))
    g1 = any(is_light_fiend(c) and deck_counts.get(c, 0) > 0
             for c in deck_counts)
    g2 = bool(lf_hand)
    g3 = bool(lf_hand) and not nf and any(
        pool.feat(c).get("normal_summonable") for c in lf_hand)
    g4 = bool(lf_hand) and _has_field_action(pool, lf_hand, ("HAND",))
    g5 = bool(lf_field or lf_hand)
    g6 = bool(host_ability and (providers >= 2 or other_lf or fieldable_alt))
    g7 = any(bool(pool.feat(c).get("gy_actions")) for c in
             (lf_hand + lf_field + grave))
    g8 = _searchable_light_fiend(pool, sorted(all_cards), deck_counts)
    g9 = any(is_light_fiend(c) for c in grave) and \
        _has_field_action(pool, [c for c in grave if is_light_fiend(c)],
                          ("GRAVE",))
    g10 = bool(host_ability and (providers >= 2 or other_lf or fieldable_alt or
                                 len(field) >= 2))
    return {
        "G1_in_deck": g1, "G2_in_hand": g2,
        "G3_normal_summonable": g3, "G4_special_summonable_hand": g4,
        "G5_usable_as_material": g5,
        "G6_usable_without_harming_host": g6,
        "G7_extra_benefit_after_material": g7,
        "G8_searchable_from_deck": g8, "G9_revivable_from_gy": g9,
        "G10_keep_host_body": g10,
        "host_ability_active": host_ability,
        "n_host_field": len(host_field), "n_other_light_fiend_field":
        len(other_lf),
    }


def _states():
    mp = P.read_json("musket_probes.json", {}) or {}
    np = P.read_json("necroquip_probes.json", {}) or {}
    out = {}
    for name, doc in (("musket_keep_host", mp.get("hand_activation_keep_host")),
                      ("musket_consume_host",
                       mp.get("hand_activation_after_consuming_host")),
                      ("musket_joint_final",
                       mp.get("keep_host_joint_line"))):
        if doc and doc.get("final"):
            f = doc["final"]
            out[name] = {"hand": f.get("hand") or [],
                         "mzone": [x.get("code") for x in
                                   (f.get("mzone") or [])],
                         "grave": f.get("grave") or [],
                         "szone": f.get("szone") or [], "normal_used": True}
    for name, key in (("necroquip_final", "manual_main"),
                      ("grave_after_material_final", "grave_after_material")):
        doc = np.get(key)
        if doc and doc.get("final"):
            f = doc["final"]
            out[name] = {"hand": f.get("hand") or [],
                         "mzone": [x.get("code") for x in
                                   (f.get("mzone") or [])],
                         "grave": f.get("grave") or [],
                         "szone": f.get("szone") or [], "normal_used": True}
    return out


def run():
    P.utf8_stdio()
    P.ensure()
    pool = RT.get_pool()
    deck = RT.build_legal_deck(
        {5230799: 3, 20745268: 3, K.COMPONENTS[0]: 1, 72328962: 1,
         97651498: 1}, list(K.EXTRA_FS_NEC))
    counts = {}
    for c in deck["main"]:
        counts[int(c)] = counts.get(int(c), 0) + 1
    doc = {"deck_counts_source": "musket legal 40-card sample",
           "states": {}}
    for name, st in _states().items():
        doc["states"][name] = evaluate(pool, st, counts)
    # Synthetic hand-only probes for G2-G4
    doc["states"]["hand_host_plus_special"] = evaluate(
        pool, {"hand": [5230799, 97651498, 72328962] + [32864, 487395],
               "mzone": [], "grave": [], "szone": [],
               "normal_used": False}, counts)
    P.write_json("host_resources.json", doc)
    return doc


if __name__ == "__main__":
    run()
