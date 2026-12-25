"""Differential tests: R25.1 filters/materials vs real ocgcore offers."""
import time

from experiments.circular_v2.r6.card_overlay import make_overlay_corpus
from experiments.circular_v2.r6.continuation import Driver
from experiments.circular_v2.r6.continuation_util import make_controlled_spec
from experiments.circular_v2.r6.core import root_path

from . import cards as C
from . import filters as F
from . import materials as MT
from . import paths as P
from . import rule_summons as RS
from . import state as ST


def _deck_extra(extra_codes):
    deck = P.read_ydk(P.R25_OUT / "decks" / "zhanji_r25_40_15.ydk")
    ex = list(deck["extra"])
    for c in extra_codes:
        if c not in ex:
            ex.append(c)
    return {"main": list(deck["main"]), "extra": ex, "side": []}


def engine_offers(deck, mzone, hand=(), seed=7):
    sp = make_controlled_spec(deck, hand, mzone=[
        {"code": c, "position": 1, "sequence": i} for i, c in enumerate(mzone)],
        seed=seed)
    root = root_path()
    corpus = make_overlay_corpus(root=root)
    d = Driver(sp, root, corpus)
    try:
        ev = d.ev
        if ev.get("kind") != "prompt":
            return {"labels": [], "prompt": ev.get("kind")}
        raw, err = d.raw()
        labels = [c["label"] for c in (raw or [])]
        return {"prompt": ev["prompt"]["name"], "labels": labels,
                "spsummon_codes": sorted({int(l.split(":c")[1].split(":")[0])
                                          for l in labels
                                          if l.startswith("spsummon:c")}),
                "activate_codes": sorted({int(l.split(":c")[1].split(":")[0])
                                          for l in labels
                                          if l.startswith("activate:c")})}
    finally:
        d.close()
        corpus.close()


def our_offers(deck, mzone):
    st = ST.new_state(deck, [])
    for cid in list(deck["main"]) + list(deck["extra"]):
        pass
    for c in mzone:
        ST.add_to(st, "MZONE", c)
    return sorted({m["target"] for m in RS.rule_summons(st, limit=64)})


CASES = [
    ("xyz_3_lv4", [36521307, 27182739, 17946349], [], 88021907),
    ("xyz_2_lv4", [36521307, 27182739], [], 88021907),
    ("xyz_mixed_level", [36521307, 27182739, 13597785], [], 88021907),
    ("link5_3_effects_lv4", [36521307, 27182739, 17946349], [], 39138610),
    ("link5_5_effects", [36521307, 27182739, 17946349, 16360142, 13597785],
     [], 39138610),
    ("link5_4_effects", [36521307, 27182739, 17946349, 16360142],
     [], 39138610),
    ("synchro_crystal_wing", [9742784, 16926971],
     [50954680], 50954680),
    ("synchro_no_tuner", [27182739, 16926971],
     [50954680], 50954680),
    ("link1_normal_monster", [89631139], [89631139], None),
]


def run():
    t0 = time.time()
    rows = []
    for name, mzone, extra_extra, target in CASES:
        deck = _deck_extra([16926971, 50954680, 39138610, 88021907,
                            89631139] + extra_extra)
        if any(c not in deck["main"] and c not in deck["extra"]
               for c in mzone):
            deck["main"] = deck["main"] + [c for c in mzone
                                           if c not in deck["main"]]
        eng = engine_offers(deck, mzone)
        ours = our_offers(deck, mzone)
        rows.append({
            "case": name, "field": mzone,
            "target": target,
            "engine_spsummon_codes": eng.get("spsummon_codes"),
            "our_spsummon_codes": ours,
            "engine_offers_target": (target in (eng.get("spsummon_codes") or []))
            if target else None,
            "our_offers_target": (target in ours) if target else None,
            "match": ((target in (eng.get("spsummon_codes") or []))
                      == (target in ours)) if target else True,
            "ours_only": sorted(set(ours) - set(eng.get("spsummon_codes") or [])),
            "engine_only": sorted(set(eng.get("spsummon_codes") or []) - set(ours)),
        })
    filter_checks = []
    m_luci = C.meta(13597785)
    f_luci = {"setcards": [472], "not_codes": [13597785]}
    filter_checks.append({
        "check": "setcode_and_self_exclusion",
        "matches_self": F.match(C.meta(13597785), f_luci),
        "matches_other_yaosheng": F.match(C.meta(56651978), f_luci),
        "matches_non_archetype": F.match(C.meta(84192580),
                                         {"setcards": [472]}),
    })
    sp = MT.P.procedure(88021907)
    fk = MT.check(88021907, [{"cid": 36521307}, {"cid": 27182739},
                             {"cid": 16360142}], limit=4, spec=sp)
    filter_checks.append({
        "check": "xyz_procedure_count_filter",
        "legal": fk["legal"], "combos": len(fk["combinations"]),
        "kind": fk["kind"]})
    return {"schema": "r251_filter_material_validation_v1",
            "cases": rows,
            "matches": sum(1 for r in rows if r["match"]),
            "total": len(rows),
            "filter_checks": filter_checks,
            "elapsed_s": round(time.time() - t0, 2)}
