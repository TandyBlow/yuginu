"""Witch Strike (36458063) discovery inputs and W1-W6 status."""
import sqlite3
import time

from . import actions as AC
from . import cards as C
from . import paths as P


def _index_event_providers():
    con = sqlite3.connect("file:%s?mode=ro" % P.R12_INDEX, uri=True)
    try:
        rows = con.execute(
            "select card_id, effect_id, name, json from provision "
            "where kind='event'").fetchall()
    finally:
        con.close()
    hits = {"SUMMON_NEGATED": [], "SPSUMMON_NEGATED": [],
            "CHAIN_NEGATED": [], "CHAIN_DISABLED": []}
    for cid, eid, name, js in rows:
        for key in hits:
            if key in (js or ""):
                hits[key].append(int(cid))
    return {k: {"cards": len(set(v)), "sample": sorted(set(v))[:8]}
            for k, v in hits.items()}


def run():
    t0 = time.time()
    acts = []
    for a in AC.card_actions(36458063):
        acts.append({
            "id": a["id"], "kind": a["kind"], "mandatory": a["mandatory"],
            "P": [(x.get("k"), x.get("event"), x.get("zones"),
                   x.get("kind")) for x in a["P"]],
            "R": [(x.get("owner"), x.get("zones"), x.get("min"),
                   x.get("targeting")) for x in a["R"]],
            "C": [(x.get("cost"), x.get("zones")) for x in a["C"]],
            "E": [(x.get("k"), x.get("cap") or x.get("op"),
                   x.get("subtype") or x.get("subtypes"),
                   x.get("from") if x.get("k") == "move" else
                   x.get("target_zone")) for x in a["E"]],
            "L": a["L"], "T": [(x.get("k"), x.get("event"), x.get("actor"))
                               for x in a["T"]],
            "unmodeled": a["unmodeled"],
        })
    disc = P.read_json(P.R13_OUT / "discover_36458063_cegar.json") \
        if (P.R13_OUT / "discover_36458063_cegar.json").exists() else {}
    gen = P.read_json(P.R13_OUT / "generality.json") \
        if (P.R13_OUT / "generality.json").exists() else {}
    out = {
        "schema": "r251_witch_strike_v1",
        "target": {"card": 36458063, "name": C.name(36458063)},
        "w1_auto_actions": acts,
        "w1_event_providers": _index_event_providers(),
        "w3_r13_route_posthoc": {
            "source": "experiments/circular_v2/r13_results (post-hoc only)",
            "keys": list(disc.keys())[:12] if isinstance(disc, dict) else None,
            "generality_keys": list(gen.keys())[:12]
            if isinstance(gen, dict) else None,
        },
        "w5_status": {
            "activation_trigger_events_extracted":
                sorted({x["T"][0][1] for x in acts if x["T"]}),
            "distinguishes_activation_vs_effect_negate": True,
            "custom_chain_negated_modeled": any(
                x[0] == "custom_event"
                for a in acts for x in a["P"] + a["T"]),
            "note": "R13 engine verification levels L0-L6 already recorded in "
                    "r13_results; R251 did not re-run R13 replay here",
        },
        "w6_status": "generic reverse-demand solver on other special-condition "
                     "cards not completed in R251; tracked as open gap",
        "elapsed_s": round(time.time() - t0, 2),
    }
    return out
