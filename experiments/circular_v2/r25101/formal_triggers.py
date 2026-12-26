"""Structured trigger matching and pending-trigger windows (P4)."""
from functools import lru_cache

from experiments.circular_v2.r25101 import events as EVM
from experiments.circular_v2.r2510 import forward_rules as FR

_MARKERS = ("的场合", "时，", "时：", "时才能", "时发动", "时也可以", "时，可以")
_EVENT_KEYS = {
    "TO_GRAVE": ("送去墓地", "被送去", "送入墓地", "丢弃"),
    "DESTROYED": ("破坏",),
    "SPSUMMON_SUCCESS": ("特殊召唤", "召唤"),
    "SUMMON_SUCCESS": ("召唤",),
    "NORMAL_SUMMONED": ("召唤",),
    "FLIP_SUMMON_SUCCESS": ("反转召唤",),
    "TO_HAND": ("加入手卡", "回到手卡"),
    "RELEASED": ("解放",),
    "FUSION_SUMMONED": ("融合召唤",),
}


@lru_cache(maxsize=8192)
def trigger_clause(txt, events=()):
    """Restrict trigger matching to trigger-marker lines of a card."""
    lines = [ln.strip() for ln in (txt or "").replace("\r", "\n").split("\n")
             if ln.strip()]
    picked = [ln for ln in lines if any(m in ln for m in _MARKERS)]
    if len(picked) > 1 and events:
        keys = tuple(k for ev in events for k in _EVENT_KEYS.get(ev, ()))
        sub = [ln for ln in picked if any(k in ln for k in keys)]
        if sub:
            picked = sub
    return "\n".join(picked) if picked else (txt or "")


def event_matches(st, cid, act, ev, is_last=True):
    kinds = set(act.get("events") or ())
    k = ev.get("kind")
    if not (k in kinds or
            (k == "SPSUMMON_SUCCESS" and "SUMMON_SUCCESS" in kinds) or
            (k == "NORMAL_SUMMONED" and "SUMMON_SUCCESS" in kinds)):
        return False
    txt = trigger_clause(act.get("text") or "", tuple(sorted(kinds)))
    if k in ("TO_GRAVE", "DESTROYED"):
        if "丢弃" in txt:
            if not ev.get("discard"):
                return False
            if "被效果" in txt and not ev.get("by_effect"):
                return False
        if "从手卡" in txt and ev.get("from_zone") != "HAND":
            return False
        if "从卡组" in txt and ev.get("from_zone") != "DECK":
            return False
        if "从场上" in txt and ev.get("from_zone") not in (
                "FIELD", "MZONE", "ONFIELD"):
            return False
        if "场上的" in txt and "丢弃" not in txt and \
                ev.get("from_zone") not in ("FIELD", "MZONE", "ONFIELD"):
            return False
        if "破坏" in txt and "破坏以外" not in txt and \
                not ev.get("destroy"):
            return False
        if "作为素材" in txt and not ev.get("material"):
            return False
        if "被效果" in txt and "丢弃" not in txt and not ev.get("by_effect"):
            return False
    if k in ("SUMMON_SUCCESS", "SPSUMMON_SUCCESS", "NORMAL_SUMMONED"):
        if "融合召唤" in txt and not ev.get("fusion"):
            return False
        if "通常召唤" in txt and not (ev.get("normal") or
                                     k == "NORMAL_SUMMONED"):
            return False
        if "特殊召唤" in txt and "召唤·特殊召唤" not in txt and \
                "通常召唤" not in txt and "召唤或者特殊召唤" not in txt:
            if not (k == "SPSUMMON_SUCCESS" or ev.get("token") or
                    ev.get("fusion")):
                return False
    if act.get("self_trigger") and ev.get("cid") != int(cid):
        return False
    if act.get("field_event") and ev.get("cid") is None:
        return False
    if (act.get("kind") == "trigger_optional" or
            act.get("tkind") == "trigger_optional") and \
            ("时，" in txt or "时," in txt) and "场合" not in txt and \
            not is_last:
        return False
    return True


def match_trigger_formal(st, cid, act, events=None):
    evs = st.get("events") if events is None else events
    out = []
    for i, ev in enumerate(evs or ()):
        if event_matches(st, cid, act, ev, i == len(evs) - 1):
            out.append(i)
    return out


def legal_trigger(st, pool, cid, act, opts, ev, is_last):
    if act.get("tkind") in (None, "unsupported_trigger"):
        return None
    if not act.get("moves") and not act.get("fusion"):
        return None
    if "互相连接" in (act.get("text") or ""):
        return None
    if act.get("external") and not opts.get("allow_external"):
        return None
    if not FR._hopt_ok(st, act):
        return None
    for grp in act.get("reqs") or ():
        if any((cl.get("owner") or "self") == "unknown" for cl in grp):
            return None
    if not FR.reqs_ok(st, pool, cid, act, opts):
        return None
    srcs = FR._src_zones(st, cid, act)
    if not srcs:
        return None
    if not event_matches(st, cid, act, ev, is_last):
        return None
    return srcs[0]


def pending_after(ns, pool, opts, new_events, remaining=()):
    entries = []
    for p in remaining:
        act = next((a for a in pool.actions(p["cid"])
                    if a.get("eid") == p.get("eid")), None)
        if act is None:
            continue
        src = legal_trigger(ns, pool, p["cid"], act, opts, p["event"],
                            p.get("is_last", True))
        if src is not None:
            entries.append(dict(p, src=src))
    seen = {(p["cid"], p["eid"], (p.get("event") or {}).get("_seq"))
            for p in entries}
    zones = set(ns["hand"]) | set(ns["field"]) | set(ns["grave"]) | \
        set(ns["banished"]) | set(ns["szone"])
    for cid in sorted(zones):
        for act in pool.actions(cid):
            eid = act.get("eid")
            if act.get("tkind") in (None, "unsupported_trigger"):
                continue
            if act.get("external") and not opts.get("allow_external"):
                continue
            if not (act.get("moves") or act.get("fusion")):
                continue
            if not FR._hopt_ok(ns, act):
                continue
            if not FR.reqs_ok(ns, pool, cid, act, opts):
                continue
            srcs = FR._src_zones(ns, cid, act)
            if not srcs:
                continue
            for i, ev in enumerate(new_events):
                key = (int(cid), eid, ev.get("_seq"))
                if key in seen:
                    continue
                if event_matches(ns, cid, act, ev, i == len(new_events) - 1):
                    entries.append({
                        "cid": int(cid), "eid": eid,
                        "forced": act.get("kind") == "trigger_forced",
                        "event": dict(ev), "is_last": i == len(new_events) - 1,
                        "src": srcs[0]})
                    seen.add(key)
    entries.sort(key=lambda p: (
        (p.get("event") or {}).get("_seq", 0), p["cid"], str(p["eid"])))
    return entries


def normalize_new_events(ns, start):
    return EVM.normalize_state_events(ns, start)
