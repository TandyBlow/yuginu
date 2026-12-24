"""R24 hand-analysis API and preliminary 10-case experiment."""
import copy
import json
import time

from experiments.circular_v2.r23 import identity as ID

from . import decks as DK
from . import hand_cases as HC
from . import hand_eval as HE
from . import patches
from . import paths
from . import role_v2 as R

ROLE_ZH = HC.ROLE_ZH
SAMPLES = HC.SAMPLES
HANDS = HC.HANDS


def _deck(deck):
    return HE.load_deck(deck)


def _state_hand(card, state):
    state = dict(state or {})
    hand = [int(x) for x in (state.get("hand") or [])]
    if int(card) not in hand:
        hand = [int(card)] + hand
    state["hand"] = hand
    return state


def analyze_card(card, deck, state=None):
    deck = _deck(deck)
    a = R.analyze_card(int(card), deck, depth=3, budget=150)
    out = {"card": int(card), "name": a.get("name"),
           "roles": a.get("roles"), "evidence": a.get("evidence"),
           "static": a.get("static"), "contexts": a.get("contexts")}
    if state:
        st = _state_hand(card, state)
        ev = HE.evaluate(deck, st["hand"], st, card=card)
        out["state_eval"] = ev
        out["conflicts"] = HE.conflicts(deck, st["hand"], st)
    out["explanation"] = explain_role(card, deck)
    return out


def find_start_routes(card, deck, state=None):
    a = analyze_card(card, deck, state)
    return {"card": int(card), "roles": [r for r in a["roles"]
                                         if r.startswith("starter_")],
            "evidence": {r: v for r, v in (a.get("evidence") or {}).items()
                         if r.startswith("starter_")},
            "state_trace": (a.get("state_eval") or {}).get("top_trace")}


def find_extension_routes(card, deck, state=None):
    a = analyze_card(card, deck, state)
    return {"card": int(card), "roles": [r for r in a["roles"]
                                         if "extender" in r],
            "evidence": {r: v for r, v in (a.get("evidence") or {}).items()
                         if "extender" in r},
            "state_trace": (a.get("state_eval") or {}).get("top_trace")}


def compare_card_effects(card_a, card_b, deck, state=None):
    a = analyze_card(card_a, deck, state)
    b = analyze_card(card_b, deck, state)
    ra, rb = set(a["roles"]), set(b["roles"])
    return {"a": int(card_a), "b": int(card_b),
            "shared_roles": sorted(ra & rb),
            "only_a": sorted(ra - rb), "only_b": sorted(rb - ra),
            "contexts_a": a.get("contexts"), "contexts_b": b.get("contexts")}


def compare_card_identity(card, deck, overrides):
    deck = _deck(deck)
    cid = int(card)
    vid = 910005001
    base = R.analyze_card(cid, deck, depth=3, budget=150)
    ident = ID.identity(cid)
    ov = {k: overrides[k] for k in overrides
          if k in ("type", "atk_raw", "def_raw", "level_raw", "race_id",
                   "attr_id", "setcode", "name", "desc")}
    ID.register_virtual(vid, cid, ov, desc=ov.get("desc"))
    sem = copy.deepcopy(patches._semantics(cid))
    sem["identity"] = ID.identity(vid)
    for e in sem.get("effects") or ():
        e["card"] = vid
    patches.register_virtual_semantics(vid, sem)
    try:
        var = R.analyze_card(vid, deck, depth=3, budget=150)
        ra, rb = set(base.get("roles") or ()), set(var.get("roles") or ())
        return {"card": cid, "overrides": ov, "base_roles": sorted(ra),
                "variant_roles": sorted(rb), "only_base": sorted(ra - rb),
                "only_variant": sorted(rb - ra)}
    finally:
        ID._VIRTUAL.pop(vid, None)
        patches._VIRTUAL_SEMANTICS.pop(vid, None)


def analyze_resource_conflicts(hand, deck, state=None):
    deck = _deck(deck)
    state = dict(state or {})
    ev = HE.evaluate(deck, hand, state)
    return {"hand": [int(x) for x in hand],
            "conflicts": HE.conflicts(deck, hand, state),
            "effective": ev["effective"], "max_cap": ev["max_cap"],
            "top_trace": ev["top_trace"], "top_capability":
            ev["top_capability"]}


def explain_role(card, deck):
    a = R.analyze_card(int(card), _deck(deck), depth=3, budget=150)
    parts = ["%s：%s" % (r, ROLE_ZH.get(r, r))
             for r in a.get("roles") or ()]
    st = a.get("static") or {}
    if st.get("semantic_status") not in (None, "ok"):
        parts.append("语义解析状态：%s" % st.get("semantic_status"))
    return "；".join(parts)


def run():
    t0 = time.perf_counter()
    sample_rows = {}
    for name, hand in SAMPLES.items():
        ev = HE.evaluate(name, hand)
        sample_rows[name] = {
            "hand": hand, "effective": ev["effective"],
            "max_cap": ev["max_cap"], "nodes": ev["nodes"],
            "conflicts": HE.conflicts(name, hand, {}),
            "top_trace_types": [s.get("type") for s in
                                (ev.get("top_trace") or [])],
        }
    case_rows = []
    for cid, deck, hand, state in HANDS:
        ev = HE.evaluate(deck, hand, state)
        case_rows.append({
            "case": cid, "deck": deck, "hand": hand, "state": state,
            "effective": ev["effective"], "max_cap": ev["max_cap"],
            "nodes": ev["nodes"], "budget_exhausted":
            ev["budget_exhausted"],
            "trace_types": [s.get("type") for s in
                            (ev.get("top_trace") or [])],
            "conflicts": HE.conflicts(deck, hand, state),
            "distinguishable": ev["effective"] is not None,
        })
    queries = {
        "analyze_card": analyze_card(36521307, "zhanji"),
        "find_start_routes": find_start_routes(36521307, "zhanji"),
        "find_extension_routes": find_extension_routes(36521307, "zhanji"),
        "compare_card_effects": compare_card_effects(36521307, 16360142,
                                                     "zhanji"),
        "compare_card_identity": compare_card_identity(
            36521307, "zhanji", {"level_raw": 5}),
        "analyze_resource_conflicts": analyze_resource_conflicts(
            [36521307, 16360142], "zhanji", {}),
        "explain_role": explain_role(36521307, "zhanji"),
    }
    out = {"schema": "r231_hand_api_v1", "sample_envs": sample_rows,
           "r24_cases": case_rows, "query_examples": queries,
           "no_hand_composite_score": True,
           "elapsed_s": round(time.perf_counter() - t0, 3)}
    paths.write_json(paths.OUT / "hand_analysis_r231.json", out)
    return out
