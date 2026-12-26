"""P9 endpoint continuation analysis for 大气吸收者/布幽/天国之乱."""
import copy
import json

from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_record as FR
from experiments.circular_v2.r25101 import route_match as RM
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r2510 import engine_bind as EB
from experiments.circular_v2.r2510 import engine_verify as EV
from experiments.circular_v2.r2510 import state as ST

ENDPOINTS = (28143384, 19000848, 71593652)
NAMES = {28143384: "大气吸收者", 19000848: "夜明之光 布幽",
         71593652: "天国之乱", 28803166: "红泪之魔 落泪",
         2463794: "刻魔的镇魂棺", 49867899: "刻魔的大圣棺",
         60764609: "刻印群魔的刻魔锻师", 98567237: "刻魔的咏圣"}


def _end_state(pool, route):
    rep = RM.replay(pool, route, mapping=None, drop_extra=False,
                    max_states=16)
    if not rep["ok"]:
        return None, rep
    want = route.get("final_zones") or {}
    best, score = None, -1
    for st in rep["states"]:
        fz = FR.final_zones(st)
        s = sum(1 for z in ("hand", "field", "grave", "szone")
                if fz.get(z) == (want.get(z) or {}))
        if s > score:
            best, score = st, s
    return best, rep


def _action_sigs(pool, st, opts, cards):
    out = []
    for mv in FM.expand_formal(st, pool, opts):
        tag = mv[0]
        cid = None
        eid = None
        if tag == "action":
            cid, eid = mv[1], mv[2].get("eid")
        elif tag == "trigger":
            cid, eid = mv[2], mv[3].get("eid")
        elif tag == "normal":
            cid = mv[1]
        elif tag == "extra":
            cid = mv[2]
            eid = "extra:" + str(mv[1])
        if cid is not None and int(cid) in cards:
            out.append({"tag": tag, "card": int(cid), "effect": eid})
    return out


def _opponent_actions(pool, st):
    out = []
    for z in ("field", "hand", "grave", "szone"):
        for cid in sorted(st.get(z) or {}):
            for a in pool.feat(cid)["actions"]:
                if a.get("kind") in ("quick", "trigger_quick"):
                    out.append({"card": int(cid), "zone": z,
                                "effect": a.get("eid"),
                                "kind": a.get("kind"),
                                "zones": a.get("zones"),
                                "text": (a.get("text") or "")[:90]})
    return out


def _probe_fusion_activation(pool, route, extra_add=None, card=71593652,
                             effect="e1"):
    b = EB.bind_slots(pool, route, filler_variant=0)
    if not b.get("ok"):
        return {"ok": False, "binding_error": str(b)[:200]}
    esteps = EV.steps_to_engine(route, b)
    steps = esteps + [{"op": "activate", "card": int(card),
                       "effect": effect}]
    extra = list(b["extra"])
    if extra_add:
        extra = extra + [int(extra_add)]
    deck = {"main": b["main"], "extra": extra}
    checks = [{"id": "x", "kind": "in_grave", "cid": int(card)}]
    r = EV.run_once(deck, b["hand"], steps, checks, seed=7,
                    option_mode="first", max_prompts=320)
    zones = r.get("zones") or {}
    me = (zones.get("0") or {})
    return {
        "ok": bool(r.get("ok")), "executed": bool(r.get("executed")),
        "mismatch": r.get("mismatch"), "unclosed": r.get("unclosed_steps"),
        "zones_me": {k: me.get(k) for k in ("hand", "mzone", "szone",
                                            "grave", "extra")},
        "move_log_tail": (r.get("move_log") or [])[-3:],
    }


def _fusion_candidates(pool, gy_cids):
    fz = []
    for cid in gy_cids:
        f = pool.feat(cid)
        fz.append({"cid": cid, "name": f["name"], "attr": f["attr"],
                   "race": f["race"], "level": f["level"],
                   "type": f["type"]})
    out = []
    for tgt in sorted(pool.extra_set):
        f = pool.feat(tgt)
        if not (f["type"] & 0x40) or f["race"] not in (4, 8):
            continue
        first = ((f.get("desc") or "").splitlines() or [""])[0]
        out.append({"cid": tgt, "name": f["name"], "attr": f["attr"],
                    "race": f["race"], "level": f["level"],
                    "material_line": first})
    return {"gy_cards": fz, "extra_fiend_fairy_fusion_count": len(out),
            "targets": out}


def run_route(pool, route, probe_extra=(None, 46640168, 28143384)):
    FP.patch_formal()
    opts = FP.formal_opts()
    st, rep = _end_state(pool, route)
    out = {"route_id": route.get("route_id"),
           "final_zones": route.get("final_zones"),
           "replay_ok": bool(st is not None),
           "replay_failed_at": rep.get("failed_at")}
    if st is None:
        return out
    gy_cids = sorted(int(c) for c in st["grave"] if st["grave"][c] > 0)
    out["gy"] = gy_cids
    out["legal_now"] = _action_sigs(pool, st, opts, set(ENDPOINTS))
    out["opponent_turn_actions"] = _opponent_actions(pool, st)
    st_next = ST.clone(st)
    st_next["hopt"].clear()
    st_next["normal_used"] = False
    st_next["pending"] = []
    out["legal_next_own_turn"] = _action_sigs(pool, st_next, opts,
                                              set(ENDPOINTS) | {28803166,
                                                                2463794,
                                                                49867899,
                                                                98567237})
    out["legal_next_count"] = len(out["legal_next_own_turn"])
    out["endpoint_facts"] = {}
    for cid in ENDPOINTS:
        f = pool.feat(cid)
        out["endpoint_facts"][str(cid)] = {
            "name": f["name"], "zones": {
                z: int(st[z].get(cid, 0)) for z in
                ("hand", "field", "grave", "banished", "szone")},
            "actions": [{"eid": a.get("eid"), "kind": a.get("kind"),
                         "tkind": a.get("tkind"), "zones": a.get("zones"),
                         "text": (a.get("text") or "")[:100],
                         "unmodeled": a.get("unmodeled") or []}
                        for a in f["actions"]],
        }
    out["fusion_candidates"] = _fusion_candidates(pool, gy_cids)
    runs = []
    for extra_add in probe_extra:
        rec = _probe_fusion_activation(pool, route, extra_add=extra_add)
        rec["extra_add"] = extra_add
        rec["extra_add_name"] = NAMES.get(extra_add) if extra_add else None
        runs.append(rec)
    out["engine_tian_fusion_probes"] = runs
    return out



from experiments.circular_v2.r25101.endpoint_answers import answer_15
