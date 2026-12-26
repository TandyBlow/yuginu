"""Real-ocgcore verification of discovered routes with separated fillers."""
import json
import sqlite3
import time
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r259 import engine_checks as ECK
from experiments.circular_v2.r259 import engine_choose as EC
from experiments.circular_v2.r259 import engine_play as EP

from . import paths as P, semantics as SM, state as ST
from .engine_bind import (_patch_choose, _neutral_fillers, _route_source_cards,
                          _route_filters, bind_slots)


def _map_cid(cid, slot, binding):
    if cid is not None:
        return int(cid)
    if slot is not None:
        return int(binding["slot_map"][int(slot)])
    return None


def steps_to_engine(route, binding):
    out = []
    for s in route["steps"]:
        op = s.get("op")
        mats = [_map_cid(c, (s.get("material_slots") or [None] * len(
            s.get("materials") or []))[i] if s.get("materials") else None,
                         binding)
                for i, c in enumerate(s.get("materials") or [])]
        if op in ("activate", "trigger") and s.get("target") is not None and \
                s.get("materials"):
            es = {"op": "fusion_summon", "card": int(s["card"]),
                  "target": int(s["target"]), "materials": mats}
        else:
            es = {"op": op}
            if s.get("card") is not None:
                es["card"] = int(s["card"])
            if s.get("effect"):
                es["effect"] = s["effect"]
            if s.get("target") is not None:
                es["target"] = int(s["target"])
            if mats:
                es["materials"] = mats
        if s.get("search"):
            es["search"] = [int(x) for x in s["search"] if x is not None]
        if s.get("discard"):
            ds = []
            for i, d in enumerate(s["discard"]):
                slot = s.get("discard_slot") if i == 0 else None
                v = _map_cid(d, slot, binding)
                if v is not None:
                    ds.append(v)
            if ds:
                es["discard"] = ds
        if s.get("targets"):
            ts = [int(x) for x in s["targets"] if x is not None]
            if ts:
                es["targets"] = ts
        if s.get("costs"):
            cs = []
            for c in s["costs"]:
                cid = _map_cid(c.get("cid"), c.get("slot"), binding)
                if cid is not None:
                    cs.append({"cid": cid, "zone": c.get("zone")})
            if cs:
                es["costs"] = cs
        if s.get("or_op"):
            es["or_op"] = s["or_op"]
        out.append(es)
    return out


def final_checks(route):
    checks = []
    fz = route.get("final_zones") or {}
    for cid in (fz.get("field") or {}):
        checks.append({"id": "field_" + cid, "kind": "in_field",
                       "cid": int(cid)})
    for cid in (fz.get("hand") or {}):
        checks.append({"id": "hand_" + cid, "kind": "in_hand",
                       "cid": int(cid)})
    for cid in (fz.get("grave") or {}):
        checks.append({"id": "grave_" + cid, "kind": "in_grave",
                       "cid": int(cid)})
    for cid in (fz.get("banished") or {}):
        checks.append({"id": "removed_" + cid, "kind": "in_removed",
                       "cid": int(cid)})
    return checks


def run_once(deck, hand, steps, checks, seed=7, option_mode="first",
             max_prompts=320, opp_steps=(), opp_hand=(), opp_deck=None):
    _patch_choose()
    orig = EC.choose

    def choose(name, raw, st, is_self, self_st, opp_st):
        if name == "SELECT_IDLECMD" and st.get("started"):
            st["idx"] += 1
            st["started"] = False
            st["pending"] = []
        if name == "SELECT_OPTION" and option_mode == "last":
            return raw[-1], "option_last"
        return orig(name, raw, st, is_self, self_st, opp_st)
    EC.choose = choose
    try:
        res = EP.replay(deck, hand, steps, opp_steps=opp_steps,
                        opp_hand=opp_hand, opp_deck=opp_deck, seed=seed,
                        max_prompts=max_prompts, label="r2510")
    finally:
        EC.choose = orig
    ck = ECK.check_outcome2(res, checks) if res else {}
    ex = ECK.executed(res)
    ok = bool(ex and ck and all(ck.values()))
    mm = res.get("mismatch") if res else {"reason": "no_result"}
    if mm is None and not ex:
        mm = {"reason": "not_executed",
              "unclosed_steps": res.get("unclosed_steps") if res else None,
              "core_errors": (res.get("core_errors") or [])[:3]
              if res else None}
    return {"ok": ok, "executed": ex, "checks": ck,
            "checks_all": bool(ck and all(ck.values())),
            "mismatch": mm, "option_mode": option_mode,
            "error": res.get("error") if res else None,
            "core_errors": res.get("core_errors") if res else None,
            "unclosed_steps": res.get("unclosed_steps") if res else None,
            "trace": res.get("trace") if res else None,
            "zones": res.get("zones") if res else None,
            "move_log": res.get("move_log") if res else None,
            "events": res.get("events") if res else None}


def verify_route(pool, route, seed=7, variants=(0, 1), max_prompts=320,
                 record_trace=True):
    checks = final_checks(route)
    out = {"route_id": route.get("route_id"), "ok": False,
           "checks": checks, "attempts": [], "variants": []}
    for vi in variants:
        t0 = time.time()
        binding = bind_slots(pool, route, filler_variant=vi)
        if not binding.get("ok"):
            out["variants"].append({"variant": vi, "ok": False,
                                    "binding_error": binding})
            out["failure_reason"] = binding.get("error")
            return out
        esteps = steps_to_engine(route, binding)
        deck = {"main": binding["main"], "extra": binding["extra"]}
        best = None
        for mode in ("first", "last"):
            r = run_once(deck, binding["hand"], esteps, checks, seed=seed,
                         option_mode=mode, max_prompts=max_prompts)
            r["seconds"] = round(time.time() - t0, 3)
            if best is None or (r["ok"] and not best["ok"]):
                best = r
            out["attempts"].append({
                "variant": vi, "option_mode": mode, "ok": r["ok"],
                "executed": r["executed"], "checks": r["checks"],
                "mismatch": r["mismatch"], "error": r["error"],
                "unclosed_steps": r["unclosed_steps"],
                "seconds": r["seconds"]})
            if r["ok"]:
                break
        vrec = {"variant": vi, "ok": bool(best and best["ok"]),
                "binding": {k: binding[k] for k in
                            ("slot_map", "bindings", "main", "extra", "hand",
                             "components_main", "fillers_main",
                             "fillers_hand")},
                "engine_steps": esteps,
                "executed": best["executed"] if best else False,
                "checks": best["checks"] if best else {},
                "check_ok_all": best["checks_all"] if best else False,
                "option_mode": best["option_mode"] if best else None,
                "mismatch": best["mismatch"] if best else None,
                "core_errors": best["core_errors"] if best else None,
                "unclosed_steps": best["unclosed_steps"] if best else None,
                "zones": best["zones"] if best else None,
                "seconds": round(time.time() - t0, 3)}
        if record_trace and best:
            vrec["trace"] = best["trace"]
            vrec["move_log"] = best["move_log"]
        out["variants"].append(vrec)
    out["ok"] = all(v.get("ok") for v in out["variants"]) and bool(checks)
    out["filler_independent"] = out["ok"]
    out["option_mode_used"] = out["variants"][0].get("option_mode") \
        if out["variants"] else None
    return out


def replay_consistency(deck, hand, steps, checks, seed=7):
    r1 = run_once(deck, hand, steps, checks, seed=seed)
    r2 = run_once(deck, hand, steps, checks, seed=seed)
    t1 = [(x.get("prompt"), x.get("label"), x.get("note"))
          for x in (r1.get("trace") or [])]
    t2 = [(x.get("prompt"), x.get("label"), x.get("note"))
          for x in (r2.get("trace") or [])]
    return {"ok": bool(r1["ok"] and r2["ok"] and t1 == t2 and
                       r1.get("zones") == r2.get("zones")),
            "trace_len": len(t1), "trace_equal": t1 == t2,
            "zones_equal": r1.get("zones") == r2.get("zones")}
