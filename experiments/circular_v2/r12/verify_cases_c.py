"""Directed-state scenarios S5 and counterfactual."""
from .verify_engine import Driver, find, no_chain, replayable
from .verify_common import (FILL, WITCH, SHENZHI, FORCE, MOON, ZHIYAN,
                            ICE, DARKLORD, GUARD, TEMPLE, _spec,
                            _chain_take_witch, _stop_after_witch,
                            _has_code, _count_code)


def _temple_policy(st, set_w_key="set_w"):
    def choose(p, raw, st2, snap):
        i = st2["i"]
        if p["name"] == "SELECT_IDLECMD" and p.get("player") == 0:
            if not st2.get(set_w_key):
                c = find(raw, prefix="sset:c%d" % WITCH)
                if c is not None:
                    st2[set_w_key] = True
                    return c
            if st2.get(set_w_key) and not st2.get("moon"):
                c = find(raw, prefix="activate:c%d:" % MOON)
                if c is not None:
                    st2["moon"] = True
                    st2["moon_i"] = i
                    return c
        if p["name"] == "SELECT_CARD":
            if st2.get("moon"):
                c = find(raw, substr="c%d@p1" % ICE)
                if c is not None:
                    return c
            return raw[0]
        if p["name"] == "SELECT_CHAIN":
            c = _chain_take_witch(raw, st2, i)
            if c is not None:
                return c
            return no_chain(raw)
        return raw[0]
    return choose


def s5_temple_same_turn():
    spec = _spec(
        "e5_temple", hand=[WITCH, MOON], szone=[
            {"code": TEMPLE, "position": 0x04, "sequence": 1}],
        opp_mzone=[{"code": ICE, "position": 0x01, "sequence": 0}],
        opp_hand=[FILL, FILL])
    d = Driver(spec)
    r = d.run(_temple_policy({}), _stop_after_witch)
    d.close()
    ev = r["events"]
    fin = r["final_raw_zones"]
    checks = {
        "witch_set_this_turn": bool(r["st"].get("set_w")),
        "moon_activated": bool(r["st"].get("moon")),
        "ice_negated_moon": _has_code(ev, "chain_activate", ICE),
        "witch_legal_same_turn": bool(r["st"].get("witch")),
        "witch_resolved_gain": len(fin["1"]["hand"]) == 0 and
        len(fin["1"]["mzone"]) == 0,
        "temple_still_on_field": TEMPLE in
        [e["code"] for e in fin["0"]["szone"]],
    }
    return {
        "id": "S5_E5_temple_same_turn", "stage": "engine-resolvable",
        "expected_gain": all(checks.values()),
        "directed_state": True,
        "hypothesis": "王家的神殿在场：魔女的一击在盖放当回合即可发动（E5 减少回合需求）",
        "spec_summary": {"our_hand": [WITCH, MOON], "our_szone": [TEMPLE],
                         "opp_mzone": [ICE], "opp_hand": 2},
        "checks": checks, "result": replayable(r),
    }


def s5b_no_temple_counterfactual():
    spec = _spec(
        "e5_no_temple", hand=[WITCH, MOON],
        opp_mzone=[{"code": ICE, "position": 0x01, "sequence": 0}],
        opp_hand=[FILL, FILL])
    d = Driver(spec)

    def stop(st, snap2, session, i):
        return bool(st.get("moon")) and not snap2.get("chain") and \
            i >= st.get("moon_i", 0) + 8

    r = d.run(_temple_policy({}), stop)
    d.close()
    ev = r["events"]
    fin = r["final_raw_zones"]
    checks = {
        "witch_set_this_turn": bool(r["st"].get("set_w")),
        "moon_activated": bool(r["st"].get("moon")),
        "ice_negated_moon": _has_code(ev, "chain_activate", ICE) or
        any(x["label"] and "c%d" % ICE in str(x["label"])
            for x in r["step_snaps"]),
        "witch_never_legal": not any(
            "c%d" % WITCH in str(x.get("labels"))
            for x in r["legal_observed"]),
        "no_gain": len(fin["1"]["hand"]) == 2 and
        [e["code"] for e in fin["1"]["mzone"]] == [ICE],
    }
    return {
        "id": "S5b_no_temple_counterfactual",
        "stage": "counterexample-rule", "expected_gain": False,
        "directed_state": True,
        "hypothesis": "无王家的神殿时，盖放当回合的魔女的一击不可发动（对照）",
        "spec_summary": {"our_hand": [WITCH, MOON], "opp_mzone": [ICE],
                         "opp_hand": 2},
        "checks": checks, "result": replayable(r),
    }
