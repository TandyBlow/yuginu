"""Main-deck tactic discovery via corrected R25.5 planner + ocgcore."""
import time

from experiments.circular_v2.r255 import semantics as SM

from . import planner_fix as PL, tactics as TA, tactics_slots as TS
from . import verify as VF


OPS_W = {"search": 5, "revive": 4, "summon_self": 4, "summon_deck": 4,
         "destroy": 3, "draw": 3, "set_szone": 2, "summon_from_hand": 3,
         "send_to_grave": 2}


def _can_normal_summon(cid):
    from experiments.circular_v2.r251 import cards as C
    if not C.is_monster(cid) or C.is_extra(cid):
        return False
    lv = C.level(cid)
    if lv < 1 or lv > 4:
        return False
    if C.type_bits(cid) & 0x80:
        return False
    desc = C.meta(cid).get("desc") or ""
    if "不能通常召唤" in desc or "不能召唤" in desc:
        return False
    return True


def starter_candidates(pool):
    out = []
    for c in pool.get("main_cids") or ():
        c = int(c)
        try:
            acts = SM.card_actions(c)
        except Exception:
            acts = []
        imm = False
        score = 0
        for a in acts:
            ops = [m.get("op") for m in a.get("moves") or ()]
            if a.get("tkind") is None and (a.get("moves") or a.get("costs")):
                imm = True
                score += sum(OPS_W.get(op, 0) for op in ops)
            if a.get("tkind") in ("summon", "grave") and a.get("self_trigger"):
                score += 1
        trig = score > 0 and not imm
        if imm or trig:
            out.append((c, score, imm, trig))
    out.sort(key=lambda x: (-x[1], x[0]))
    return out


def _plan_key(plan):
    return (tuple((s.get("op"), s.get("card"), s.get("effect"),
                   tuple(c.get("cid") for c in s.get("costs") or ()),
                   tuple(s.get("targets") or ()),
                   tuple(s.get("search") or ()))
                  for s in plan.get("steps") or ()),
            tuple(plan.get("hand_init") or ()))


def _in_pool(t, pool_main, pool_extra):
    for c in (t.get("required_main") or {}):
        if int(c) not in pool_main:
            return False
    for c in (t.get("required_extra") or {}):
        if int(c) not in pool_extra:
            return False
    return True


def discover(pool, starts=None, opts=None, max_starts=40, max_plans=3,
             max_verify=60, time_limit=120):
    t0 = time.time()
    pool_main = set(int(c) for c in pool.get("main_cids") or ())
    pool_extra = set(int(c) for c in pool.get("extra_cids") or ())
    if starts is None:
        cands = starter_candidates(pool)
        starts = [c for c, _, _, _ in cands][:max_starts]
    o = {"max_depth": 4, "max_states": 100, "max_plans": max_plans,
         "target_cap": 3}
    if opts:
        o.update(opts)
    universe = sorted(pool_main)
    seen, candidates, start_log, skipped_ns = set(), [], [], []
    checked = 0
    for st in starts:
        if time.time() - t0 > time_limit:
            start_log.append({"start": int(st), "skipped": "time_limit"})
            continue
        r = PL.plan_from_start([int(st)], universe, o)
        plans = r.get("plans") or []
        start_log.append({"start": int(st), "plans": len(plans),
                          "expanded": r.get("expanded")})
        for p in plans[:max_plans]:
            checked += 1
            key = _plan_key(p)
            if key in seen:
                continue
            seen.add(key)
            si = TS.slots_from_r255(p)
            rec = TA.from_r255(p, si)
            if not _in_pool(rec, pool_main, pool_extra):
                continue
            bad_ns = [s.get("card") for s in rec["steps"]
                      if s.get("op") == "normal_summon" and
                      not _can_normal_summon(s.get("card"))]
            if bad_ns:
                skipped_ns.append({"id": rec["id"], "cards": bad_ns})
                continue
            candidates.append(rec)
    verified, failed = [], []
    for rec in candidates[:max_verify]:
        vr = VF.verify_tactic(rec)
        rec["verification"] = {k: v for k, v in vr.items()
                               if k not in ("deck", "plan")}
        rec["engine_verified"] = bool(vr.get("ok"))
        rec["engine_level"] = vr.get("level")
        if vr.get("ok"):
            verified.append(rec)
        else:
            failed.append({"id": rec["id"], "level": vr.get("level"),
                           "stage": vr.get("stage"),
                           "mismatch": (vr.get("engine") or {}).get("mismatch"),
                           "error": (vr.get("engine") or {}).get("error"),
                           "steps": rec["steps"],
                           "H": rec["H"], "D": rec["D"]})
    return {
        "pool": pool.get("name"), "starts": [int(x) for x in starts],
        "start_log": start_log, "opts": o,
        "n_plans_checked": checked, "n_candidates": len(candidates),
        "n_tried": min(len(candidates), max_verify),
        "verified": verified, "failed": failed,
        "skipped_normal_summon": skipped_ns,
        "elapsed_s": round(time.time() - t0, 2),
    }
