"""Directed-state scenarios S1-S2."""
from .verify_engine import Driver, find, no_chain, replayable
from .verify_common import (FILL, WITCH, SHENZHI, FORCE, MOON, ZHIYAN,
                            ICE, DARKLORD, GUARD, TEMPLE, _spec,
                            _chain_take_witch, _stop_after_witch,
                            _has_code, _count_code)


def s1_shenzhi():
    spec = _spec(
        "e1_shenzhi", hand=[GUARD],
        szone=[{"code": WITCH, "position": 0x0A, "sequence": 0}],
        opp_szone=[{"code": SHENZHI, "position": 0x0A, "sequence": 0}],
        opp_hand=[FILL, FILL])
    d = Driver(spec)

    def choose(p, raw, st, snap):
        if p["name"] == "SELECT_IDLECMD" and p.get("player") == 0 and \
                not st.get("summoned"):
            c = find(raw, prefix="summon:c%d" % GUARD)
            if c is not None:
                st["summoned"] = True
                return c
        if p["name"] == "SELECT_CHAIN":
            if not st.get("negator"):
                c = find(raw, substr="c%d" % SHENZHI)
                if c is not None:
                    st["negator"] = True
                    return c
            c = _chain_take_witch(raw, st, st["i"])
            if c is not None:
                return c
            return no_chain(raw)
        return raw[0]

    r = d.run(choose, _stop_after_witch)
    d.close()
    ev = r["events"]
    fin = r["final_raw_zones"]
    checks = {
        "summon_attempted": bool(r["st"].get("summoned")),
        "negator_activated": _has_code(ev, "chain_activate", SHENZHI),
        "negator_lp_cost_paid": r["final"]["lp"][1] == 4000,
        "witch_legal_option_observed": bool(r["st"].get("witch")),
        "witch_activated": _has_code(ev, "chain_activate", WITCH),
        "witch_resolved_gain": len(fin["1"]["hand"]) == 0 and
        len(fin["1"]["szone"]) == 0,
        "our_monster_negated": len(fin["0"]["mzone"]) == 0,
        "witch_sent_to_grave": WITCH in [x["code"] for x in fin["0"]["grave"]],
    }
    return {
        "id": "S1_E1_shenzhi", "stage": "engine-resolvable",
        "expected_gain": all(checks.values()),
        "directed_state": True,
        "hypothesis": "神之宣告无效我方通常召唤 -> 魔女的一击合法发动并破坏对方手卡/场上",
        "spec_summary": {"our_hand": [GUARD], "our_szone": [WITCH],
                         "opp_szone": [SHENZHI], "opp_hand": 2},
        "checks": checks, "result": replayable(r),
    }


def s2_force_swap_ice():
    spec = _spec(
        "e4_force_ice", hand=[FORCE, MOON],
        mzone=[{"code": ICE, "position": 0x01, "sequence": 0}],
        szone=[{"code": WITCH, "position": 0x0A, "sequence": 0}],
        opp_mzone=[{"code": GUARD, "position": 0x01, "sequence": 0}],
        opp_hand=[FILL, FILL])
    d = Driver(spec)

    def choose(p, raw, st, snap):
        i = st["i"]
        if p["name"] == "SELECT_IDLECMD" and p.get("player") == 0:
            if not st.get("force"):
                c = find(raw, prefix="activate:c%d:" % FORCE)
                if c is not None:
                    st["force"] = True
                    return c
            if st.get("force") and not st.get("moon"):
                c = find(raw, prefix="activate:c%d:" % MOON)
                if c is not None:
                    st["moon"] = True
                    st["moon_i"] = i
                    return c
        if p["name"] == "SELECT_CARD":
            if st.get("moon"):
                c = find(raw, substr="c%d@p1" % ICE)
                if c is not None:
                    st["moon_target"] = True
                    return c
            return raw[0]
        if p["name"] == "SELECT_CHAIN":
            c = _chain_take_witch(raw, st, i)
            if c is not None:
                return c
            return no_chain(raw)
        return raw[0]

    r = d.run(choose, _stop_after_witch)
    d.close()
    ev = r["events"]
    fin = r["final_raw_zones"]
    swap_seen = any(
        [x["code"] for x in x["snap"]["zones"]["0"]["mzone"]] == [GUARD] and
        [x["code"] for x in x["snap"]["zones"]["1"]["mzone"]] == [ICE]
        for x in r["step_snaps"])
    checks = {
        "force_activated": bool(r["st"].get("force")),
        "control_swap_observed": swap_seen,
        "moon_targeted_opponent_ice": bool(r["st"].get("moon_target")),
        "ice_negated_moon": _has_code(ev, "chain_activate", ICE),
        "moon_chain_negated": _has_code(ev, "chain_negated"),
        "witch_legal_option_observed": bool(r["st"].get("witch")),
        "witch_resolved_gain": len(fin["1"]["hand"]) == 0 and
        len(fin["1"]["mzone"]) == 0,
        "our_resources_spent": all(x in [e["code"] for e in fin["0"]["grave"]]
                                   for x in (FORCE, MOON, WITCH)),
        "our_grave_has_ice_owner": ICE in
        [e["code"] for e in fin["0"]["grave"]],
        "opp_grave_has_hand_cards": len(fin["1"]["grave"]) >= 2,
    }
    return {
        "id": "S2_E4_force_swap_ice", "stage": "engine-resolvable",
        "expected_gain": all(checks.values()),
        "directed_state": True,
        "hypothesis": "强制转移(非取对象)把青冰白夜龙送给对方 -> 月之书取对象发动 -> 青冰白夜龙强制无效 -> 魔女的一击发动并破坏",
        "spec_summary": {"our_hand": [FORCE, MOON], "our_mzone": [ICE],
                         "our_szone": [WITCH], "opp_mzone": [GUARD],
                         "opp_hand": 2},
        "checks": checks, "result": replayable(r),
    }
