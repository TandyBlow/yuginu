"""R25.8 event classification over real ocgcore traces.

Raw fields: chain_activate{code,controller,desc_code,desc_index};
chain_negated/chain_disabled/chain_solved carry payload = hex chain-link
index (1-based). summoning/spsummoning carry code; summoned/spsummoned do not.
"""
from collections import Counter

from experiments.circular_v2.r258.events_summons import classify_summons

META_EVENTS = {"chain_activate", "chain_negated", "chain_disabled",
               "chain_solved", "chain_end"}


def _payload_index(e):
    p = e.get("payload")
    if not p:
        return None
    try:
        b = bytes.fromhex(str(p))
        return int.from_bytes(b, "little") if b else None
    except Exception:
        return None


def _br(code, controller, link):
    return {"code": int(code or 0), "controller": controller, "link": link}


def _next_link(chain, target):
    try:
        i = chain.index(target)
    except ValueError:
        return None
    if i + 1 >= len(chain):
        return None
    nxt = chain[i + 1]
    return _br(nxt["code"], nxt["controller"], nxt["link"])


def _classify_link(link):
    if link["negated_activation"]:
        return "activation_negated"
    if link["negated_effect"]:
        return "effect_negated"
    if link["resolved"]:
        return ("resolved_with_changes" if link["resolution_events"]
                else "resolved_no_observable_change")
    return "unresolved"


def classify(raw_events):
    events = list(raw_events or ())
    chains, cur = [], None
    resolving = None
    for idx, e in enumerate(events):
        k = e.get("kind")
        if k == "chain_activate":
            if cur is None:
                cur = []
                chains.append(cur)
            cur.append({"link": len(cur) + 1, "code": int(e.get("code") or 0),
                        "controller": e.get("controller"),
                        "desc_code": e.get("desc_code"),
                        "desc_index": e.get("desc_index"), "event_idx": idx,
                        "negated_activation": False, "negated_effect": False,
                        "resolved": False, "resolution_idx": None,
                        "resolution_events": [], "negated_activation_by": None,
                        "negated_effect_by": None})
            resolving = None
            continue
        if k in ("chain_negated", "chain_disabled", "chain_solved"):
            link_no = _payload_index(e)
            target = None
            if cur and link_no and 1 <= link_no <= len(cur):
                target = cur[link_no - 1]
            if target is None and cur:
                target = cur[-1]
            if k == "chain_negated" and target is not None:
                target["negated_activation"] = True
                target["negated_activation_by"] = _next_link(cur, target)
            elif k == "chain_disabled" and target is not None:
                target["negated_effect"] = True
                target["negated_effect_by"] = _next_link(cur, target)
            elif k == "chain_solved" and target is not None:
                target["resolved"] = True
                target["resolution_idx"] = idx
                resolving = target
            continue
        if k == "chain_end":
            resolving = None
            cur = None
            continue
        if resolving is not None and k not in META_EVENTS:
            resolving["resolution_events"].append(k)
    summons = classify_summons(events)
    links = []
    for chain in chains:
        for link in chain:
            link["classification"] = _classify_link(link)
            links.append(link)
    for p in summons:
        if p["result"] == "negated" and not p.get("negated_by"):
            mi = p.get("move_idx", 10**9)
            cand = [l for l in links if l["event_idx"] < mi and
                    l["code"] != p["code"] and
                    (l["resolution_idx"] is None or l["resolution_idx"] >= mi)]
            if cand:
                last = max(cand, key=lambda l: l["event_idx"])
                p["negated_by"] = _br(last["code"], last["controller"],
                                      last["link"])
    neg = {
        "activation_negated": any(l["negated_activation"] for l in links),
        "effect_negated": any(l["negated_effect"] for l in links),
        "summon_negated": any(p["kind"] == "normal" and
                              p["result"] == "negated" for p in summons),
        "special_summon_negated": any(p["kind"] == "special" and
                                      p["result"] == "negated"
                                      for p in summons),
        "negator_codes": sorted({l["negated_activation_by"]["code"]
                                 for l in links
                                 if l["negated_activation_by"]} |
                                {l["negated_effect_by"]["code"] for l in links
                                 if l["negated_effect_by"]} |
                                {p["negated_by"]["code"] for p in summons
                                 if p.get("negated_by")}),
        "negated_codes": sorted({l["code"] for l in links
                                 if l["negated_activation"] or
                                 l["negated_effect"]} |
                                {p["code"] for p in summons
                                 if p["result"] == "negated"}),
        "links": links}
    return {"links": links, "summons": summons, "negations": neg,
            "counts": dict(Counter(str(e.get("kind")) for e in events))}
