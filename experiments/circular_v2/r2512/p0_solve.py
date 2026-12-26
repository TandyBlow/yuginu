"""P0: vector-specific hand solve and demand-template extraction."""
import time

from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25112 import capabilities as CAPS
from experiments.circular_v2.r25112 import templates as TP12
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import demand as DM
from experiments.circular_v2.r2512 import runtime as RT

DEFAULT_CFG = {"max_depth": 16, "max_expansions": 4500,
               "time_limit": 45.0, "max_states": 12000,
               "route_store_cap": 16}


def _tpl_meta(tpl):
    return {
        "tid": tpl.get("tid"), "mode": tpl.get("mode"),
        "hand_req": list(tpl["hand_req"]),
        "filler_req": int(tpl.get("filler_req", 0)),
        "deck_req": dict(tpl.get("deck_req") or {}),
        "extra_req": dict(tpl.get("extra_req") or {}),
        "normal_used": bool(tpl.get("normal_used")),
        "locks": [dict(x) if isinstance(x, dict) else x
                  for x in (tpl.get("locks") or [])],
        "hopt": dict(tpl.get("hopt") or {}),
        "sp_used": dict(tpl.get("sp_used") or {}),
        "equips": tpl.get("equips") or [],
        "xyz_mats": tpl.get("xyz_mats") or {},
        "zones": tpl.get("zones") or {},
        "hand_left": tpl.get("hand_left") or {},
        "depth": int(tpl.get("depth", 0)),
        "caps": sorted(tpl.get("caps") or ()),
    }


def _store_route(pool, st, hand, deck, tpl):
    route = TP12.route_of(pool, st, hand, deck, caps=tpl.get("caps"))
    return {
        "route_id": route["route_id"],
        "hand": route["hand"],
        "steps": TP12.compact_steps(route["steps"]),
        "final_zones": route["final_zones"],
        "deck_used": route["deck_used"],
        "extra_used": route["extra_used"],
        "normal_used": route["normal_used"],
        "equips": route.get("equips") or [],
        "xyz_mats": route.get("xyz_mats") or {},
        "caps": route.get("caps") or [],
    }


def solve_hand_vector(vector, hvec, mode="strict", cfg=None):
    cfg = dict(DEFAULT_CFG, **(cfg or {}))
    pool = RT.get_pool()
    fill = RT.fillers("A")
    deck = RT.vector_deck(vector, fill=fill, extra_variant="loose")
    hand = RT.make_hand(hvec, fill)
    opts = RT.opts_for(deck, mode)
    t0 = time.time()
    res = HS.solve_hand(
        pool, deck, hand, opts=opts,
        max_depth=int(cfg["max_depth"]),
        max_expansions=int(cfg["max_expansions"]),
        time_limit=float(cfg["time_limit"]),
        max_states=int(cfg["max_states"]), route_cap=0,
        experiment="r2512:p0", compute_capabilities="none",
        return_states=True)
    states = res.get("_states") or []
    pairs, invalid, cap_union = [], 0, set()
    for st in states:
        if not st.get("steps"):
            continue
        tpl, err = RT.compile_template(st, hand, pool, opts, mode)
        if tpl is None:
            invalid += 1
            continue
        cap_union |= set(tpl.get("caps") or ())
        pairs.append((st, tpl))
    pairs = DM.dedupe_templates(pairs)
    by_cap = {}
    for st, tpl in pairs:
        for c in set(tpl.get("caps") or ()) & set(DM.WANT_CAPS):
            by_cap.setdefault(c, []).append((st, tpl))
    nd = DM.non_dominated(by_cap)
    reps, routes, seen_state = [], {}, set()
    for cap in DM.WANT_CAPS:
        for st, tpl in nd.get(cap) or ():
            meta = _tpl_meta(tpl)
            meta["cap"] = cap
            reps.append(meta)
            if id(st) in seen_state or len(routes) >= int(cfg["route_store_cap"]):
                continue
            seen_state.add(id(st))
            r = _store_route(pool, st, hand, deck, tpl)
            routes[r["route_id"]] = r
    out = {
        "vector": K.vec_key(vector), "hvec": list(hvec),
        "hand_key": K.vec_key(hvec), "mode": mode,
        "status": res.get("status"),
        "stats": res.get("stats"), "n_states": len(states),
        "invalid_templates": invalid,
        "n_templates": len(pairs),
        "model_caps": sorted(cap_union),
        "non_dominated": reps,
        "nd_by_cap": {c: len(v) for c, v in nd.items()},
        "routes": routes,
        "n_routes_stored": len(routes),
        "seconds": round(time.time() - t0, 2),
        "cfg": cfg,
    }
    return out


def hand_vector_task(args):
    vkey, hkey, mode, cfg = args
    path = cache_file(vkey, hkey, mode)
    if path.exists() and not cfg.get("force"):
        import json
        return {"vkey": vkey, "hkey": hkey, "skipped": True,
                "n_states": json.loads(path.read_text(encoding="utf-8"))
                .get("n_states")}
    doc = solve_hand_vector(K.vec_from_key(vkey), K.vec_from_key(hkey),
                            mode=mode, cfg=cfg)
    import json
    import os
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"),
                  default=str)
    os.replace(tmp, path)
    return {"vkey": vkey, "hkey": hkey, "skipped": False,
            "status": doc["status"], "n_states": doc["n_states"],
            "n_routes": doc["n_routes_stored"], "seconds": doc["seconds"]}


def cache_file(vkey, hkey, mode="strict", sub="p0"):
    from experiments.circular_v2.r2512 import paths as P
    return P.ensure_cache(sub) / mode / str(vkey) / (str(hkey) + ".json")


def all_tasks(mode="strict", cfg=None, vectors=None, hands=None):
    vecs = vectors or [K.vec_from_key(v) for v in K.P0_VECTORS]
    tasks = []
    for x in vecs:
        for h in RT.legal_hands(x):
            hk = K.vec_key(h)
            if hands and hk not in hands:
                continue
            tasks.append((K.vec_key(x), hk, mode, cfg or {}))
    return tasks
