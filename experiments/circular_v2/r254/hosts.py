"""F6: extract the firefighter component into real / neutral host decks."""
import sqlite3
from pathlib import Path

from . import paths as P, profile as PR, profile_rules as R
from . import counterfactual as CF

FF = 38339996
FIGHTER = 64612053
COMPONENT = [FF, FF, FF, FIGHTER]
MD_DECK = Path("D:/software/MDPro3/Deck")


def neutral_host():
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select d.id from datas d join texts t on t.id=d.id "
            "where (d.type & 0x11)=0x11 and d.level between 1 and 4 "
            "and d.id not in (?,?) order by d.id limit 16",
            (FF, FIGHTER)).fetchall()
    finally:
        con.close()
    ids = [int(r[0]) for r in rows]
    main = []
    for i in ids[:12]:
        main.extend([i, i, i])
    main.extend(ids[12:16])
    return {"main": main[:40], "extra": [], "side": []}, ids


def swap_into_host(host_deck, component=None):
    comp = list(component or COMPONENT)
    main = [int(x) for x in host_deck.get("main") or ()]
    keep = [x for x in main if x not in (FF, FIGHTER)]
    existing = len(main) - len(keep)
    need = max(0, len(comp) - existing)
    removed = keep[-need:] if need else []
    kept = keep[:len(keep) - need]
    return {"main": kept + comp, "extra": list(host_deck.get("extra") or ()),
            "side": list(host_deck.get("side") or ())}, removed


def component_metrics(deck):
    main = [int(x) for x in deck.get("main") or ()]
    main_set = set(main)
    fire = CF.reveal_attr_summary(deck, "FIRE")
    fire_eids = [{"cid": c["cid"], "eid": c["eid"],
                  "attrs": c["attrs"], "min_count": c["min_count"]}
                 for c in fire["consumers"]]
    multi_fire = [x for x in fire_eids if len(x["attrs"]) > 1]
    ff = PR.profile(FF)
    chain = False
    for s in ff.get("supplies") or ():
        if s["kind"] == "summon" and R.filter_is_specific(s["filter"]) \
                and R.filter_match(FIGHTER, s["filter"]) \
                and FIGHTER in main_set:
            chain = True
    return {
        "deck_size": len(main),
        "as_generic_hand_trap": {
            "hand_trap_flag": bool(ff["flags"].get("hand_trap")),
            "conditional_outputs": ff["outputs"]["conditional"],
            "realized_outputs": ff["outputs"]["realized"],
            "deck_summon_chain_active": chain,
        },
        "as_fire_support": {
            "ff_is_fire": PR.profile(FF).get("attr_name") == "FIRE",
            "fire_reveal_consumer_eids": len(fire_eids),
            "fire_reveal_consumers": sorted({x["cid"] for x in fire_eids}),
            "multi_attr_fire_eids": len(multi_fire),
            "fire_providers": fire["n_providers"],
            "ff_counts_as_fire_provider": FF in main_set
            and PR.profile(FF).get("attr_name") == "FIRE",
            "fighter_in_deck": FIGHTER in main_set,
        },
        "fire_consumer_details": fire_eids,
    }


def _host_specs():
    specs = []
    specs.append(("original_vs", P.R23_DECKS / "vs.ydk", "original"))
    for name in ("zhanji.ydk", "yaosheng.ydk", "dogmatika.ydk",
                 "fiendsmith.ydk", "floowandereeze_40.ydk", "hero.ydk",
                 "icebarrier_40.ydk", "labrynth.ydk", "speedroid.ydk"):
        p = P.R23_DECKS / name
        if p.exists():
            specs.append(("real_" + p.stem, p, "real"))
    for name in ("他妈西.ydk", "原神.ydk", "真卡.ydk", "电子光虫.ydk",
                 "digital_bug_best.ydk"):
        p = MD_DECK / name
        if p.exists():
            specs.append(("md_" + p.stem, p, "real_mdpro3"))
    return specs


def host_report():
    out = []
    nh, neutral_ids = neutral_host()
    nh_swapped, removed = swap_into_host(nh)
    m = component_metrics(nh_swapped)
    out.append({"host": "neutral_generic", "category": "neutral",
                "source": "synthetic_40_normal_monsters",
                "neutral_card_ids": neutral_ids, "removed": removed,
                "metrics": m})
    for name, path, cat in _host_specs():
        deck = P.read_ydk(path)
        swapped, removed = swap_into_host(deck)
        m = component_metrics(swapped)
        compatible = m["as_fire_support"]["fire_reveal_consumer_eids"] > 0
        out.append({"host": name,
                    "category": ("original" if cat == "original" else
                                 ("identity_compatible" if compatible
                                  else "identity_incompatible")),
                    "source_category": cat, "path": str(path),
                    "removed": removed, "metrics": m,
                    "baseline_host_metrics": component_metrics(deck)})
    return {"component": COMPONENT, "component_names": [P.name(FF),
                                                         P.name(FIGHTER)],
            "hosts": out,
            "summary": {
                "n_hosts": len(out),
                "with_fire_consumers": sum(
                    1 for x in out if x["metrics"]["as_fire_support"][
                        "fire_reveal_consumer_eids"] > 0),
                "with_chain_active": sum(
                    1 for x in out if x["metrics"]["as_generic_hand_trap"][
                        "deck_summon_chain_active"]),
            }}
