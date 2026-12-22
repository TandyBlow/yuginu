"""Selection helpers for the strict abstract-plan executor."""
from .guide import (choice_codes, desc_of, effect_for, kind_of, parse_label,
                    primary_match)


def wanted_sequence(step):
    """Ordered card codes the engine should ask to select for this step."""
    op = step.get("op")
    if op in ("synchro", "xyz", "link"):
        return [int(x) for x in step.get("materials") or ()]
    if op == "normal_summon":
        return [int(x) for x in step.get("tribute_codes") or ()]
    if op == "special_summon":
        out = []
        if step.get("cost") is not None:
            out.append(int(step["cost"]))
        if step.get("target") is not None:
            out.append(int(step["target"]))
        return out
    if op == "self_summon":
        out = []
        if step.get("cost") is not None:
            out.append(int(step["cost"]))
        out.append(int(step.get("actor", step.get("target", 0)) or 0))
        return out
    if step.get("target") is not None:
        return [int(step["target"])]
    return []


def choose_card(legal, prompt_name, pending, facts):
    if not pending:
        return None, "card_selection_without_pending_step"
    step = pending["step"]
    if "remaining" not in pending:
        pending["remaining"] = wanted_sequence(step)
        pending["selected"] = []
    remaining = list(pending["remaining"])
    if not remaining:
        # Keep the last target available for repeated prompts.
        remaining = wanted_sequence(step)
    if prompt_name == "SELECT_SUM":
        cands = []
        for c in legal:
            codes = choice_codes(c)
            matched = _match_multiset(codes, remaining)
            if matched:
                cands.append((len(matched), len(codes), c, matched))
        if not cands:
            return None, "select_sum_no_matching_material"
        cands.sort(key=lambda x: (-x[0], x[1], x[2].get("label", "")))
        _n, _m, choice, matched = cands[0]
        for code in matched:
            if code in pending["remaining"]:
                pending["remaining"].remove(code)
        pending["selected"] = pending.get("selected", []) + matched
        return choice, None
    best = None
    for c in legal:
        codes = choice_codes(c)
        matched = _match_multiset(codes, remaining)
        if not matched:
            continue
        # Cost steps must not consume the target; exact one-token match first.
        exact_target = 1 if len(codes) == 1 and len(matched) == 1 else 0
        key = (-len(matched), -exact_target, c.get("label", ""))
        if best is None or key < best[0]:
            best = (key, c, matched)
    if best is None:
        return None, "card_selection_target_unavailable"
    _k, choice, matched = best
    code = matched[0]
    if code in pending["remaining"]:
        pending["remaining"].remove(code)
    pending["selected"] = pending.get("selected", []) + [code]
    return choice, None


def _match_multiset(codes, remaining):
    left = list(remaining)
    out = []
    for code in codes:
        if code in left:
            left.remove(code)
            out.append(code)
    return out


def choose_place(legal, step):
    if not step:
        return legal[0] if legal else None, "place_without_step"
    want_loc = 4
    zone = step.get("zone")
    if step.get("op") in ("place_zone", "activate_szone", "set_szone"):
        want_loc = 8
        zone = step.get("szone_seq", zone)
    exact, loc_hit, loc_noncenter = [], [], []
    for c in legal:
        pl = parse_label(c["label"]).get("place")
        if not pl:
            continue
        _pl, loc, seq = pl
        if loc == want_loc and (zone is None or seq == zone):
            exact.append(c)
        if loc == want_loc:
            loc_hit.append(c)
            if seq != 2:
                loc_noncenter.append(c)
    if exact:
        return exact[0], None
    if loc_hit:
        choice = loc_noncenter[0] if loc_noncenter else loc_hit[0]
        return choice, f"place_zone_fallback:wanted={zone},got={choice['label']}"
    return None, "place_zone_unavailable"


def choose_position(legal, step):
    want = int((step or {}).get("position", 1) or 1)
    labels = {c["label"]: c for c in legal}
    if want == 4 and "position:4" in labels:
        return labels["position:4"], None
    if "position:1" in labels:
        return labels["position:1"], None
    chosen = legal[0] if legal else None
    if chosen is None:
        return None, "position_unavailable"
    note = None if want == 1 else f"position_fallback:wanted={want},got={chosen['label']}"
    return chosen, note


def match_idle(legal, plan, cursor, facts):
    if cursor >= len(plan):
        return None, None, None
    step = plan[cursor]
    hits = [c for c in legal if primary_match(c["label"], step, facts)]
    if not hits:
        return None, None, None
    hits.sort(key=lambda c: c.get("label", ""))
    return cursor, step, hits[0]


def match_effectyn(legal, plan, cursor, facts):
    yes_choices = [c for c in legal if c["label"].startswith("yes:")]
    for c in yes_choices:
        info = parse_label(c["label"])
        for i in range(cursor, min(len(plan), cursor + 8)):
            st = plan[i]
            if int(st.get("actor", 0) or 0) != info["code"]:
                continue
            k = kind_of(st, facts)
            if i > cursor and k not in ("trigger_optional", "trigger_forced",
                                        "trigger"):
                continue
            if k in ("trigger_optional", "trigger_forced", "trigger", "quick",
                     "activate", ""):
                if st.get("op") == "recover" or st.get("effect_id") is not None:
                    return i, st, c
    for c in legal:
        if c["label"].startswith("no"):
            return None, None, c
    return None, None, legal[0] if legal else None


def match_chain(legal, plan, cursor, facts):
    best = None
    for c in legal:
        lab = c["label"]
        if not lab.startswith("chain:"):
            continue
        for i in range(cursor, min(len(plan), cursor + 12)):
            st = plan[i]
            if not (st.get("op") in ("search", "recover", "place_zone",
                                     "level_change", "special_summon",
                                     "self_summon", "send_to_grave")):
                continue
            if st.get("effect_id") is None:
                continue
            k = kind_of(st, facts)
            if k not in ("quick", "trigger_optional", "trigger_forced"):
                continue
            if i > cursor and k == "quick":
                continue
            info = parse_label(lab)
            if info["code"] != int(st.get("actor", -1)):
                continue
            d = desc_of(st, facts)
            if info["desc_idx"] is not None and d is not None and \
                    int(info["desc_idx"]) != int(d):
                continue
            key = (i, lab)
            if best is None or key < best[0]:
                best = (key, i, st, c)
            break
    if best is not None:
        return best[1], best[2], best[3]
    for c in legal:
        if c["label"] == "no_chain":
            return None, None, c
    return None, None, None
