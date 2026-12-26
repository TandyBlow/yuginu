"""Summon outcome classification from raw ocgcore events."""
LOC = {"deck": 1, "hand": 2, "mzone": 4, "szone": 8, "grave": 16,
       "removed": 32, "extra": 64}


def _loc(info):
    return int((info or {}).get("location") or (info or {}).get("loc") or 0)


def _loc_name(v):
    for k, val in LOC.items():
        if val == v:
            return k
    return str(v)


def classify_summons(events):
    out, pending = [], []
    for idx, e in enumerate(events or ()):
        k = e.get("kind")
        if k in ("summoning", "spsummoning"):
            pending.append({"kind": "normal" if k == "summoning" else "special",
                            "code": int(e.get("code") or 0), "event_idx": idx,
                            "result": "pending", "negated_by": None,
                            "move_to": None})
        elif k in ("summoned", "spsummoned"):
            for p in pending:
                if p["result"] == "pending":
                    p["result"] = "succeeded"
            out.extend(pending)
            pending = []
        elif k == "move":
            code = int(e.get("code") or 0)
            frm, to = e.get("from") or {}, e.get("to") or {}
            for p in pending:
                if p["result"] == "pending" and p["code"] == code:
                    if _loc(to) == LOC["mzone"]:
                        p["result"] = "succeeded"
                    elif _loc(frm) == LOC["mzone"] and _loc(to) in (
                            LOC["grave"], LOC["removed"], LOC["hand"],
                            LOC["deck"], LOC["extra"]):
                        p["result"] = "negated"
                        p["move_to"] = _loc_name(_loc(to))
                        p["move_idx"] = idx
    for p in pending:
        if p["result"] == "pending":
            p["result"] = "unconfirmed"
    out.extend(pending)
    return out
