"""Automatic candidate expansion from generic V2 tactic filter semantics."""
import json
from pathlib import Path

from experiments.circular_v2.r251 import cards as C

from . import deck as D
from . import paths as P
from . import tactic as T

LFLIST = "D:/software/MDPro3/Data/lflist.conf"
SECTION = "!2026.1"


def lflist_limits():
    try:
        txt = Path(LFLIST).read_text(encoding="utf8", errors="replace")
    except Exception:
        return {}
    cur, lim = None, {}
    for ln in txt.splitlines():
        s = ln.strip()
        if s.startswith("!"):
            cur = s
            continue
        if cur != SECTION or not s or s.startswith("#"):
            continue
        p = s.split()
        if len(p) >= 2 and p[0].isdigit():
            lim[int(p[0])] = int(p[1])
    return lim


def _unique_slots(db, zones=("H", "D", "E")):
    seen, out = set(), []
    for t in db["tactics"]:
        for z in zones:
            for s in t.get(z) or []:
                k = tuple(T.slot_key(s))
                if k not in seen:
                    seen.add(k)
                    out.append(s)
    return out


def _match_sigs(db):
    seen, out = {}, []
    for t in db["tactics"]:
        for z in ("H", "D", "E"):
            for s in t.get(z) or []:
                if s.get("k") != "match":
                    continue
                k = T.slot_key(s)[1]
                out.append(k) if k not in seen else None
                seen[k] = seen.get(k, 0) + 1
    rows = []
    for k, w in seen.items():
        fs = json.loads(k)
        generic = (len(fs) == 1 and list(fs[0].keys()) == ["abilities"]
                   and fs[0]["abilities"] == ["IsAbleToGraveAsCost"])
        rows.append({"key": k, "filters": fs, "weight": w,
                     "generic": generic})
    return rows


def rank_extras(db, n=15):
    sigs = _match_sigs(db)
    lim = lflist_limits()
    excl = set(D.CANDIDATES_5) | {D.EQUATION, D.MAGE, D.TARGET, D.GRANT}
    excl |= set(D.FILLER_POOL)
    ranked = []
    for cid in C.all_ids():
        cid = int(cid)
        if cid in excl or C.is_extra(cid) or lim.get(cid, 3) == 0:
            continue
        m = C.meta(cid)
        if not (m.get("type") or 0):
            continue
        matched, spec, tot = [], 0, 0
        for r in sigs:
            if T.slot_matches({"k": "match", "filters": r["filters"]}, cid):
                matched.append(r["key"])
                tot += r["weight"]
                if not r["generic"]:
                    spec += 1
        if spec > 0:
            ranked.append({
                "cid": cid, "name": C.name(cid), "spec": spec, "tot": tot,
                "setcodes": C.setcodes(cid), "level": C.level(cid),
                "race": m.get("race"), "lflist_limit": lim.get(cid, 3)})
    ranked.sort(key=lambda x: (-x["spec"], -x["tot"], x["cid"]))
    return {"index_size": len(ranked), "sigs": len(sigs),
            "top": ranked[:n], "lflist_section": SECTION}


def compress_classes(db, cids):
    slots = _unique_slots(db, ("H", "D"))
    groups = {}
    for cid in cids:
        sig = tuple(T.slot_matches(s, cid) for s in slots)
        groups.setdefault(sig, []).append(int(cid))
    classes = [sorted(v) for v in groups.values()]
    cid_cls = {c: i for i, cs in enumerate(classes) for c in cs}
    return classes, cid_cls
