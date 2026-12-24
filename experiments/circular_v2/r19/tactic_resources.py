"""Extract resource and dependency facts from a traced real winning route."""
from collections import Counter, defaultdict

from ..r16 import decks
from ..r18 import v2_features as VF
from . import tactic_trace as TT

OWN = 1


def _own_hand_counts(snap, viewer=OWN):
    if not snap:
        return Counter()
    return Counter(c.get("code", 0) for c in
                   snap["zones"][str(viewer)].get("hand", []) if c.get("code"))


def _move_side(m, key):
    d = m.get(key) or {}
    return d.get("player"), d.get("location"), d.get("sequence")


def infer_cost_predicate(candidate_codes, hand_codes):
    cand = set(int(c) for c in candidate_codes)
    allh = set(int(c) for c in hand_codes)
    if cand == allh:
        return {"kind": "any", "eligible_observed": sorted(cand)}
    preds = []
    metas = {c: decks.card_data(c) for c in allh}
    tests = [
        ("monster", lambda cd: bool(cd and (cd["type"] & 1))),
        ("spell", lambda cd: bool(cd and (cd["type"] & 2))),
        ("trap", lambda cd: bool(cd and (cd["type"] & 4))),
        ("level_le4", lambda cd: bool(cd and (cd["type"] & 1) and
                                      (cd["level"] & 0xff) <= 4)),
        ("level_ge5", lambda cd: bool(cd and (cd["type"] & 1) and
                                      (cd["level"] & 0xff) >= 5)),
    ]
    for name, fn in tests:
        if {c for c in allh if fn(metas.get(c))} == cand:
            preds.append({"kind": name})
    attrs = {metas[c]["attribute"] for c in allh if metas.get(c)} if allh else set()
    for a in attrs:
        if {c for c in allh if metas.get(c) and metas[c]["attribute"] == a} == cand:
            preds.append({"kind": "attribute", "value": a})
    races = {metas[c]["race"] for c in allh if metas.get(c)} if allh else set()
    for r in races:
        if {c for c in allh if metas.get(c) and metas[c]["race"] == r} == cand:
            preds.append({"kind": "race", "value": r})
    lvls = {metas[c]["level"] & 0xff for c in allh if metas.get(c)} if allh else set()
    for lv in lvls:
        if {c for c in allh if metas.get(c) and
                (metas[c]["level"] & 0xff) == lv} == cand:
            preds.append({"kind": "level", "value": lv})
    if preds:
        return {"kind": "predicate", "predicates": preds,
                "eligible_observed": sorted(cand)}
    return {"kind": "observed_only", "eligible_observed": sorted(cand),
            "ambiguous": True}


def extract_resources(trace, spec, viewer=OWN):
    steps = trace.get("steps") or []
    ev = TT.compact_events_for_tactic(trace.get("events") or [])
    root = trace.get("root_snap") or {}
    init_hand = _own_hand_counts(root, viewer)
    first_own = trace.get("first_own_idx")
    if first_own is not None:
        for dr in ev["draws"]:
            if dr["player"] == viewer and dr["step"] >= first_own:
                for c in dr["codes"]:
                    init_hand[c] += 1
                break
    root_remaining = Counter(init_hand)
    hand_avail = Counter(init_hand)
    deck_net = Counter()
    deck_min = Counter()
    extra_net = Counter()
    extra_min = Counter()
    moves = ev["moves"]
    moves_by_step = defaultdict(list)
    for m in moves:
        moves_by_step[m["step"]].append(m)
    deck_removals, extra_removals = [], []
    search_targets, deck_sends, deck_ss, deck_banish = [], [], [], []
    grave_deps, banish_deps = [], []
    used_hand = Counter()
    used_hand_detail = []
    generic_costs = []
    placements = []
    link_usage = []
    chain_acts = ev["chain_activations"]
    chains_by_step = defaultdict(list)
    for c in chain_acts:
        chains_by_step[c["step"]].append(c)
    set_cards = defaultdict(int)
    delayed_sets = []
    hopt_effects = []
    hopt_groups = []
    normal_summons = 0
    restrictions_seen = []
    last_restrictions = None
    mzone_seqs = set()
    attacks = []
    damage_sources = {"battle": [], "effect": []}
    pay_lp = list(ev["pay_lp"])
    recover = list(ev["recover"])
    random_events = list(ev["random"])
    opponent_actions = []
    opponent_chain_acts = []
    pending_attack = None
    for i, st in enumerate(steps):
        if st.get("mismatch"):
            break
        idx = st["i"]
        if idx == trace.get("first_own_idx"):
            hand_avail = Counter(init_hand)
            root_remaining = Counter(init_hand)
            for dr in ev["draws"]:
                if dr["player"] == viewer and dr["step"] >= idx:
                    for c in dr["codes"]:
                        hand_avail[c] -= 1
                    break
        restr = st.get("restrictions") or {}
        if restr and restr != last_restrictions:
            restrictions_seen.append({"step": idx, "restrictions": restr})
            last_restrictions = restr
        p = st.get("player")
        lab = st.get("label") or ""
        pref = lab.split(":", 1)[0]
        if p != viewer:
            opponent_actions.append({"step": idx, "prompt": st.get("pt"),
                                     "label": lab})
        if p == viewer:
            if pref == "summon":
                normal_summons += 1
            hand_moved_here = {m["code"] for m in moves_by_step.get(idx, [])
                               if _move_side(m, "from")[0] == viewer and
                               _move_side(m, "from")[1] == 2}
            for c in chains_by_step.get(idx, []):
                if c.get("controller") != viewer:
                    opponent_chain_acts.append(c)
                    continue
                if c.get("location") == 2 and c["code"] not in hand_moved_here:
                    if root_remaining.get(c["code"], 0) > 0:
                        root_remaining[c["code"]] -= 1
                        used_hand[c["code"]] += 1
                        used_hand_detail.append({
                            "step": idx, "code": c["code"], "to": "hand_activate",
                            "reason": None, "label": lab})
                eff = VF.effect_info(c["code"], c.get("desc_index"))
                if eff and eff.get("count_limit") is not None:
                    rec = {"step": idx, "code": c["code"],
                           "effect_id": eff.get("effect_id"),
                           "count_limit": eff.get("count_limit"),
                           "count_limit_group": eff.get("count_limit_group")}
                    hopt_effects.append(rec)
                    if eff.get("count_limit_group") is not None:
                        hopt_groups.append(eff["count_limit_group"])
        # own hand selection / cost inference
        if p == viewer and st.get("pt") in (
                "SELECT_CARD", "SELECT_UNSELECT_CARD", "SELECT_TRIBUTE",
                "SELECT_RELEASE", "SELECT_SUM"):
            ch_cards = st.get("chosen_cards") or []
            ch_hand = [c["code"] for c in ch_cards
                       if (c.get("info") or {}).get("player") == viewer and
                       (c.get("info") or {}).get("location") == 2]
            prompt_hand = [c["code"] for c in (st.get("prompt_cards") or [])
                           if (c.get("info") or {}).get("player") == viewer and
                           (c.get("info") or {}).get("location") == 2]
            if ch_hand:
                step_moves = moves_by_step.get(idx, [])
                dests = []
                for m in step_moves:
                    fp, fl, _ = _move_side(m, "from")
                    tp, tl, _ = _move_side(m, "to")
                    if fp == viewer and fl == 2:
                        dests.append((m["code"], tl))
                ch_codes_activated = {c["code"] for c in
                                      chains_by_step.get(idx, [])}
                cost_like = any(tl in (16, 32, 1) for _c, tl in dests) and \
                    not (set(ch_hand) & ch_codes_activated)
                if st.get("pt") in ("SELECT_TRIBUTE", "SELECT_RELEASE"):
                    cost_like = True
                if cost_like:
                    avail_codes = [c for c, n in hand_avail.items() if n > 0]
                    pred = infer_cost_predicate(prompt_hand or avail_codes,
                                                avail_codes)
                    generic_costs.append({
                        "step": idx, "prompt": st.get("pt"),
                        "need": len(ch_hand), "chosen_codes": ch_hand,
                        "candidate_codes": sorted(set(prompt_hand)),
                        "predicate": pred,
                        "prompt_cards_hand": len(prompt_hand)})
        if p == viewer and st.get("pt") == "SELECT_PLACE":
            cell = lab.split(":", 1)[1].split(",")[0] if ":" in lab else ""
            try:
                pl, loc, seq = (int(x) for x in cell.split("/"))
            except Exception:
                pl = loc = seq = -1
            if pl == viewer:
                placements.append({"step": idx, "loc": loc, "seq": seq})
                if loc == 4:
                    mzone_seqs.add(seq)
        # events of this step
        for m in moves_by_step.get(idx, []):
            fp, fl, fs = _move_side(m, "from")
            tp, tl, ts = _move_side(m, "to")
            code = int(m["code"])
            if fp == viewer and fl == 2:
                used_hand_detail.append({
                    "step": idx, "code": code, "to": tl,
                    "reason": m.get("reason"), "label": lab})
                if root_remaining.get(code, 0) > 0:
                    root_remaining[code] -= 1
                    used_hand[code] += 1
            if fp == viewer and fl == 1:
                deck_net[code] += 1
                deck_min[code] = max(deck_min[code], deck_net[code])
                rec = {"step": idx, "code": code, "to": tl,
                       "reason": m.get("reason")}
                deck_removals.append(rec)
                if tl == 2:
                    search_targets.append(rec)
                elif tl == 16:
                    deck_sends.append(rec)
                elif tl == 4:
                    deck_ss.append(rec)
                elif tl == 32:
                    deck_banish.append(rec)
            if tp == viewer and tl == 1 and fl != 1:
                deck_net[code] -= 1
            if fp == viewer and fl == 64:
                extra_net[code] += 1
                extra_min[code] = max(extra_min[code], extra_net[code])
                extra_removals.append({"step": idx, "code": code, "to": tl})
            if tp == viewer and tl == 64 and fl != 64:
                extra_net[code] -= 1
            if fp == viewer and fl == 16:
                grave_deps.append({"step": idx, "code": code, "to": tl})
            if fp == viewer and fl == 32:
                banish_deps.append({"step": idx, "code": code, "to": tl})
            if fp == viewer and fl == 2 and tl == 4 and code:
                if VF.meta(code).get("link"):
                    link_usage.append({"step": idx, "code": code,
                                       "seq": ts,
                                       "rating": VF.meta(code).get("level")})
            if tp == viewer and tl == 4 and ts is not None:
                mzone_seqs.add(ts)
        for s in ev["sets"]:
            if s["step"] == idx:
                set_cards[s["code"]] = idx
        for s in ev["summons"]:
            if s["step"] == idx and (s.get("info") or {}).get("player") == viewer:
                pass
        for atk in ev["attacks"]:
            if atk["step"] == idx:
                attacks.append(atk)
                pending_attack = atk
        step_dmg = [d for d in ev["damages"] if d["step"] == idx]
        if step_dmg:
            for d in step_dmg:
                if d["player"] == (viewer ^ 1):
                    if pending_attack is not None:
                        damage_sources["battle"].append(
                            {"step": idx, "amount": d["amount"],
                             "attacker": pending_attack["attacker"]})
                    else:
                        damage_sources["effect"].append(
                            {"step": idx, "amount": d["amount"]})
        if any(b["step"] == idx for b in ev["battles"]):
            pending_attack = None
        # draws update hand
        for dr in ev["draws"]:
            if dr["step"] == idx and dr["player"] == viewer:
                for c in dr["codes"]:
                    hand_avail[c] += 1
        for m in moves_by_step.get(idx, []):
            fp, fl, _ = _move_side(m, "from")
            tp, tl, _ = _move_side(m, "to")
            if fp == viewer and fl == 2:
                hand_avail[m["code"]] -= 1
            if tp == viewer and tl == 2:
                hand_avail[m["code"]] += 1
    for c in chain_acts:
        if c.get("location") == 8 and c.get("controller") == viewer:
            if set_cards.get(c["code"]) is not None and \
                    c["step"] > set_cards[c["code"]]:
                delayed_sets.append({"code": c["code"],
                                     "set_step": set_cards[c["code"]],
                                     "activate_step": c["step"]})
    # chain lengths
    max_chain, cur = 0, 0
    for _step, e in (trace.get("events") or []):
        if e.get("kind") == "chain_activate":
            cur += 1
            max_chain = max(max_chain, cur)
        elif e.get("kind") == "chain_end":
            cur = 0
    opp_root = {}
    if root:
        z = root["zones"]["0"]
        opp_root = {
            "hand_count": len(z.get("hand", [])),
            "deck_count": (root.get("deck_counts") or [0, 0])[0],
            "mzone": [(c.get("code"), c.get("position")) for c in z.get("mzone", [])],
            "szone": [(c.get("code"), c.get("position")) for c in z.get("szone", [])],
            "grave_count": len(z.get("grave", [])),
            "removed_count": len(z.get("removed", [])),
            "extra_count": len(z.get("extra", [])),
        }
    final = trace.get("final_snap") or {}
    final_board = {
        "mzone": [(c.get("code"), c.get("sequence"), c.get("position"))
                  for c in (final.get("zones", {}).get(str(viewer), {})
                            .get("mzone", []))],
        "szone": [(c.get("code"), c.get("sequence"), c.get("position"))
                  for c in (final.get("zones", {}).get(str(viewer), {})
                            .get("szone", []))],
        "lp": final.get("lp"),
        "deck_counts": final.get("deck_counts"),
    }
    used_features = {}
    for c in used_hand:
        f = VF.features(c)
        used_features[c] = {
            "ss_restrict": f.get("ss_restrict"),
            "attack_restrict": f.get("attack_restrict"),
            "activate_restrict": f.get("activate_restrict"),
            "special_summon": f.get("special_summon"),
            "search": f.get("search"), "draw": f.get("draw"),
            "from_grave": f.get("from_grave"), "from_deck": f.get("from_deck"),
        }
    return {
        "initial_hand": dict(init_hand),
        "used_initial_hand": dict(used_hand),
        "unused_initial_hand": {c: n for c, n in root_remaining.items() if n > 0},
        "used_hand_detail": used_hand_detail,
        "deck_min": {int(k): int(v) for k, v in deck_min.items() if v > 0},
        "deck_removals": deck_removals,
        "search_targets": search_targets, "deck_sends": deck_sends,
        "deck_special_summons": deck_ss, "deck_banishes": deck_banish,
        "extra_min": {int(k): int(v) for k, v in extra_min.items() if v > 0},
        "extra_removals": extra_removals,
        "grave_dependencies": grave_deps, "banish_dependencies": banish_deps,
        "generic_costs": generic_costs,
        "normal_summon_count": normal_summons,
        "hopt_effects": hopt_effects, "hopt_groups": hopt_groups,
        "restrictions_seen": restrictions_seen,
        "used_card_features": used_features,
        "placements": placements, "mzone_sequences": sorted(mzone_seqs),
        "link_usage": link_usage,
        "delayed_effects": delayed_sets, "max_chain_length": max_chain,
        "attack_order": attacks, "damage_sources": damage_sources,
        "pay_lp": pay_lp, "recover": recover,
        "random_events": random_events,
        "opponent_root": opp_root, "opponent_actions": opponent_actions,
        "opponent_chain_activations": opponent_chain_acts,
        "final_board": final_board,
        "chain_activation_count": len(chain_acts),
    }
