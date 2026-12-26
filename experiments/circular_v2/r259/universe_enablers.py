"""Pool cards that can enable a target card (split for module size)."""
import hashlib


def _h(*parts):
    raw = ":".join(str(p) for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def enabled_by(index, target):
    """Pool cards whose actions can feed target's trigger/zone requirements."""
    tf = index.feat.get(target) or {}
    need_zones = set()
    for a in tf.get("actions") or ():
        if a.get("tkind") == "grave":
            need_zones.add("TO_GRAVE")
        if a.get("tkind") == "summon":
            need_zones.add("SUMMON_SUCCESS")
        if a.get("tkind") == "event":
            for e in a.get("events") or ():
                need_zones.add(str(e))
    out = []
    for cid in index.main:
        if cid == target:
            continue
        for a in index.feat[cid]["actions"]:
            for mv in a.get("moves") or ():
                op = str(mv.get("op"))
                flt = mv.get("filter") or {}
                if not index.matches(target, flt):
                    continue
                if op in ("search", "to_hand") and "TO_HAND" in need_zones:
                    out.append((cid, op))
                if op in ("send_to_grave", "discard", "discard_effect"):
                    if "TO_GRAVE" in need_zones or "any" in need_zones:
                        out.append((cid, op))
                if op in ("summon_deck", "revive", "summon_from_hand",
                          "special_summon_other"):
                    out.append((cid, op))
                if op == "search":
                    out.append((cid, op))
    for a in tf.get("actions") or ():
        for grp in a.get("reqs") or ():
            for cl in grp:
                flt = cl.get("filter") or {}
                if cl.get("role") == "condition" and flt:
                    for c in index.query(flt, main=True, extra=False)[:12]:
                        if c != target:
                            out.append((c, "identity"))
    uniq = {}
    for c, op in out:
        uniq.setdefault(c, op)
    return sorted(uniq.items(), key=lambda kv: (_h(index.name, "en", target, kv[0])))
