"""Single-card and two-card starter scans with route-usage classification."""
from collections import Counter

from ..card_data import FILLERS
from ..r4.search import run_search
from . import specs
from .criteria import criteria_of, classify_search, terminal_summary, best_terminal
from .route_text import NameBook, trace_route
from .route_usage import usage_from_trace


def _run(spec, cfg, root, corpus):
    res = run_search(spec, cfg, root=root, corpus=corpus)["result"]
    stats = res["stats"]
    terms = res.get("terminals", ())
    best = best_terminal(terms)
    status = classify_search(stats, terms)
    summary = terminal_summary(best) if best else None
    return res, status, summary, best


def scan_one(deck_name, code, deck, root, corpus, names, cfg, mode="hand",
             partner=None, trace=True):
    if mode == "single":
        spec = specs.single_card_spec(deck, code, seed=cfg.seed)
    elif mode == "single_opp":
        spec = specs.single_card_spec(deck, code, seed=cfg.seed, opp_present=True)
    elif mode == "pair":
        spec = specs.pair_spec(deck, code, partner, seed=cfg.seed)
    else:
        raise ValueError(mode)
    res, status, summary, best = _run(spec, cfg, root, corpus)
    row = {
        "deck": deck_name, "code": code, "name": names.get(code, str(code)),
        "partner": partner, "partner_name": names.get(partner) if partner else None,
        "mode": mode, "status": status,
        "criteria": criteria_of(best.get("features")) if best else
        criteria_of(None),
        "best": summary, "nodes": res["stats"].get("nodes_explored"),
        "decisions": res["stats"].get("decisions"),
        "elapsed_sec": res["stats"].get("elapsed_sec"),
        "terminals": len(res.get("terminals", ())),
        "blocked_states": res["stats"].get("blocked_states"),
        "error_states": res["stats"].get("error_states"),
        "budget": sorted(res["stats"].get("budget", ())),
    }
    if trace and best and (row["criteria"]["touch"] or
                           row["status"]["primary"] in ("found",)):
        tr = trace_route(spec, best["prefix"], root, corpus=corpus, names=names)
        row["usage"] = usage_from_trace(tr, FILLERS)
        row["route_steps"] = len(tr["steps"])
        row["final_choices"] = tr["final_choices"][:12]
        row["prefix_len"] = len(best["prefix"])
        row["prefix_sha256"] = best.get("prefix_sha256")
    return row


def classify_single(base, opp):
    """Combine empty-opponent and opponent-present probes into starter labels."""
    ext_base = base["criteria"]["extension"]
    ext_opp = bool(opp and opp["criteria"]["extension"])
    touch = base["criteria"]["touch"] or bool(opp and opp["criteria"]["touch"])
    usage = (base.get("usage") if ext_base else
             (opp.get("usage") if ext_opp else (base.get("usage") or {}))) or {}
    if ext_base:
        kind = "hand_cost_single" if usage.get("filler_participated") \
            else "true_single"
    elif ext_opp:
        kind = "opponent_dependent"
    elif base["status"]["primary"] in ("budget_exhausted", "unsupported",
                                       "engine_error"):
        kind = ("partial_touch_unresolved_" if touch else "no_touch_unresolved_") + \
            base["status"]["primary"]
    elif touch:
        kind = "partial_touch"
    else:
        kind = "no_touch"
    return {
        "kind": kind, "single_extension_empty": ext_base,
        "single_extension_opp_present": ext_opp,
        "touch_empty": base["criteria"]["touch"],
        "touch_opp_present": bool(opp and opp["criteria"]["touch"]),
        "hand_cost_used": bool(usage.get("filler_participated")),
        "filler_codes_hit": usage.get("filler_codes_hit", []),
        "normal_summoned": usage.get("normal_summons", []),
        "uses_deck": bool(usage.get("uses_deck")),
        "opponent_independent": ext_base and ext_opp,
    }


def scan_deck(deck_name, deck, root, corpus, names, cfg, opp_present=True):
    codes = sorted(set(deck["main"]))
    base, opp = {}, {}
    for code in codes:
        base[code] = scan_one(deck_name, code, deck, root, corpus, names, cfg,
                              mode="single")
        if opp_present:
            opp[code] = scan_one(deck_name, code, deck, root, corpus, names, cfg,
                                 mode="single_opp")
    rows = []
    for code in codes:
        b = base[code]
        o = opp.get(code)
        row = dict(b)
        row["opp_present"] = {
            "status": o["status"], "criteria": o["criteria"],
            "best": o["best"], "usage": o.get("usage")} if o else None
        row["classification"] = classify_single(b, o)
        rows.append(row)
    return rows


def pair_candidates(rows, max_pairs=None):
    """Pairs where neither card alone achieves extension."""
    non_starters = sorted(r["code"] for r in rows
                          if not r["classification"]["single_extension_empty"])
    pairs = []
    for i, a in enumerate(non_starters):
        for b in non_starters[i + 1:]:
            pairs.append((a, b))
            if max_pairs and len(pairs) >= max_pairs:
                return pairs, non_starters
    return pairs, non_starters


def scan_pairs(deck_name, deck, pairs, root, corpus, names, cfg):
    return [scan_one(deck_name, a, deck, root, corpus, names, cfg, mode="pair",
                     partner=b) for a, b in pairs]


def _single_unresolved(row):
    cl = row.get("classification") or {}
    kind = cl.get("kind", "")
    status = (row.get("status") or {}).get("primary")
    return ("unresolved" in kind or
            status in ("budget_exhausted", "unsupported", "engine_error"))


def classify_pairs(pair_rows, single_rows):
    singles = {r["code"]: r for r in single_rows}
    out = []
    for p in pair_rows:
        a, b = p["code"], p["partner"]
        ra, rb = singles.get(a, {}), singles.get(b, {})
        sa, sb = ra.get("classification") or {}, rb.get("classification") or {}
        usage = p.get("usage") or {}
        if p["criteria"]["extension"]:
            if sa.get("single_extension_empty") or sb.get("single_extension_empty"):
                kind = "single_card_equivalent"
            elif _single_unresolved(ra) or _single_unresolved(rb):
                kind = "pair_extension_single_unresolved"
            elif sa.get("hand_cost_used") or sb.get("hand_cost_used"):
                kind = "pair_with_hand_cost"
            elif usage.get("filler_participated"):
                kind = "pair_with_generic_hand_cost"
            else:
                kind = "specific_pair_start"
        else:
            kind = "pair_no_extension"
        out.append({
            "a": a, "b": b, "a_name": p["name"], "b_name": p["partner_name"],
            "kind": kind, "status": p["status"],
            "a_single_status": (ra.get("status") or {}).get("primary"),
            "b_single_status": (rb.get("status") or {}).get("primary"),
            "a_single_kind": sa.get("kind"), "b_single_kind": sb.get("kind"),
            "criteria": p["criteria"],
            "filler_participated": bool(usage.get("filler_participated")),
            "uses_deck": bool(usage.get("uses_deck")),
            "normal_summoned": usage.get("normal_summons", []),
            "best": p["best"],
        })
    return out
