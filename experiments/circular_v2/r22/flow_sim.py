"""Resource-flow simulation for a trajectory segment."""
from collections import Counter, defaultdict

from . import resources as RS
from .extract_ops import LOC_ZONE
from . import extract_ops as EO

TRIGGER_EVENTS = {
    "SUMMONED": {"EVENT_SUMMON", "EVENT_SUMMON_SUCCESS"},
    "SPSUMMONED": {"EVENT_SPSUMMON", "EVENT_SPSUMMON_SUCCESS"},
    "DESTROYED": {"EVENT_DESTROY", "EVENT_DESTROYED"},
    "SENT_TO_GRAVE": {"EVENT_SENDTOGRAVE", "EVENT_TO_GRAVE"},
    "BANISHED": {"EVENT_REMOVE", "EVENT_BANISHED"},
    "FLIP_SUMMONED": {"EVENT_FLIP", "EVENT_FLIP_SUCCESS"},
}


def _avail(prod_tokens, zone, code):
    return sum(t["count"] for t in (prod_tokens.get((zone, code)) or []))


def _pop_prod(prod_tokens, zone, code, n, i, causal):
    toks = prod_tokens.get((zone, code)) or []
    left = n
    while left > 0 and toks:
        t = toks[-1]
        take = min(left, t["count"])
        if t["step"] != i:
            causal.append({"from_step": t["step"], "to_step": i,
                           "code": code, "zone": zone, "kind": "consume"})
        t["count"] -= take
        left -= take
        if t["count"] <= 0:
            toks.pop()
    prod_tokens[(zone, code)] = toks
    return left


def _source_for(zone, code, consumed_by_code, deck_delta, deck_ref_codes):
    for (cz, cc) in consumed_by_code:
        if cc == code and cz != zone and cz in ("extra", "grave", "hand",
                                                "mzone", "szone", "removed"):
            return cz
    if deck_delta > 0:
        return "deck_search" if code in deck_ref_codes else "deck_random"
    if zone in ("mzone", "szone"):
        return "summoned"
    return "created"


def simulate(trace, a, b, viewer, ops):
    steps = trace.get("steps") or []
    before = steps[a]["post"] if a >= 0 else trace.get("init_state")
    after = steps[b]["post"]
    pool_init = RS.zone_counts(before)
    prod_tokens = {}
    init_consumed = Counter()
    ext_refs_max = Counter()
    generic_items = []
    generic_consumed = Counter()
    deck_req = Counter()
    deck_random_count = 0
    pending_deck = Counter()
    causal, activations, effect_uses = [], [], []
    produced_sources = defaultdict(list)
    step_moves = []
    pending_moves = defaultdict(list)
    op_by_step = {o["step_i"]: o for o in ops}
    pending_triggers = []
    material_covered = set()
    material_groups = []
    material_by_source = {}
    for i in range(a + 1, b + 1):
        s = steps[i]
        pre, post = s["pre"], s["post"]
        if not pre or not post:
            continue
        mv = RS.diff_zones(pre, post)
        consumed_by_code = Counter()
        for e in mv["consumed"]:
            consumed_by_code[(e["zone"], e["code"])] += e["count"]
        refs = [c for c in (s.get("cards") or [])
                if c.get("player") == viewer and c.get("code") is not None]
        role = (op_by_step.get(i) or {}).get("role")
        deck_refs = [c for c in refs if c.get("location") == 1]
        deck_ref_codes = Counter(c["code"] for c in deck_refs)
        concrete = [c for c in refs if c.get("location") != 1]
        ext_list = []
        for c in concrete:
            zone = EO.loc_to_zone(c.get("location"))
            code = c["code"]
            if not zone or zone == "deck":
                continue
            if _avail(prod_tokens, zone, code) > 0:
                toks = prod_tokens[(zone, code)]
                origin = toks[-1]["step"] if toks else None
                if origin is not None and origin != i:
                    causal.append({"from_step": origin, "to_step": i,
                                   "code": code, "zone": zone,
                                   "kind": "reference"})
            else:
                ext_list.append((zone, code))
        if role and (role.get("material_rule") or {}) and concrete:
            keys = []
            for c in concrete:
                zone = EO.loc_to_zone(c.get("location"))
                code = c["code"]
                if not zone or zone == "deck":
                    continue
                keys.append((zone, code))
                material_covered.add((zone, code))
            if keys:
                mrule = role["material_rule"]
                src = str(mrule.get("source") or "unknown")
                g = material_by_source.get(src)
                if g is None:
                    g = {"source": mrule.get("source"),
                         "material_rule": mrule, "covered": []}
                    material_by_source[src] = g
                    material_groups.append(g)
                g["covered"].extend(keys)
        elif role and ext_list:
            rem_cons = Counter(consumed_by_code)
            cons, prereq = [], []
            for zc in ext_list:
                if rem_cons[zc] > 0:
                    rem_cons[zc] -= 1
                    cons.append(zc)
                    generic_consumed[zc] += 1
                else:
                    prereq.append(zc)
            pats = list(role.get("patterns") or [])
            mrule = role.get("material_rule") or {}
            common = {"patterns": pats, "step": i,
                      "evidence": role.get("evidence") or {},
                      "material_rule": role.get("material_rule"),
                      "link_rating": mrule.get("link_rating"),
                      "same_level": bool(mrule.get("kind") ==
                                         "xyz_generic")}
            if cons:
                generic_items.append(dict(common, **{
                    "kind": "generic_card", "zone": role.get("zone"),
                    "location": role.get("location"),
                    "count": len(cons), "consume": True,
                }))
            if prereq:
                generic_items.append(dict(common, **{
                    "kind": "generic_card", "zone": role.get("zone"),
                    "location": role.get("location"),
                    "count": len(prereq), "consume": False,
                }))
        else:
            per_step = Counter(ext_list)
            for k, n in per_step.items():
                ext_refs_max[k] = max(ext_refs_max[k], n)
        db = RS.deck_count(pre, viewer)
        da = RS.deck_count(post, viewer)
        deck_delta = (db - da) if db is not None and da is not None else 0
        for code, n in deck_ref_codes.items():
            pending_deck[code] += n
        step_deck_specific = Counter()
        if deck_delta > 0:
            left = deck_delta
            for code in list(pending_deck.keys()):
                if left <= 0:
                    break
                take = min(left, pending_deck[code])
                if take > 0:
                    deck_req[code] += take
                    step_deck_specific[code] += take
                    pending_deck[code] -= take
                    left -= take
                if pending_deck[code] <= 0:
                    del pending_deck[code]
            if left > 0:
                deck_random_count += left
        op = s.get("op") or {}
        is_act = s.get("player") == viewer and (
            op.get("type") in ("activate", "chain") or
            (s.get("pt") == "SELECT_EFFECTYN" and op.get("type") == "yes"))
        if is_act:
            if op.get("code"):
                info = RS.effect_use_info(op, op.get("code"))
                act = {"code": op.get("code"), "desc": op.get("desc"),
                       "type": op.get("type"), "prompt": s.get("pt"),
                       "step": i, "hopt_name": bool(
                           info and info.get("hopt_name")),
                       "hopt_key": info.get("hopt_key") if info else None}
                activations.append(act)
                if info:
                    effect_uses.append(info)
        # trigger causal edges from prior summon/etc events
        if op.get("type") in ("chain", "activate") and op.get("code"):
            reqs = set(RS.feature(op.get("code")).get("requirements") or [])
            hit = [p for p in pending_triggers if p["events"] & reqs]
            if hit:
                causal.append({"from_step": hit[-1]["step"], "to_step": i,
                               "code": op.get("code"), "zone": "trigger",
                               "kind": "event_trigger",
                               "events": sorted(hit[-1]["events"] & reqs)})
        consumed_remaining = dict(consumed_by_code)
        for zone, code in list(consumed_by_code.keys()):
            n = consumed_by_code[(zone, code)]
            left = _pop_prod(prod_tokens, zone, code, n, i, causal)
            if left > 0:
                init_consumed[(zone, code)] += left
        for e in mv["produced"]:
            zone, code, n = e["zone"], e["code"], e["count"]
            src, matched = None, 0
            for (cz, cc), rem in list(consumed_remaining.items()):
                if cc != code or cz == zone or rem <= 0 or matched >= n:
                    continue
                take = min(n - matched, rem)
                consumed_remaining[(cz, cc)] -= take
                matched += take
                src = src or cz
                step_moves.append({
                    "step": i, "code": code, "from_zone": cz,
                    "to_zone": zone, "count": take, "source": cz})
            if src is None:
                if deck_delta > 0 and step_deck_specific.get(code, 0) > 0:
                    step_deck_specific[code] -= 1
                    src = "deck_search"
                elif pending_moves.get(code):
                    pm = pending_moves[code].pop(0)
                    src = pm["from_zone"]
                    step_moves.append({
                        "step": i, "code": code, "from_zone": src,
                        "to_zone": zone, "count": n, "source": src})
                elif deck_delta > 0:
                    src = "deck_random"
                elif zone in ("mzone", "szone"):
                    src = "summoned"
                else:
                    src = "created"
            produced_sources[(zone, code)].append(src)
            prod_tokens.setdefault((zone, code), []).append({
                "step": i, "count": n})
        for (cz, cc), rem in consumed_remaining.items():
            if rem > 0 and cz in ("hand", "extra", "grave", "removed",
                                  "mzone", "szone", "overlay", "fzone"):
                pending_moves[cc].append({"from_zone": cz, "step": i,
                                          "count": rem})
        ev_names = set(s.get("event_names") or [])
        trig = set()
        for nm in ev_names:
            trig |= TRIGGER_EVENTS.get(nm, set())
        if trig:
            pending_triggers.append({"step": i, "events": trig})
        pending_triggers = pending_triggers[-8:]
    for code, n in pending_deck.items():
        if n > 0:
            deck_req[code] += n
    return {
        "before": before, "after": after,
        "pool_init": pool_init, "init_consumed": init_consumed,
        "ext_refs_max": ext_refs_max, "generic_items": generic_items,
        "generic_consumed": generic_consumed,
        "deck_req": deck_req, "deck_random_count": deck_random_count,
        "causal_edges": causal, "activations": activations,
        "effect_uses": effect_uses, "produced_sources": {
            f"{z}|{c}": sorted(set(v))
            for (z, c), v in produced_sources.items()},
        "step_moves": step_moves,
        "material_groups": material_groups,
        "material_covered": sorted(material_covered),
        "normal_summon": any(
            (s.get("player") == viewer and s.get("pt") == "SELECT_IDLECMD"
             and (s.get("op") or {}).get("type") in ("summon", "mset"))
            for s in steps[a + 1:b + 1]),
    }
