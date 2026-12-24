"""Supply/trigger/cost wrappers and token/clone helpers."""
from experiments.circular_v2.r23 import demands as DM
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import matching as M
from experiments.circular_v2.r23 import state as ST

from .patch_sem import _semantics
from .patch_state import _ORIG


def _apply_one_wrap(state, eff, src, s, cap):
    out = _ORIG["apply_one"](state, eff, src, s, cap)
    if s.get("discard") or s.get("kind") == "discard_effect":
        for s2 in out:
            for ev in s2.events:
                if ev.get("type") == "TO_GRAVE":
                    ev["cause"] = "discard"
    return out


def _collect_triggers(state, events):
    evs = []
    for ev in events or ():
        evs.append(ev)
        if ev.get("type") == "SEARCH":
            e2 = dict(ev)
            e2["type"] = "TO_HAND"
            evs.append(e2)
    out = _ORIG["collect"](state, evs)
    keep = []
    for p in out:
        try:
            cs = _semantics(p["cid"])
            eff = next((e for e in cs.get("effects") or ()
                        if e.get("eid") == p.get("eid")), None)
            if eff and eff.get("discard_trigger") and \
                    (p.get("event") or {}).get("cause") != "discard":
                continue
        except Exception:
            pass
        keep.append(p)
    return keep


def _hand_playable(state, cid, ident, eff):
    src = {"cid": cid, "uid": -900000 - int(cid), "ident": ident,
           "faceup": True}
    try:
        return DM.conditions_ok(state, eff) and \
            DM.demands_feasible(state, eff, src) and \
            DM.supplies_feasible(state, eff, src)
    except Exception:
        return False


def _cand_score(state, desc, kind):
    base = _ORIG["cand_score"](state, desc, kind)
    try:
        cid = desc[1] if desc[0] != "inst" else desc[1]["cid"]
        if kind == "send_to_grave" and desc[0] == "extra":
            ident = ID.identity(cid)
            return base + int(ident.get("atk") or 0) // 100
        cs = _semantics(cid)
        ident = ID.identity(cid)
        eff_kinds = {"self_summon", "summon", "search", "to_hand",
                     "send_to_grave", "tokens", "extra_normal_summon"}
        for e in cs.get("effects") or ():
            if e.get("trigger_like") and e.get("trigger_subject_self") and \
                    "TO_HAND" in (e.get("trigger_events") or ()):
                return base + 8
            if kind not in ("search", "to_hand", "summon"):
                continue
            events = set(e.get("trigger_events") or ())
            if e.get("trigger_like") and e.get("trigger_subject_self") and \
                    events & {"SUMMON_SUCCESS", "SPSUMMON_SUCCESS"}:
                if any(s.get("kind") in eff_kinds
                       for s in e.get("supplies") or ()):
                    base = max(base, 5)
                else:
                    base = min(base, 2)
            if e.get("active") and "hand" in (e.get("zones") or []) and \
                    any(s.get("kind") in ("self_summon", "search", "summon")
                        for s in e.get("supplies") or ()) and \
                    _hand_playable(state, cid, ident, e):
                base = max(base, 6)
    except Exception:
        pass
    return base


def _can_pay(state, d, src):
    if d.get("kind") in ("target_zone", "consume_zone") and \
            "hand" in (d.get("zones") or []) and isinstance(src, dict) and \
            src.get("uid") is not None:
        zones = d.get("zones") or ["hand"]
        owner = d.get("owner") or "self"
        cands = M.candidates(state, zones, owner, d.get("filter") or {},
                             src["uid"])
        total = sum(1 if c[0] == "inst" else
                    getattr(state, c[0]).get(c[1], 0) for c in cands)
        if total < max(1, int(d.get("min_count") or 1)):
            return False
    return _ORIG["can_pay"](state, d, src)


def _parse_tokens(desc):
    import re
    out = []
    for m in re.finditer(r"「([^」]+)」（([^）]+)）", desc or ""):
        name, body = m.groups()
        parts = [x.strip() for x in body.split("·") if x.strip()]
        lv = atk = defn = 0
        race_zh = attr_zh = ""
        tuner = False
        for p in parts:
            if p.endswith("星") and p[:-1].isdigit():
                lv = int(p[:-1])
            elif p.startswith("攻/守"):
                v = p[3:].split("/")
                atk = int(v[0]) if v and v[0].isdigit() else 0
                defn = int(v[1]) if len(v) > 1 and v[1].isdigit() else 0
            elif p == "调整":
                tuner = True
            elif p.endswith("族"):
                race_zh = p
            elif p in ("地", "水", "炎", "风", "光", "暗", "神"):
                attr_zh = p
        if not lv or not race_zh:
            continue
        tok = ST._token_ident(desc, name, race_zh, attr_zh or "水", lv,
                              atk, defn)
        if tuner:
            tok["flags"] = dict(tok["flags"])
            tok["flags"]["tuner"] = True
            tok["type"] = int(tok.get("type") or 0) | ID.TYPE_TUNER
        out.append(tok)
    return out


def _clone_state(self):
    s = _ORIG["clone"](self)
    s.events = [dict(e) for e in self.events]
    return s
