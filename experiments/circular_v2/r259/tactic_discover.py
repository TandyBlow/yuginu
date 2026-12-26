"""Pool-local tactic discovery: starter → universe → plan → engine verify."""
import time
from collections import Counter

from experiments.circular_v2.r255 import compile_checks as CC
from experiments.circular_v2.r255 import compile_plan as CP
from experiments.circular_v2.r255 import deckbuild as DB
from experiments.circular_v2.r256 import planner_fix as PL
from experiments.circular_v2.r256 import tactics_slots as TS

from . import engine_play as EP, poolpatch as PP
from . import tactic_model as TM, universe as UN

PLAN_OPTS = {"max_depth": 4, "max_states": 160, "max_plans": 10,
             "target_cap": 24, "allow_normal": True, "cost_cap": 3}


def _lookup(index):
    def look(cid, eid):
        f = index.feat.get(int(cid))
        if not f:
            return None
        for a in f["actions"]:
            if eid is None or a.get("eid") == eid:
                return a
        return None
    return look


def _in_pool(index, si):
    for c in (si.get("required_main") or {}):
        if int(c) not in index._mainset:
            return False, "main_not_in_pool:%s" % c
    for c in (si.get("required_extra") or {}):
        if int(c) not in index._extraset:
            return False, "extra_not_in_pool:%s" % c
    return True, None


def _plan_key(plan):
    return (tuple((s.get("op"), s.get("card"), s.get("effect"),
                   tuple(s.get("targets") or ()),
                   tuple(s.get("search") or ()),
                   tuple(s.get("materials") or ()),
                   tuple((c.get("cid"), c.get("zone"))
                         for c in s.get("costs") or ()))
                  for s in plan.get("steps") or ()),
            tuple(plan.get("hand_init") or ()))


def witness_for(rec, max_copies=3):
    req = Counter({int(k): int(v) for k, v in
                   (rec.get("required_main") or {}).items()})
    extra = Counter({int(k): int(v) for k, v in
                     (rec.get("required_extra") or {}).items()})
    if any(n > max_copies for n in req.values()):
        return None, None, {"stage": "copy_limit"}
    if sum(req.values()) > 40 or sum(extra.values()) > 15:
        return None, None, {"stage": "size"}
    try:
        deck, _ = DB.build_deck(req, extra)
        hand, _ = DB.deal_hand(deck, rec["plan"].get("hand_init") or [])
    except Exception as exc:
        return None, None, {"stage": "deck_build", "error": str(exc)}
    return deck, hand, {"stage": "ok"}


def verify_record(index, rec, seed=7):
    deck, hand, info = witness_for(rec)
    if deck is None:
        return {"ok": False, "level": "S3", "stage": "witness",
                "detail": info}
    plan = rec["plan"]
    env = CP._opp_env(plan)
    if env.get("error"):
        return {"ok": False, "level": "S3", "stage": "external",
                "detail": env["error"]}
    checks = CC._checks(plan)
    out = EP.verify_steps(
        deck, hand, plan.get("steps") or (), checks=checks,
        opp_steps=env.get("opp_actions") or (),
        opp_hand=env.get("opp_hand") or (),
        opp_mzone=env.get("opp_mzone") or (),
        opp_szone=env.get("opp_szone") or (),
        opp_deck=env.get("opp_deck"), seed=seed, label=rec.get("id"))
    return {"ok": bool(out["ok"]), "executed": out["executed"],
            "checks": out["checks"], "checks_all": out["checks_all"],
            "mismatch": out["mismatch"], "error": out.get("error"),
            "core_errors": out.get("core_errors"),
            "trace": [(t.get("prompt"), t.get("label"), t.get("note"))
                      for t in (out.get("trace") or [])],
            "events": out.get("events"), "zones": out.get("zones"),
            "final": out.get("final"), "deck": deck, "hand": hand,
            "stage": "engine"}


def _candidate_from_plan(index, plan, si, start, uinfo, lookup):
    ok, why = _in_pool(index, si)
    if not ok:
        return None, why
    bad_ns = [s.get("card") for s in plan.get("steps") or ()
              if s.get("op") == "normal_summon" and
              not index.feat.get(int(s["card"]), {}).get("normal_summonable")]
    if bad_ns:
        return None, "normal_summon_illegal:%s" % bad_ns
    rec = TM.from_plan(plan, si, None, source="r259", action_lookup=lookup)
    rec["starter"] = int(start)
    rec["universe"] = uinfo
    rec["required_main"] = dict(si.get("required_main") or {})
    rec["required_extra"] = dict(si.get("required_extra") or {})
    rec["slots"] = {"H": si.get("H"), "D": si.get("D"), "E": si.get("E")}
    rec.pop("plan", None)
    rec["plan"] = plan
    return rec, None


def discover(index, starts=None, max_starts=40, max_plans=10, max_verify=30,
             max_universe=48, time_limit=90.0, seed=7, opts=None,
             filter_fn=None, require_starter=True):
    """Discover verified pool-local tactics from starter cards."""
    t0 = time.perf_counter()
    PP.patch_support(index)
    PP.patch_planner_limits(target_cap=(opts or PLAN_OPTS).get("target_cap", 24))
    lookup = _lookup(index)
    if starts is None:
        starts = [c for c, _, _, _ in UN.starter_candidates(
            index, limit=max_starts)]
    o = dict(PLAN_OPTS)
    if opts:
        o.update(opts)
    seen, cands, start_log = set(), [], []
    checked, skipped_starter = 0, 0
    for st in starts:
        if time.perf_counter() - t0 > time_limit:
            start_log.append({"start": int(st), "skipped": "time_limit"})
            continue
        uni, uinfo = UN.build_universe(index, st, max_size=max_universe)
        if filter_fn is not None:
            keep = filter_fn(uni, st, index)
            if keep is not None:
                uni = [int(c) for c in keep]
        r = PL.plan_from_start([int(st)], uni, o)
        plans = sorted(r.get("plans") or [], key=UN.plan_priority)
        start_log.append({"start": int(st), "plans": len(plans),
                          "expanded": r.get("expanded"),
                          "universe": uinfo})
        got = 0
        for p in plans:
            key = _plan_key(p)
            if key in seen:
                continue
            seen.add(key)
            checked += 1
            if require_starter and not UN.starter_in_plan(p, st):
                skipped_starter += 1
                continue
            si = TS.slots_from_r255(p)
            rec, why = _candidate_from_plan(index, p, si, st, uinfo, lookup)
            if rec is None:
                start_log.append({"start": int(st), "dropped": why})
                continue
            cands.append(rec)
            got += 1
            if got >= int(max_plans):
                break
    cands.sort(key=lambda r: (
        1 if (r["plan"].get("external") or ()) else 0,
        len(r["plan"].get("hand_init") or ()),
        -len(r["plan"].get("payoffs") or ()),
        UN._h(index.name, "cand", r["id"])))
    verified, failed = [], []
    for rec in cands[:int(max_verify)]:
        vr = verify_record(index, rec, seed=seed)
        rec["verification"] = {k: v for k, v in vr.items()
                               if k not in ("deck", "hand", "trace",
                                            "events", "final", "zones")}
        rec["engine"] = vr
        if vr.get("ok"):
            rec["evidence"] = "S4"
            rec["id"] = TM.tactic_id(rec)
            verified.append(rec)
        else:
            rec["evidence"] = "S3"
            rec["id"] = TM.tactic_id(rec)
            failed.append(rec)
    stats = {"pool": index.name, "starts": len(starts),
             "plans_checked": checked, "n_candidates": len(cands),
             "n_skipped_starter": skipped_starter,
             "n_tried": min(len(cands), int(max_verify)),
             "n_verified": len(verified), "n_failed": len(failed),
             "elapsed_s": round(time.perf_counter() - t0, 2)}
    return {"pool": index.name, "stats": stats, "start_log": start_log,
            "verified": verified, "failed": failed}

