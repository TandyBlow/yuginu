"""R25.11.1 P4/P12: autonomous rediscovery and engine-verified acceptance."""
import argparse
import json
import time

from experiments.circular_v2.r2510 import state as ST
from experiments.circular_v2.r25102 import decks as DK, hand_patch as HP
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r25111 import paths as P

EXTRA_EXT = (2463794, 49867899, 28143384, 46640168, 11464648, 79559912)
UNCHAINED_MAIN = (41165831, 53417695, 26236560)
UNCHAINED_EXTRA = (24269961,)
COMP = dict(zip(K.LABELS, K.COMPONENTS))
START = (60764609, 98567237, 97651498, 28803166, 96576187)

_POOL = {}


def ctx():
    if not _POOL:
        from experiments.circular_v2.r25111 import probe_lib as PL
        pool, _d, fillers, _df = PL.pool()
        HP.install()
        _POOL.update(pool=pool, fillers=[int(c) for c in fillers])
    return _POOL["pool"], _POOL["fillers"]


def make_deck(extra=None, unchained=False, main_counts=None):
    pool, fillers = ctx()
    counts = {c: 3 for c in K.COMPONENTS}
    if main_counts:
        counts.update(main_counts)
    extras = list(extra or EXTRA_EXT)
    if unchained:
        extras += list(UNCHAINED_EXTRA)
    deck = DK.build_component_deck(pool, counts=counts, extra=extras,
                                   size=40, fillers=fillers)
    if unchained:
        uc = list(UNCHAINED_MAIN)
        for i, c in enumerate(uc):
            deck["main"][-1 - i] = int(c)
        deck["fillers"] = sorted(set(deck["fillers"]) - set(uc))
    return deck


def opts_for(deck, extra_opts=None):
    fill = [int(c) for c in deck["fillers"]]
    o = {"inert_cids": fill, "inert_mode": "strict",
         "forbid_deck_cids": fill, "forbid_extra_cids": fill}
    o.update(extra_opts or {})
    return o


def solve(deck, hand, goal=None, no_normal=False, exp=1400, tl=25.0,
          depth=12, rc=10, label=""):
    pool, _ = ctx()
    o = opts_for(deck, {"no_normal_summon": True} if no_normal else None)
    t0 = time.time()
    res = HS.solve_hand(pool, deck, hand, opts=o, max_depth=depth,
                        max_expansions=exp, time_limit=tl, max_states=5000,
                        route_cap=(2 if goal else rc),
                        experiment="r25111:" + label, goal=goal,
                        compute_capabilities="routes")
    return res, round(time.time() - t0, 2)


def route_score(r):
    t = r.get("terminal") or {}
    lu = t.get("legal_units") or {}
    cu = t.get("conditional_units") or {}
    su = t.get("static_units") or {}
    return (sum(int(v) for v in lu.values()) * 3 +
            sum(int(v) for v in su.values()) * 2 +
            sum(int(v) for v in cu.values()), len(r.get("steps") or []))


def verify(deck, hand, r, seed=7):
    try:
        v = EH.verify_route(deck, hand, r, seed=seed)
        ch = v.get("chosen") or {}
        return {"ok": bool(v.get("ok")), "executed": ch.get("executed"),
                "zones_match": ch.get("zones_match_model"),
                "mismatch": ch.get("mismatch"),
                "seconds": ch.get("seconds"), "route_id": r.get("route_id")}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200],
                "route_id": r.get("route_id")}


def _brief(r):
    t = r.get("terminal") or {}
    return {
        "route_id": r.get("route_id"), "depth": r.get("depth"),
        "steps": [(s.get("op"), s.get("card"), s.get("effect"),
                   s.get("target"), s.get("targets"), s.get("materials"),
                   s.get("search"), s.get("discard"), s.get("or_op"))
                  for s in r.get("steps") or []],
        "field": (r.get("final_zones") or {}).get("field"),
        "szone": (r.get("final_zones") or {}).get("szone"),
        "grave": (r.get("final_zones") or {}).get("grave"),
        "extra_used": r.get("extra_used"), "equips": r.get("equips"),
        "xyz_mats": r.get("xyz_mats"), "normal_used": r.get("normal_used"),
        "legal_units": t.get("legal_units"),
        "static_units": t.get("static_units"),
        "cond_units": t.get("conditional_units"),
        "capacity_set": (r.get("capability_set") or [])[:24],
    }


def goal_field(cid, overlay_min=0):
    key = str(int(cid))

    def f(st, pool, o):
        if st["field"].get(int(cid), 0) <= 0:
            return False
        if overlay_min:
            mats = ((st.get("flags") or {}).get("xyz_mats") or {}).get(
                key) or []
            if len(mats) < overlay_min:
                return False
        return True
    return f


def goal_desirae_equip(st, pool, o):
    eq = (st.get("flags") or {}).get("equips") or []
    return st["field"].get(11464648, 0) > 0 and any(
        int(e.get("equip")) == 49867899 and int(e.get("target")) == 11464648
        for e in eq)


def goal_two_lvl6_fiend(st, pool, o):
    n = 0
    for cid, k in st["field"].items():
        if int(k) > 0 and pool.feat(int(cid)).get("level") == 6 and \
                pool.feat(int(cid)).get("race") == 8:
            n += int(k)
    return n >= 2 and not st["normal_used"]


def goal_unchained(st, pool, o):
    return int(st["szone"].get(53417695, 0)) > 0 or \
        int(st["field"].get(24269961, 0)) > 0


def _summ(res, deck, hand, label, verify_n=1, use_goal=False):
    src = (res.get("goal_routes") or []) if use_goal else \
        (res.get("routes") or [])
    routes = [r for r in src if r.get("steps")]
    routes.sort(key=route_score, reverse=True)
    out = {"label": label, "hand": hand, "status": res.get("status"),
           "goal_met": bool(res.get("goal_met")),
           "n_goal_states": res.get("n_goal_states"),
           "n_routes": len(routes), "stats": {k: res.get("stats", {}).get(k)
                                              for k in ("expanded", "visited",
                                                        "stop_reason",
                                                        "seconds")},
           "top": [], "verifies": []}
    for r in routes[:max(1, verify_n)]:
        out["top"].append(_brief(r))
        out["verifies"].append(verify(deck, hand, r))
    return out


def run_singles():
    pool, fillers = ctx()
    deck = make_deck()
    out = []
    for cid in START:
        hand = [int(cid)] + fillers[:4]
        for no_normal in (False, True):
            res, secs = solve(deck, hand, no_normal=no_normal, label="sing")
            lab = "single_%d%s" % (cid, "_nonormal" if no_normal else "")
            s = _summ(res, deck, hand, lab, verify_n=1)
            s["seconds"] = secs
            out.append(s)
            print("DONE", lab, s["status"], s["n_routes"],
                  s["verifies"], flush=True)
    return out


def run_goals():
    pool, fillers = ctx()
    deck = make_deck()
    ud = make_deck(unchained=True)
    eng = [60764609] + fillers[:4]
    tra = [98567237] + fillers[:4]
    lur = [97651498] + fillers[:4]
    lac = [28803166] + fillers[:4]
    cases = [
        ("H1_eng_2lvl6", deck, eng, goal_two_lvl6_fiend, {}),
        ("H2_eng_caesar", deck, eng, goal_field(79559912, 2), {}),
        ("H3_eng_desirae_equip", deck, eng, goal_desirae_equip, {}),
        ("H4_tract_desirae_equip", deck, tra, goal_desirae_equip, {}),
        ("H5_lurrie_desirae_equip", deck, lur, goal_desirae_equip, {}),
        ("H6_lacrima_caesar", deck, lac, goal_field(79559912, 2), {}),
        ("H6_lacrima_desirae_equip", deck, lac, goal_desirae_equip, {}),
        ("H7_tract_unchained", ud, tra, goal_unchained, {}),
        ("H7_tract_desirae_equip", ud, tra, goal_desirae_equip, {}),
    ]
    out = []
    for name, dk, hand, goal, kw in cases:
        res, secs = solve(dk, hand, goal=goal, label=name, **kw)
        s = _summ(res, dk, hand, name, verify_n=1, use_goal=True)
        s["seconds"] = secs
        out.append(s)
        print("DONE", name, s["status"], "goal", s["goal_met"],
              "n_goal", s["n_goal_states"], "verify", s["verifies"], flush=True)
    return out


def run(args):
    P.utf8_stdio(); P.ensure()
    t0 = time.time()
    out = {"extra_pool": list(EXTRA_EXT), "singles": [], "goals": []}
    if args.only in ("", "singles"):
        out["singles"] = run_singles()
    if args.only in ("", "goals"):
        out["goals"] = run_goals()
    out["seconds"] = round(time.time() - t0, 2)
    P.write_json("discovery_results.json", out)
    print("wrote discovery_results.json seconds", out["seconds"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    run(ap.parse_args(argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
