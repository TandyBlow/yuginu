"""Virtual F-L cards, contexts and resource-dependency evidence."""
import json
import time

from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import identity as ID

from . import capability as CAP
from . import contexts_v2 as CTX
from . import explore_v2 as EX
from . import patches
from . import paths
from . import role_v2 as R
from . import virtual_env as VE

EXPECTED = {
    "F": ["extender conditional single-field-value"],
    "G": ["F", "random draw"],
    "H": ["F", "terminal resource"],
    "I": ["field value", "deterministic expansion"],
    "J": ["cannot standalone extender without consumer"],
    "K": ["independent starter"],
    "L": ["indirect starter"],
}


def _analysis(key):
    cid = VE.VIDS[key]
    deck = VE.deck_for(key)
    a = R.analyze_card(cid, deck, depth=3, budget=150)
    ctx = {n: {"effective": v.get("effective"),
               "baseline_effective": v.get("baseline_effective"),
               "improves": v.get("improves"),
               "gain": v.get("gain"), "new_items": v.get("new_items"),
               "nodes": v.get("nodes"), "trace": v.get("trace"),
               "capability": v.get("capability")}
           for n, v in a.get("contexts", {}).items()}
    return {"label": key, "cid": cid, "deck": deck["name"],
            "roles": a.get("roles"), "static": a.get("static"),
            "evidence": a.get("evidence"), "contexts": ctx,
            "expected": EXPECTED.get(key)}


def _j_with_target():
    j, normal = VE.VIDS["J"], VE.VIDS["NORMAL"]
    deck = VE.deck_for("J")
    res = R.run_context("S1_partner", j, deck, partner=normal, depth=3,
                        budget=120)
    st = CTX.make_context("S1_partner", j, deck, partner=normal)
    acts0 = [a.get("type") for a in AC.enumerate_actions(st)]
    return {"context": res["context"], "improves": res["improves"],
            "gain": res["gain"], "effective": res["effective"],
            "trace": res.get("trace"), "capability": res.get("capability"),
            "actions_before": sorted(set(acts0))}


def _j_floo():
    from . import decks as DK
    j = VE.VIDS["J"]
    base = DK.load_deck("floowandereeze_built")
    deck = {"name": "virtual_J_floo", "main": list(base["main"]) + [j] * 3,
            "extra": list(base["extra"]), "side": [], "path": "virtual"}
    partner = None
    for cid in sorted(set(base["main"])):
        ident = ID.identity(cid)
        f = ident["flags"]
        if f.get("monster") and 1 <= (ident.get("level") or 0) <= 4:
            partner = cid
            break
    if partner is None:
        return {"context": "S1_partner", "partner": None,
                "note": "no level 1-4 monster in Floo deck"}
    res = R.run_context("S1_partner", j, deck, partner=partner, depth=3,
                        budget=120)
    return {"context": res["context"], "partner": partner,
            "partner_name": ID.name(partner),
            "improves": res["improves"], "effective": res["effective"],
            "gain": res["gain"], "trace": res.get("trace")}


def _run():
    t0 = time.perf_counter()
    VE.register_all()
    rows = [_analysis(k) for k in "FGHIJKL"]
    extra = {"J_with_target": _j_with_target(),
             "J_floo_partner": _j_floo()}
    out = {"schema": "r231_virtual_cards_v1", "rows": rows,
           "extra": extra,
           "note": "虚拟卡仅在内存注册，不改 MDPro3 或数据库。",
           "elapsed_s": round(time.perf_counter() - t0, 3)}
    paths.write_json(paths.OUT / "virtual_cards_r231.json", out)
    VE.cleanup()
    return out


if __name__ == "__main__":
    d = _run()
    print(json.dumps({"rows": len(d["rows"]),
                      "elapsed_s": d["elapsed_s"]}, ensure_ascii=False))
