"""Search efficiency study: ordering, target/attack order, cycle and budget."""
import time

from .battle_cases import make_spec, card
from .battle_helpers import BE, LA_JINN, NEGATE_ATTACK, turn2
from .lethal import find_lethal, search_spec
from .interference import _finalize


def _case(name, spec, **kw):
    return dict(name=name, spec=spec, **kw)


def _run_one(case, order_context):
    t0 = time.perf_counter()
    spec = case["spec"]
    prefix = case.get("prefix", [])
    res = find_lethal({"spec": spec, "prefix": prefix}, player=1,
                      search_budget=case.get("budget", 80),
                      order_context=order_context)
    return {
        "status": res["status"],
        "lethal": res.get("lethal"),
        "expansions": res["search"]["decision_expansions"],
        "steps": res["search"]["engine_steps"],
        "elapsed_sec": round(time.perf_counter() - t0, 4),
        "route_len": len(res.get("route") or []),
        "replay_ok": (res.get("replay_check") or {}).get("ok"),
    }


def _cases():
    s3 = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    s2_target = make_spec(mzone=[card(BE, 1, i) for i in range(2)],
                          opp_mzone=[card(LA_JINN)], opp_lp=4000)
    s2 = make_spec(mzone=[card(BE, 1, i) for i in range(2)])
    s3_neg = make_spec(mzone=[card(BE, 1, i) for i in range(3)],
                       opp_szone=[card(NEGATE_ATTACK, 0x0A, 0)])
    return [
        _case("three_be_direct", s3, prefix=turn2(s3)),
        _case("two_be_clear_then_direct_target_order", s2_target,
              prefix=turn2(s2_target)),
        _case("two_be_proven_no_lethal", s2, prefix=turn2(s2), budget=80),
        _case("three_be_vs_negate_attack", s3_neg, prefix=turn2(s3_neg)),
    ]


def study():
    out = {
        "definitions": {
            "naive_order": "engine-reported legal choice order, no heuristic",
            "ordered": "sound ordering only (direct attack first, lethal cap "
                       "to_bp first, opponent card targets first, pass last); "
                       "no branch is pruned by ordering",
            "pruning": "only repeated (prompt, prompt_hash, state_digest) on "
                       "the current DFS path; no value-based pruning",
        },
        "cases": {},
    }
    for c in _cases():
        ordered = _run_one(c, None)
        naive = _run_one(c, {"naive": True})
        out["cases"][c["name"]] = {
            "ordered": ordered, "naive": naive,
            "expansion_saving": (naive["expansions"] - ordered["expansions"]
                                 if naive["expansions"] is not None
                                 and ordered["expansions"] is not None else None),
            "same_status": ordered["status"] == naive["status"],
        }
    # Universal one-interference ordering (active blocks tried first).
    s3_neg = make_spec(mzone=[card(BE, 1, i) for i in range(3)],
                       opp_szone=[card(NEGATE_ATTACK, 0x0A, 0)])
    prefix = turn2(s3_neg)
    raw = search_spec(s3_neg, prefix=prefix, player=1, search_budget=40,
                      opponent_mode="universal", interference_budget=1,
                      information_mode="public_info")
    raw = _finalize(raw, s3_neg, 1, "v2", None, None)
    out["cases"]["universal_one_negate_attack"] = {
        "status": raw["status"],
        "expansions": raw.get("search", {}).get("decision_expansions"),
        "steps": raw.get("search", {}).get("engine_steps"),
        "exhaustive": raw.get("conditions", {}).get("exhaustive"),
        "note": "active defender block enumerated before pass; no pruning",
    }
    out["not_implemented_as_sound_pruning"] = [
        "damage upper-bound pruning (only used for choice ordering)",
        "common-prefix route cache across roots (state cache exists in "
        "horizon evaluator; solver uses live session for first child)",
        "failed-prefix cache (not sound across changed hidden state)",
        "attack-order symmetry breaking across identical attackers (would "
        "need identical code/ATK/effects proof; not implemented)",
    ]
    return out
