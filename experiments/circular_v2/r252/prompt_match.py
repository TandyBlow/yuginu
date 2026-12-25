"""Prompt-label matching helpers for real-engine plan replay."""
import re

ZONE_BY_NAME = {"DECK": 1, "HAND": 2, "MZONE": 4, "SZONE": 8,
                "GRAVE": 16, "REMOVED": 32, "EXTRA": 64, "FZONE": 128}
_CARD_RE = re.compile(r"c(\d+)@p\d+:(\d+)")
_COMBO_RE = re.compile(r"c(\d+)@p\d+:(\d+)")


def label_cards(label):
    return [(int(a), int(b)) for a, b in _CARD_RE.findall(label)]


def _prefix(label):
    return label.split(":", 1)[0]


def find_prefix_card(raw, prefixes, cid):
    cid = int(cid)
    for pref in prefixes:
        for c in raw:
            parts = c["label"].split(":")
            if parts[0] == pref and len(parts) > 1 and parts[1] == f"c{cid}":
                return c
    return None


def find_chain(raw, cid):
    cid = f"c{int(cid)}"
    for c in raw:
        parts = c["label"].split(":")
        if parts[0] == "chain" and cid in parts[2:]:
            return c
    return None


def find_effectyn(raw, cid, yes=True):
    cid = f"c{int(cid)}"
    want = "yes" if yes else "no"
    for c in raw:
        parts = c["label"].split(":")
        if parts[0] == want and len(parts) > 1 and parts[1] == cid:
            return c
    return None


def find_card(raw, cid, zone=None):
    cid = int(cid)
    for c in raw:
        cards = label_cards(c["label"])
        for code, z in cards:
            if code == cid and (zone is None or z == int(zone)):
                return c
        if not cards:
            for x in c.get("cards", ()):
                if isinstance(x, dict) and x.get("code") == cid:
                    return c
    return None


def find_multi(raw, cids):
    want = sorted(int(x) for x in cids)
    for c in raw:
        got = sorted(code for code, _ in label_cards(c["label"]))
        if got == want:
            return c
    return None


def choose_pass(raw):
    for pref in ("no_chain", "cancel", "to_ep", "finish"):
        for c in raw:
            if c["label"] == pref or c["label"].startswith(pref + ":"):
                return c
    return None


def choose_first(raw, prefixes):
    for pref in prefixes:
        for c in raw:
            if _prefix(c["label"]) == pref:
                return c
    return None


def step_requirements(step):
    reqs = []
    for cost in step.get("costs") or ():
        cid = cost.get("cid", cost.get("card"))
        if cid is not None:
            reqs.append({"kind": "cost", "cid": int(cid),
                         "zone": ZONE_BY_NAME.get(cost.get("zone"))})
    for t in step.get("targets") or ():
        reqs.append({"kind": "target", "cid": int(t), "zone": None})
    if step.get("op") == "xyz_summon":
        reqs.append({"kind": "materials",
                     "cids": [int(x) for x in step.get("materials") or ()]})
    for s in step.get("search") or ():
        reqs.append({"kind": "search", "cid": int(s), "zone": 1})
    return reqs


def main_label(step, raw):
    op = step.get("op")
    cid = step.get("card") if op != "xyz_summon" else step.get("target")
    if cid is None:
        return None
    if op == "normal_summon":
        return find_prefix_card(raw, ("summon",), cid)
    if op == "xyz_summon":
        return find_prefix_card(raw, ("spsummon",), cid)
    if op in ("activate", "trigger"):
        return find_prefix_card(raw, ("activate", "spsummon"), cid)
    return None
