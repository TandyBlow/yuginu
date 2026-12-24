"""Novelty banks and abstract effect/transition signatures for exploration."""
from . import op_model as OM

TYPE_BY_LOC = {1: "deck", 2: "hand", 4: "mzone", 8: "szone", 16: "grave",
               32: "removed", 64: "extra", 128: "fzone"}


def empty_bank():
    return {"effects": set(), "transitions": set(), "states": set(),
            "targets": set()}


def export_bank(bank):
    return {k: sorted(bank.get(k) or []) for k in
            ("effects", "transitions", "states", "targets")}


def import_bank(data):
    b = empty_bank()
    for k in b:
        b[k] = set(data.get(k) or [])
    return b


def merge_bank(dst, src):
    for k in ("effects", "transitions", "states", "targets"):
        dst.setdefault(k, set()).update(src.get(k) or [])
    return dst


def _feat_for(ctx, code):
    if not ctx or code is None:
        return {}
    try:
        return (ctx.own_deck.get("features") or {}).get(code) or {}
    except Exception:
        return {}


def _semantic_prov(feat):
    provs = feat.get("provisions") or []
    keep = []
    for p in provs:
        s = str(p)
        if s == s.upper() and not any(ch.islower() for ch in s):
            continue
        keep.append(s)
    return tuple(sorted(set(keep)))


def effect_sig(choice, prompt, ctx=None):
    """Concrete unexecuted-effect identity for activate/chain-like choices."""
    lab = str(choice.get("label", ""))
    parsed = OM.parse_label(lab, prompt)
    if parsed["type"] not in ("activate", "chain"):
        return None
    code = parsed.get("code")
    return f"{parsed['type']}:{code}:{parsed.get('desc')}"


def transition_sig(choice, prompt, ctx=None):
    """Abstract resource-transition class (provisions + source zone)."""
    lab = str(choice.get("label", ""))
    parsed = OM.parse_label(lab, prompt)
    t = parsed["type"]
    if t in ("no_chain", "to_bp", "to_ep", "to_m2", "finish", "cancel",
             "place", "select_place", "position", "select_position"):
        return None
    code = parsed.get("code")
    loc = parsed.get("loc")
    if loc is None and parsed.get("cards"):
        loc = parsed["cards"][0].get("location")
    zone = TYPE_BY_LOC.get(loc, "unknown")
    feat = _feat_for(ctx, code)
    provs = _semantic_prov(feat)
    return f"{t}:{zone}:{'+'.join(provs)}"


def add_choice_novelty(bank, choice, prompt, ctx=None):
    es = effect_sig(choice, prompt, ctx)
    if es:
        bank["effects"].add(es)
    ts = transition_sig(choice, prompt, ctx)
    if ts:
        bank["transitions"].add(ts)
    return es, ts


def base_scores(choice, prompt, ctx, targets=None, bank=None):
    """Per-choice novelty flags used by E3-E7 scoring."""
    targets = targets or set()
    bank = bank or empty_bank()
    lab = str(choice.get("label", ""))
    parsed = OM.parse_label(lab, prompt)
    es = effect_sig(choice, prompt, ctx)
    ts = transition_sig(choice, prompt, ctx)
    feat = _feat_for(ctx, parsed.get("code"))
    target_hit = False
    if targets:
        provs = set(_semantic_prov(feat))
        if provs & set(str(t) for t in targets):
            target_hit = True
        for c in choice.get("cards") or []:
            if str(c.get("code")) in targets:
                target_hit = True
        if str(parsed.get("code")) in targets:
            target_hit = True
    return {
        "effect_new": bool(es and es not in bank.get("effects", set())),
        "transition_new": bool(ts and ts not in bank.get("transitions",
                                                         set())),
        "target_hit": target_hit,
        "es": es, "ts": ts,
    }
