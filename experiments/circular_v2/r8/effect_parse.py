"""Selection-call parsing and effect-kind/source helpers."""
import re

from ..r7.semantics_ast import find_calls
from .filters import analyze_filter_text

DOTTED = re.compile(r"\b[A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)+\b")


def dotted_names(text):
    return DOTTED.findall(text or "")


def resolve_func(name, funcs):
    if name in funcs:
        return funcs[name]
    tail = "." + name.rsplit(".", 1)[-1]
    hits = [v for k, v in funcs.items() if k.endswith(tail)]
    return "\n".join(hits) if hits else ""


def resolve_text(text, funcs, _seen=None, _depth=0):
    parts = [text or ""]
    if _depth >= 3:
        return "\n".join(parts)
    seen = set(_seen or ())
    for name in dotted_names(text or ""):
        if name in seen:
            continue
        seen.add(name)
        t = resolve_func(name, funcs)
        if t:
            parts.append(resolve_text(t, funcs, seen, _depth + 1))
    if "function(" in (text or ""):
        parts.append(text)
    return "\n".join(parts)

def slice_labeled(text, label):
    """Keep only the conditional branch selected by a static effect label."""
    if label is None:
        return text or ""
    pat = re.compile(
        r"\bif\s+\(?\s*(\w+)\s*==\s*(\d+)\s*\)?\s+then\b")
    m = pat.search(text or "")
    if not m:
        return text or ""
    var = m.group(1)
    branches = list(re.finditer(
        r"\b(if|elseif)\s+\(?\s*" + re.escape(var) +
        r"\s*==\s*(\d+)\s*\)?\s+then\b", text))
    tail = re.search(r"\belse\b(.*?)\bend\b", text, re.S)
    for i, bm in enumerate(branches):
        if int(bm.group(2)) != int(label):
            continue
        start = bm.end()
        nxt = branches[i + 1].start() if i + 1 < len(branches) else None
        if nxt is None:
            em = re.search(r"\belse\b", text[start:])
            nxt = start + em.start() if em else len(text)
        return text[:m.start()] + text[start:nxt]
    if tail:
        return text[:m.start()] + tail.group(1)
    return text[:m.start()]


def overlay_cost(cost_text, label):
    m = re.search(r"RemoveOverlayCard\(([^)]*)\)", cost_text or "")
    if not m:
        return None
    parts = [x.strip() for x in m.group(1).split(",")]
    vals = []
    for x in parts[:3]:
        if x.isdigit():
            vals.append(int(x))
        elif label is not None and x == "ct":
            vals.append(int(label))
    return max(1, vals[0]) if vals else 1


SELECT_CALLS = ("Duel.SelectMatchingCard", "Duel.IsExistingMatchingCard",
                "Duel.SelectTarget", "Duel.IsExistingTarget",
                "Duel.GetMatchingGroup", "Duel.SelectCard",
                "Duel.SelectMatchingCardGroup", "Duel.CheckReleaseGroup",
                "Duel.SelectReleaseGroup")
PROD_LOCS = {"LOCATION_DECK", "LOCATION_HAND", "LOCATION_GRAVE",
             "LOCATION_REMOVED", "LOCATION_EXTRA"}


def selection_calls(text, funcs, label=None):
    calls = []
    for fn, args, pos in find_calls(text or "", SELECT_CALLS):
        locs = sorted(set(re.findall(r"LOCATION_[A-Z]+", " ".join(args))))
        if "ReleaseGroup" in fn and not locs:
            locs = ["LOCATION_MZONE"]
        pieces = []
        for a in args:
            if re.search(r"(Is[A-Z]|TYPE_|RACE_|ATTRIBUTE_|GetOriginal)", a):
                pieces.append(resolve_text(a, funcs))
            else:
                for name in dotted_names(a):
                    t = resolve_func(name, funcs)
                    if t:
                        pieces.append(t)
        text_f = slice_labeled("\n".join(pieces), label)
        filt = analyze_filter_text(text_f)
        filt.pop("raw_text", None)
        calls.append({"call": fn, "locations": locs, "filter": filt,
                      "pos": pos})
    return calls


def pick_production(actions, calls, self_summon=False):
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
                not (set(c["locations"]) & {"LOCATION_ONFIELD",
                                            "LOCATION_MZONE", "LOCATION_SZONE"})]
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


def pick_cost(calls):
    for c in calls:
        if c["call"].startswith(("Duel.Select", "Duel.Get")):
            return c
    return calls[0] if calls else None


def kind_of(types):
    joined = "+".join(types or ())
    if "EFFECT_TYPE_IGNITION" in joined:
        return "ignition"
    if "EFFECT_TYPE_QUICK_O" in joined:
        return "quick"
    if "EFFECT_TYPE_TRIGGER_O" in joined:
        return "trigger_optional"
    if "EFFECT_TYPE_TRIGGER_F" in joined:
        return "trigger_forced"
    if "EFFECT_TYPE_ACTIVATE" in joined:
        return "activate"
    if "EFFECT_TYPE_CONTINUOUS" in joined:
        return "continuous"
    if "EFFECT_TYPE_FIELD" in joined:
        return "field"
    return "other"


def source_locations(kind, ranges, cond_text, event):
    if ranges:
        return sorted(set(ranges))
    if kind.startswith("trigger") or kind == "quick":
        if event == "EVENT_BE_MATERIAL" or "LOCATION_GRAVE" in cond_text:
            return ["LOCATION_GRAVE"]
        if "LOCATION_HAND" in cond_text:
            return ["LOCATION_HAND"]
        return ["LOCATION_MZONE"]
    if kind in ("ignition", "continuous", "other", "field"):
        return ["LOCATION_MZONE"]
    return []
