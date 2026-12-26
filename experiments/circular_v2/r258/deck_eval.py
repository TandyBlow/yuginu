"""Evaluate a real deck with exact P_have and sampled env interference rates."""
from collections import Counter

from experiments.circular_v2.r258 import cardinfo as CI, env_table as ET
from experiments.circular_v2.r258 import handtrap as HT, paths as P, prob as PR
from experiments.circular_v2.r256 import eval_sem as ESEM, evaluate as REV


def _card_rows(counts, table, envs):
    rows = {}
    for cid, n in sorted(counts.items()):
        try:
            cap = HT.capability(cid)
        except Exception as exc:
            cap = {"handtrap_like": False, "categories": [],
                   "extraction_error": str(exc)}
        sem = ESEM.card_sem(cid)
        p1 = PR.p_card_at_least(counts, cid, 1)
        p2 = PR.p_card_at_least(counts, cid, 2)
        row = {
            "cid": cid, "name": P.card_name(cid), "count": n,
            "categories": cap.get("categories") or [],
            "handtrap_like": bool(cap.get("handtrap_like")),
            "interference_effect": bool(cap.get("interference_effect")),
            "can_activate_opponent_turn": bool(
                cap.get("can_activate_in_opponent_turn")),
            "supported_generic": ET.card_support(cid, counts, cap),
            "P_have": p1, "P_hold_ge2": p2,
            "duplicate_marginal": p2["probability"] - p1["probability"],
            "unidentified": bool(sem.get("unidentified")),
            "brick_flag": bool(sem.get("brick")),
            "env": {},
        }
        for env in envs:
            st = (((table.get("envs") or {}).get(env) or {}).get("cards")
                  or {}).get(str(cid)) or {}
            row["env"][env] = {
                "P_legal_route": st.get("P_legal_route"),
                "resolve_rate": st.get("resolve_rate"),
                "impact_rate": st.get("impact_rate"),
                "P_legal_sampled": (p1["probability"] * st["P_legal_route"]
                                    if st.get("P_legal_route") is not None
                                    else None),
                "P_resolve_sampled": (
                    p1["probability"] * st["P_legal_route"] *
                    st["resolve_rate"] if st.get("P_legal_route") is not None
                    and st.get("resolve_rate") is not None else None),
                "P_impact_sampled": (
                    p1["probability"] * st["P_legal_route"] *
                    st["impact_rate"] if st.get("P_legal_route") is not None
                    and st.get("impact_rate") is not None else None),
                "same_endboard_rate": st.get("same_endboard_rate"),
                "interrupt_rate": st.get("interrupt_rate"),
                "loss_rate": st.get("loss_rate"),
                "gain_rate": st.get("gain_rate"),
                "draw_total": st.get("draw_total"),
            }
        rows[str(cid)] = row
    return rows


def eval_deck(main_c, extra_c, envs=("yaosheng", "zhanji"), table=None,
              tactics=None, sem=None, deep=True, include_r256=True):
    counts = Counter({int(k): int(v) for k, v in main_c.items()
                      if int(v) > 0})
    table = table or ET.build_table(envs)
    out = {
        "schema": "r258_deck_eval_v1",
        "main_size": sum(counts.values()),
        "extra_size": sum(int(v) for v in extra_c.values()),
        "envs": {env: ET.deck_metrics(counts, table, env) for env in envs},
        "cards": _card_rows(counts, table, envs),
        "version": {env: (table.get("versions") or {}).get(env)
                    for env in envs},
    }
    cards = out["cards"]
    out["summary"] = {
        "handtrap_cards": [c for c, r in cards.items() if r["handtrap_like"]],
        "unsupported_handtraps": [
            c for c, r in cards.items()
            if r["handtrap_like"] and not r["supported_generic"]],
        "no_use_cards": [c for c, r in cards.items()
                         if not r["handtrap_like"] and
                         not r["categories"] and r["unidentified"]],
        "unidentified_cards": [c for c, r in cards.items()
                               if r["unidentified"]],
        "brick_flagged": [c for c, r in cards.items() if r["brick_flag"]],
    }
    if include_r256:
        sem = sem or ESEM.build_sem(
            list(counts) + [int(k) for k in extra_c], cache_name=None)
        tactics = tactics or []
        arr = {"main": [c for c, n in sorted(counts.items())
                        for _ in range(n)],
               "extra": [c for c, n in sorted(extra_c.items())
                         for _ in range(n)]}
        out["r256"] = REV.evaluate(arr, tactics, sem, deep=deep) \
            if tactics else None
    return out
