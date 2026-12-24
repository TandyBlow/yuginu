"""R23.1 counterfactuals A/B/C and contribution decomposition."""
import json
import time

from experiments.circular_v2.r23 import identity as ID

from . import canon
from . import capability as CAP
from . import contexts_v2 as CTX
from . import decks as DK
from . import explore_v2 as EX
from . import patches
from . import paths
from . import role_v2 as R

CASES = [
    ("A_speedroid", 81275020, "speedroid"),
    ("B_zhanji", 36521307, "zhanji"),
    ("C_icebarrier", 18319762, "icebarrier_built"),
    ("D_mirror_link", 9396662, "d_icebarrier_link"),
    ("E_draw", 55144522, "zhanji"),
    ("F_reinforce", 32807846, "hero"),
    ("F_reinforce_empty", 32807846, "d_plain"),
    ("G_burial", 81439173, "hero"),
    ("H_reborn", 83764718, "zhanji"),
    ("I_bonfire", 85106525, "d_snake_eye"),
    ("J_heavy", 92895501, "vs"),
    ("J_jiaolong", 9091064, "vs"),
    ("K_zansheng", 35552985, "fiendsmith"),
    ("K_coffin", 2463794, "fiendsmith"),
    ("L_clock", 2511, "labrynth"),
    ("L_ariana", 1225009, "labrynth"),
    ("L_lovely", 2347656, "labrynth"),
    ("M_robin", 18940725, "floowandereeze_built"),
    ("M_toucan", 17827173, "floowandereeze_built"),
    ("N_ecclesia", 60303688, "dogmatika"),
    ("N_nexus", 1984618, "dogmatika"),
]


def _effectless(cid, deck, depth=3, budget=120):
    cid = int(cid)
    old_v = patches._VIRTUAL_SEMANTICS.get(cid)
    old_id = ID._VIRTUAL.get(cid)
    sem = {
        "identity": ID.identity(cid), "effects": [], "materials": None,
        "locks": [], "v2_present": False, "status": "disabled",
        "procedures": [], "all_locks": [], "indexed": {},
    }
    patches._VIRTUAL_SEMANTICS[cid] = sem
    ID.register_virtual(cid, cid, overlay={}, desc="", name=None)
    try:
        return R.analyze_card(cid, deck, depth=depth, budget=budget)
    finally:
        if old_v is None:
            patches._VIRTUAL_SEMANTICS.pop(cid, None)
        else:
            patches._VIRTUAL_SEMANTICS[cid] = old_v
        if old_id is None:
            ID._VIRTUAL.pop(cid, None)
        else:
            ID._VIRTUAL[cid] = old_id


def _hand_state(deck, filler):
    st = CTX._base(deck, [])
    if filler:
        CTX._add_filler(st)
    return st


def _hand_cap(deck, filler):
    st = _hand_state(deck, filler)
    res = EX.explore(st, depth=2, budget=60, choice_cap=2)
    return {"effective": bool(res["effective"]),
            "max_cap": res.get("max_effective", 0),
            "nodes": res.get("nodes")}


def _contrib(cid, deck, full, identity):
    st = full.get("static") or {}
    ev = full.get("evidence") or {}
    demand_kinds = sorted({d for d in st.get("demand_kinds") or []})
    traces = []
    for name, ctx in (full.get("contexts") or {}).items():
        tr = (ctx or {}).get("trace") or []
        for s in tr:
            if s.get("cid") == cid:
                traces.append({"context": name, "type": s.get("type"),
                               "eid": s.get("eid")})
    return {
        "effect_contribution": sorted(
            set(full.get("roles") or ()) - set(identity.get("roles") or ())),
        "identity_contribution": sorted(set(identity.get("roles") or ())),
        "hand_count_contribution": {
            "neutral_hand": _hand_cap(deck, True),
            "empty_hand": _hand_cap(deck, False),
        },
        "cost_contribution": {
            "demand_kinds": demand_kinds,
            "card_steps": traces[:12],
        },
        "material_contribution": {
            "material_for_extra": bool(st.get("material_for_extra")),
            "extra_material_for": (st.get("extra_material_for") or [])[:8],
        },
        "target_contribution": {
            "search_access": "search_access" in (full.get("roles") or ()),
            "deck_target": bool(st.get("deck_target")),
            "called_by": (st.get("called_by") or [])[:8],
        },
    }


def _dominance(deck, cid):
    st = CTX.make_context("S0_lone", cid, deck)
    res = EX.explore(st, depth=2, budget=80, choice_cap=2)
    states = [r["state"] for r in res.get("records") or []]
    kept = canon.pareto_filter(states)
    return {"raw": len(states), "kept": len(kept),
            "ratio": round(len(kept) / len(states), 3) if states else None}


def run():
    t0 = time.perf_counter()
    rows = []
    for label, cid, deck_name in CASES:
        deck = DK.load_deck(deck_name)
        full = R.analyze_card(cid, deck, depth=4, budget=180)
        ident = _effectless(cid, deck)
        rows.append({
            "label": label, "cid": cid, "name": ID.name(cid),
            "deck": deck_name,
            "A_allow_normal_use": sorted(full.get("roles") or ()),
            "B_identity_effects_disabled": sorted(
                ident.get("roles") or ()),
            "C_equal_neutral_hand": _hand_cap(deck, True),
            "empty_hand": _hand_cap(deck, False),
            "contributions": _contrib(cid, deck, full, ident),
            "dominance": _dominance(deck, cid),
            "semantic_status": (full.get("static") or {}).get(
                "semantic_status"),
        })
    out = {"schema": "r231_counterfactual_v1", "rows": rows,
           "elapsed_s": round(time.perf_counter() - t0, 3),
           "note": "A/B/C 均为只读运行；B 通过虚拟语义与空文本禁用效果，不改数据库。"}
    paths.write_json(paths.OUT / "counterfactual_r231.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print(json.dumps({"rows": len(d["rows"]),
                      "elapsed_s": d["elapsed_s"]}, ensure_ascii=False))
