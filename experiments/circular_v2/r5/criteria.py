"""Fixed expansion criteria, status taxonomy, and terminal summaries."""

FOUND = "found"
EXHAUSTED = "exhausted_no_solution"
BUDGET = "budget_exhausted"
UNSUPPORTED = "unsupported"
ERROR = "engine_error"


def criteria_of(features):
    """Verifiable criteria; frozen before all comparison experiments."""
    if not features:
        return {"touch": False, "extension": False, "board": False}
    acts = features.get("activation_count", 0)
    extra = features.get("extra_summon_count", 0)
    revive = features.get("revive_count", 0)
    search = features.get("search_count", 0)
    hand_ss = features.get("hand_summon_count", 0)
    draws = features.get("draw_count", 0)
    field = features.get("field_monsters", 0)
    szone = features.get("szone_count", 0)
    accessed = features.get("distinct_cards_accessed", 0)
    touch = acts >= 1 or field >= 1 or szone >= 1
    movement = extra + revive + search + hand_ss + draws
    extension = (acts >= 2 and
                 (movement >= 1 or field >= 2 or szone >= 1 or accessed >= 2))
    # Secondary: extension backed by actual deck/extra access or resource flow.
    resource_extension = acts >= 2 and (movement >= 1 or accessed >= 1)
    board = (acts >= 2 and field + szone >= 2)
    return {"touch": bool(touch), "extension": bool(extension),
            "resource_extension": bool(resource_extension),
            "board": bool(board)}


def resource_extension_of_best(best):
    """Works on new and pre-annotated stored terminal summaries."""
    if not best:
        return False
    c = best.get("criteria") or {}
    if "resource_extension" in c:
        return bool(c["resource_extension"])
    acts = best.get("activation_count") or 0
    move = sum(best.get(k) or 0 for k in (
        "search_count", "extra_summon_count", "revive_count", "draw_count",
        "hand_summon_count", "distinct_cards_accessed"))
    return acts >= 2 and move >= 1


def terminal_features(term):
    return term.get("features") or {}


def visible_counts(snap, self_player=0):
    if snap is None:
        return None
    opp = 1 - self_player
    zs = snap["zones"][str(self_player)]
    zo = snap["zones"][str(opp)]
    self_field = (len(zs.get("mzone", ())) + len(zs.get("szone", ()))
                  + len(zs.get("fzone", ())))
    opp_field = (len(zo.get("mzone", ())) + len(zo.get("szone", ()))
                 + len(zo.get("fzone", ())))
    self_hand = len(zs.get("hand", ()))
    opp_hand = len(zo.get("hand", ()))
    return {"self_hand": self_hand, "self_field": self_field,
            "opp_hand": opp_hand, "opp_field": opp_field,
            "value": self_hand + self_field - opp_hand - opp_field}


def terminal_summary(term, self_player=0):
    f = terminal_features(term)
    snap = term.get("snapshot")
    out = {
        "termination": term.get("termination"),
        "reason": term.get("reason"),
        "depth": term.get("depth"),
        "prefix_len": term.get("prefix_len"),
        "prefix_sha256": term.get("prefix_sha256"),
        "criteria": criteria_of(f),
        "activation_count": f.get("activation_count"),
        "field_monsters": f.get("field_monsters"),
        "field_codes": list(f.get("field_codes") or ()),
        "szone_codes": list(f.get("szone_codes") or ()),
        "grave_codes": list(f.get("grave_codes") or ()),
        "removed_codes": list(f.get("removed_codes") or ()),
        "overlay_codes": list(f.get("overlay_codes") or ()),
        "hand_count": f.get("hand_count"),
        "hand_codes": list(f.get("hand_codes") or ()),
        "extra_codes": list(f.get("extra_codes") or ()),
        "search_count": f.get("search_count"),
        "extra_summon_count": f.get("extra_summon_count"),
        "revive_count": f.get("revive_count"),
        "hand_summon_count": f.get("hand_summon_count"),
        "szone_count": f.get("szone_count"),
        "draw_count": f.get("draw_count"),
        "normal_summon_available": f.get("normal_summon_available"),
        "distinct_cards_accessed": f.get("distinct_cards_accessed"),
        "opponent_activation_count": f.get("opponent_activation_count"),
        "lp": f.get("lp"),
        "activated": [list(x) for x in (f.get("activated") or ())],
        "available_actions": list(term.get("available_actions") or []),
    }
    if snap is not None:
        out["visible"] = visible_counts(snap, self_player)
    return out


def classify_search(stats, terminals, criterion="extension"):
    hit = any(criteria_of(t.get("features")).get(criterion) for t in terminals)
    budget_hit = bool(stats.get("budget")) or bool(stats.get("unexplored_children"))
    blocked = stats.get("blocked_states", 0)
    errors = stats.get("error_states", 0)
    if hit:
        primary = FOUND
    elif budget_hit:
        primary = BUDGET
    elif blocked:
        primary = UNSUPPORTED
    elif errors:
        primary = ERROR
    else:
        primary = EXHAUSTED
    return {
        "primary": primary, "found": hit, "criterion": criterion,
        "confirmed_failure": (not hit and primary == EXHAUSTED),
        "budget_hit": budget_hit, "blocked_states": blocked,
        "error_states": errors,
        "budget": list(stats.get("budget", [])),
    }


def best_terminal(terminals, criterion="extension"):
    best, best_key = None, None
    for t in terminals:
        f = terminal_features(t)
        c = criteria_of(f)
        key = (int(c.get(criterion, False)), int(c["board"]), int(c["touch"]),
               f.get("activation_count", 0),
               (f.get("field_monsters", 0) + f.get("szone_count", 0)),
               f.get("distinct_cards_accessed", 0),
               -(t.get("prefix_len") or 10**9))
        if best_key is None or key > best_key:
            best, best_key = t, key
    return best


def summarize_search(res, criterion="extension"):
    stats = res["stats"]
    terms = res.get("terminals", ())
    best = best_terminal(terms, criterion)
    return {
        "status": classify_search(stats, terms, criterion),
        "nodes": stats.get("nodes_explored"),
        "decisions": stats.get("decisions"),
        "elapsed_sec": stats.get("elapsed_sec"),
        "fresh_sessions": stats.get("fresh_sessions"),
        "terminals": len(terms),
        "best": terminal_summary(best) if best else None,
        "criteria_counts": {
            k: sum(1 for t in terms if criteria_of(t.get("features")).get(k))
            for k in ("touch", "extension", "resource_extension", "board")
        },
    }
