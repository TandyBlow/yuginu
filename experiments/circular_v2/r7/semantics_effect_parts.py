"""Selection/filter helpers for extracting effect semantics."""
import re

from .semantics_ast import find_calls, referenced_funcs
from .semantics_lua import analyze_filter_text

SELECT_CALLS = ("Duel.SelectMatchingCard", "Duel.IsExistingMatchingCard",
                "Duel.SelectTarget", "Duel.IsExistingTarget",
                "Duel.GetMatchingGroup", "Duel.SelectCard")
PROD_LOCS = {"LOCATION_DECK", "LOCATION_HAND", "LOCATION_GRAVE",
             "LOCATION_REMOVED"}


def _selection_facts(text, funcs):
    calls = []
    for fn, args, pos in find_calls(text, SELECT_CALLS):
        locs, filter_texts = [], []
        for a in args:
            locs.extend(re.findall(r"LOCATION_[A-Z]+", a))
            for ref in referenced_funcs([a], funcs):
                filter_texts.append(funcs[ref])
            if "TYPE_" in a or "Is" in a:
                filter_texts.append(a)
        filt = analyze_filter_text("\n".join(filter_texts))
        filt.pop("raw_text", None)
        calls.append({"call": fn, "locations": sorted(set(locs)),
                      "filter": filt, "pos": pos})
    return calls


def _pick_prod_selection(actions, calls):
    if not calls:
        return None
    if "place_zone" in actions:
        for c in calls:
            if set(c["locations"]) & {"LOCATION_DECK", "LOCATION_HAND"}:
                if c["call"].startswith(("Duel.Select", "Duel.Get")):
                    return c
    if "special_summon" in actions:
        cand = [c for c in calls
                if set(c["locations"]) & PROD_LOCS and
                not (set(c["locations"]) & {"LOCATION_ONFIELD", "LOCATION_MZONE"})]
        for c in reversed(cand):
            if c["call"].startswith(("Duel.Select", "Duel.Get")):
                return c
        if cand:
            return cand[-1]
    if "to_hand" in actions:
        for c in calls:
            if "LOCATION_DECK" in c["locations"] and \
                    c["call"].startswith(("Duel.Select", "Duel.Get")):
                return c
    return None


def _cost_selection(calls):
    for c in calls:
        if c["call"].startswith(("Duel.Select", "Duel.Get")):
            return c
    return calls[0] if calls else None


def _kind(types):
    if any("IGNITION" in t for t in types):
        return "ignition"
    if any("QUICK_O" in t for t in types):
        return "quick"
    if any("TRIGGER_O" in t for t in types):
        return "trigger_optional"
    if any("TRIGGER_F" in t for t in types):
        return "trigger_forced"
    if any("TYPE_ACTIVATE" in t for t in types):
        return "activate"
    if any("CONTINUOUS" in t for t in types):
        return "continuous"
    if any("TYPE_FIELD" in t for t in types):
        return "field"
    return "other"


def _source_locations(kind, ranges, role_texts, event):
    if ranges:
        return sorted({r for r in ranges if r.startswith("LOCATION_")})
    if kind.startswith("trigger") or kind == "quick":
        cond = role_texts.get("condition", "") + role_texts.get("target", "")
        if "EVENT_BE_MATERIAL" in (event or "") or "LOCATION_GRAVE" in cond:
            return ["LOCATION_GRAVE"]
        return ["LOCATION_MZONE"]
    if kind in ("ignition", "continuous", "other"):
        return ["LOCATION_MZONE"]
    return []
