"""Backward-search setup: material sets, metrics and config."""
import hashlib
import itertools
import json
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import procedures as PR

from . import grant_rule as GR
from . import schema as S

def _target_proc(target):
    spec = PR.procedure(int(target))
    if spec.get("kind") != "xyz":
        return None
    return spec

def _material_sets(target, spec, cfg, grant_source, material_card):
    lv, cnt = spec.get("level"), spec.get("count")
    filt = spec.get("filter") or {}
    if not isinstance(lv, int) or not isinstance(cnt, int):
        return [], 0
    pool = Counter(cfg["deck_full"].get("main") or ())
    cands = sorted({cid for cid in pool if int(cid) != int(target)
                    and C.level(int(cid)) == lv
                    and S.matches_filter(int(cid), filt)})
    if grant_source and int(grant_source) not in cands:
        return [], len(cands)
    required = int(material_card) if material_card else None
    if required and required not in cands:
        return [], len(cands)
    if required:
        cands_rest = [c for c in cands if c != required]
        sets = []
        for rest in itertools.combinations_with_replacement(cands_rest, cnt - 1):
            ms = (required,) + rest
            c = Counter(ms)
            if all(pool[k] >= n for k, n in c.items()):
                sets.append(ms)
    else:
        sets = []
        for ms in itertools.combinations_with_replacement(cands, cnt):
            c = Counter(ms)
            if all(pool[k] >= n for k, n in c.items()):
                sets.append(ms)
    if grant_source:
        sets = [ms for ms in sets if int(grant_source) in ms]
    if cfg.get("material_filter"):
        mf = cfg["material_filter"]
        sets = [ms for ms in sets if any(S.matches_filter(c, mf) for c in ms)]
    excl = set(int(x) for x in (cfg.get("material_exclude") or ()))
    if excl:
        sets = [ms for ms in sets if not (set(ms) & excl)]
    # Heuristic order only; no candidate is excluded.
    target_codes = set(C.setcodes(int(target)))
    field = Counter(cid["code"] if isinstance(cid, dict) else cid
                    for cid in cfg["field_specs"])
    grave = Counter(cfg["grave_specs"])

    def cost(ms):
        score = 0
        for cid, n in Counter(ms).items():
            if grant_source and int(cid) == int(grant_source):
                score -= 10 * n
            if target_codes & set(C.setcodes(int(cid))):
                score -= 5 * n
            if S.self_special_schemas(int(cid)):
                score -= 3 * n
            have = field.get(cid, 0) + (cfg["fixed_hand"] or {}).get(cid, 0) \
                + grave.get(cid, 0)
            score -= 4 * min(n, have)
            score += 2 * max(0, n - have)
            if not (target_codes & set(C.setcodes(int(cid)))) and \
                    not S.self_special_schemas(int(cid)):
                score += 4 * n
        return (score, ms)
    sets.sort(key=cost)
    return sets, len(cands)

def _plan_hash(steps):
    text = json.dumps(steps, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def _summary(world):
    return {
        "mzone": [{"cid": e["cid"], "normal": bool(e.get("normal")),
                   "mats": [world.ents[m]["cid"] for m in e.get("mats") or ()]}
                  for e in world.zone("MZONE")],
        "hand": dict(world.cids("HAND") and Counter(world.cids("HAND")) or {}),
        "grave": dict(Counter(world.cids("GRAVE"))),
        "removed": dict(Counter(world.cids("REMOVED"))),
        "extra": dict(Counter(world.cids("EXTRA"))),
        "normal_used": world.normal_used,
        "events": list(world.events[-12:]),
        "granted": list(world.granted),
    }

def _metrics(steps, final, hand_req, deck_used, extra_used):
    normal = sum(1 for s in steps if s.get("op") == "normal_summon")
    xyz = sum(1 for s in steps if s.get("op") == "xyz_summon")
    hand_cost = sum(1 for s in steps for c in (s.get("costs") or ())
                    if c.get("zone") == "HAND")
    return {
        "specified_hand_count": sum(hand_req.values()),
        "generic_hand_cost_count": hand_cost,
        "normal_summon_steps": normal,
        "xyz_summon_steps": xyz,
        "deck_targets": dict(deck_used),
        "extra_requirements": dict(extra_used),
        "normal_used_final": final.normal_used,
        "remaining_hand": dict(Counter(final.cids("HAND"))),
        "field_count": len(final.zones["MZONE"]),
        "granted_capabilities": [g.get("cap") for g in final.granted],
    }

def _mk_cfg(deck, hand, field, grave, szone, normal_used, max_hand,
            goal, material_card, material_filter, opp_field=None):
    fixed = Counter(int(x) for x in hand) if hand is not None else None
    infer = fixed is None
    field_specs = [dict(x) if isinstance(x, dict) else {"code": int(x)}
                   for x in field]
    field_all = Counter(int(x["code"]) for x in field_specs)
    grave_specs = [int(x) for x in grave]
    szone_specs = [dict(x) if isinstance(x, dict) else {"code": int(x)}
                   for x in szone]
    main = Counter(int(x) for x in deck.get("main") or ())
    extra = Counter(int(x) for x in deck.get("extra") or ())
    if fixed is not None:
        if any(fixed[c] > main[c] for c in fixed):
            raise ValueError("fixed hand exceeds deck")
        main -= fixed
    main -= field_all
    main -= Counter(grave_specs)
    target = int(goal["target"])
    return {
        "deck_full": {"main": list(Counter(deck.get("main") or ()).elements()),
                      "extra": list(deck.get("extra") or ())},
        "deck_avail": main, "extra_total": extra, "target": target,
        "target_setcodes": list(C.setcodes(target)),
        "fixed_hand": fixed, "infer": infer,
        "hand_limit": int(max_hand if max_hand is not None else
                          (len(hand) if fixed is not None else 5)),
        "field_specs": field_specs, "field_all": field_all,
        "grave_specs": grave_specs, "szone_specs": szone_specs,
        "normal_used": bool(normal_used), "emz": any(
            bool(x.get("emz")) for x in field_specs),
        "material_card": material_card, "material_filter": material_filter,
        "material_exclude": list(goal.get("material_exclude") or ()),
        "goal_level": goal.get("goal_level") or "G3",
        "granted_by": goal.get("granted_by"),
        "opp_field": list(opp_field or ()),
    }
