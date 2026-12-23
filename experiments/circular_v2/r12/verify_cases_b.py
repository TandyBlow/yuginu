"""Directed-state scenarios S3-S4."""
from .verify_engine import Driver, find, no_chain, replayable
from .verify_common import (FILL, WITCH, SHENZHI, FORCE, MOON, ZHIYAN,
                            ICE, DARKLORD, GUARD, TEMPLE, _spec,
                            _chain_take_witch, _stop_after_witch,
                            _has_code, _count_code)


def s3_darklord_counterexample():
    spec = _spec(
        "e4_darklord", hand=[FILL],
        szone=[{"code": WITCH, "position": 0x0A, "sequence": 0}],
        opp_mzone=[{"code": DARKLORD, "position": 0x01, "sequence": 0}],
        opp_hand=[FILL, FILL])
    d = Driver(spec)

    def choose(p, raw, st, snap):
        i = st["i"]
        if p["name"] == "SELECT_IDLECMD" and p.get("player") == 0 and \
                not st.get("spell"):
            c = find(raw, prefix="activate:c%d:" % FILL)
            if c is not None:
                st["spell"] = True
                return c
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
    wizard_negates = _count_code(ev, "chain_activate", DARKLORD)
    checks = {
        "witch_legal_option_observed": bool(r["st"].get("witch")),
        "witch_activated": _has_code(ev, "chain_activate", WITCH),
        "darklord_negated_first_activation": wizard_negates >= 1,
        "darklord_also_negated_witch": wizard_negates >= 2,
        "no_gain_opp_hand_unchanged": len(fin["1"]["hand"]) == 2,
        "no_gain_opp_field_unchanged":
            [e["code"] for e in fin["1"]["mzone"]] == [DARKLORD],
    }
    return {
        "id": "S3_E4_darklord_counterexample",
        "stage": "counterexample", "expected_gain": False,
        "directed_state": True,
        "hypothesis": "光与暗之龙在对方场上强制无效发动；它能无效第一次发动，但也会把魔女的一击自身的发动无效（静态关系遗漏）",
        "spec_summary": {"our_hand": [FILL], "our_szone": [WITCH],
                         "opp_mzone": [DARKLORD], "opp_hand": 2},
        "checks": checks, "result": replayable(r),
    }


def s4_own_negator_no_witch():
    spec = _spec(
        "actor_self", hand=[ZHIYAN],
        mzone=[{"code": ICE, "position": 0x01, "sequence": 0}],
        szone=[{"code": WITCH, "position": 0x0A, "sequence": 0}],
        opp_hand=[FILL, FILL])
    d = Driver(spec)

    def choose(p, raw, st, snap):
        i = st["i"]
        if p["name"] == "SELECT_IDLECMD" and p.get("player") == 0 and \
                not st.get("spell"):
            c = find(raw, prefix="activate:c%d:" % ZHIYAN)
            if c is not None:
                st["spell"] = True
                return c
        if p["name"] == "SELECT_CARD":
            c = find(raw, substr="c%d@p0" % ICE)
            if c is not None:
                st["targeted"] = True
                st["target_i"] = i
                return c
            return raw[0]
        if p["name"] == "SELECT_CHAIN":
            c = find(raw, substr="c%d" % WITCH)
            if c is not None:
                st["witch_offered"] = True
            return no_chain(raw)
        return raw[0]

    def stop(st, snap2, session, i):
        return bool(st.get("targeted")) and not snap2.get("chain") and \
            i >= st.get("target_i", 0) + 1

    r = d.run(choose, stop)
    d.close()
    ev = r["events"]
    fin = r["final_raw_zones"]
    checks = {
        "self_spell_activated": bool(r["st"].get("spell")),
        "ice_negated_self_spell": _has_code(ev, "chain_activate", ICE),
        "witch_never_offered": not any(
            "c%d" % WITCH in str(x.get("labels"))
            for x in r["legal_observed"]),
        "control_unchanged_ice_still_ours":
            [e["code"] for e in fin["0"]["mzone"]] == [ICE] and
            len(fin["1"]["mzone"]) == 0,
        "no_gain_opp_hand_unchanged": len(fin["1"]["hand"]) == 2,
    }
    return {
        "id": "S4_actor_ownership_negative",
        "stage": "counterexample-rule", "expected_gain": False,
        "directed_state": True,
        "hypothesis": "己方控制的青冰白夜龙无效己方取对象魔法：rp=己方，魔女的一击条件(rp=对方)不成立，不提供发动机会",
        "spec_summary": {"our_hand": [ZHIYAN], "our_mzone": [ICE],
                         "our_szone": [WITCH], "opp_hand": 2},
        "checks": checks, "result": replayable(r),
    }
