"""P8 weight-free joint terminal evaluation (sets, no exchange rates)."""
import json

from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P

BASE_CONDITIONS = [
    "host_expansion", "fiendsmith_expansion", "both_in_same_duel",
    "host_plus_musket_st", "fiendsmith_plus_musket_condition",
    "preserve_normal_summon", "preserve_handtrap",
    "at_least_one_independent_interruption",
    "at_least_two_independent_interruptions",
    "protection_plus_disruption", "recovery_after_disruption",
    "next_turn_grind",
]


def terminal(tid, source, capabilities, resources, costs=None,
             restrictions=None, evidence=""):
    return {"tid": tid, "source": source,
            "capabilities": sorted(set(capabilities)),
            "resources": dict(resources or {}),
            "costs": dict(costs or {}),
            "restrictions": list(restrictions or []),
            "evidence": evidence}


def dominates(a, b):
    """Weight-free partial order: no resource peak is merged or exchanged."""
    ca, cb = set(a.get("capabilities") or ()), set(b.get("capabilities") or ())
    if not ca >= cb:
        return False
    ra, rb = a.get("resources") or {}, b.get("resources") or {}
    for k in set(ra) | set(rb):
        if k in ("normal_used",):
            if bool(ra.get(k, False)) > bool(rb.get(k, False)):
                return False
        else:
            if float(ra.get(k, 0) or 0) < float(rb.get(k, 0) or 0):
                return False
    coa, cob = a.get("costs") or {}, b.get("costs") or {}
    for k in set(coa) | set(cob):
        if float(coa.get(k, 0) or 0) > float(cob.get(k, 0) or 0):
            return False
    return (ca != cb) or (ra != rb) or (coa != cob)


def pareto(terminals):
    out = []
    for t in terminals:
        if not any(q is not t and dominates(q, t) for q in terminals):
            out.append(t)
    return out


def _p0_terminals(vkey="1111", hkey="0011"):
    p = P.OUT / "cache" / "p0" / "strict" / vkey / (hkey + ".json")
    if not p.exists():
        return []
    d = json.loads(p.read_text(encoding="utf-8"))
    out = []
    for rid, r in (d.get("routes") or {}).items():
        caps = set(r.get("caps") or ())
        res = {"hand_left": sum((r.get("final_zones") or {}).get("hand", {})
                                .values()),
               "field_bodies": sum((r.get("final_zones") or {}).get("field",
                                                                   {}).values()),
               "grave_resources": sum((r.get("final_zones") or {}).get(
                   "grave", {}).values()),
               "normal_used": bool(r.get("normal_used")),
               "extra_used_count": sum((r.get("extra_used") or {}).values())}
        costs = {"extra_slots": sum((r.get("extra_used") or {}).values()),
                 "component_cards": sum((r.get("deck_used") or {}).values())}
        out.append(terminal("p0:" + rid, "p0 %s/%s" % (vkey, hkey),
                            caps, res, costs,
                            restrictions=["model_route"], evidence="P0 cache"))
    return out


def _probe_terminals():
    out = []
    mp = P.read_json("musket_probes.json", {}) or {}
    keep = mp.get("hand_activation_keep_host") or {}
    if keep.get("activated"):
        out.append(terminal(
            "musket:keep_host", "musket_probe", [
                "host_ability", "musket_hand_activation",
                "musket_st_destroy_opp", "disruption_any"],
            {"field_bodies": 1, "hand_left": 4, "normal_used": True,
             "disruption_count": 1}, {"extra_slots": 0},
            ["requires_musket_monster_on_field"],
            evidence="real engine probe keep_host"))
    joint = mp.get("keep_host_joint_line") or {}
    if joint.get("trap_used"):
        out.append(terminal(
            "musket:joint", "musket_probe", [
                "host_ability", "musket_hand_activation",
                "musket_st_destroy_opp", "caesar_2mat",
                "necroquip_line_used", "disruption_any"],
            {"field_bodies": 2, "hand_left": 4, "normal_used": True,
             "disruption_count": 1, "grave_resources": 2},
            {"extra_slots": 3, "light_fiend_bodies": 2},
            ["musket_host_stays", "requires_another_light_fiend"],
            evidence="real engine probe keep_host_joint_line"))
    consume = mp.get("hand_activation_after_consuming_host") or {}
    if consume.get("ok"):
        out.append(terminal(
            "musket:consume_host", "musket_probe", [
                "requiem_on_field", "fiendsmith_link"],
            {"field_bodies": 1, "hand_left": 5, "normal_used": True,
             "disruption_count": 0},
            {"extra_slots": 1, "light_fiend_bodies": 1},
            ["lost_musket_hand_activation"],
            evidence="real engine probe after_consuming_host"))
    ns = P.read_json("necroquip_solver.json", {}) or {}
    sc = (ns.get("scenarios") or {}).get("engine_1_engraver_deck") or {}
    t = sc.get("targeted") or {}
    if t.get("engine_ok"):
        out.append(terminal(
            "necroquip:caesar", "necroquip_solver", [
                "caesar_2mat", "necroquip_line_used", "necroquip_caesar",
                "disruption_any", "next_turn_resource", "protection_any"],
            {"field_bodies": 1, "hand_left": 5, "normal_used": True,
             "disruption_count": 1}, {"extra_slots": 3},
            ["necroquip_required"], evidence="real engine route"))
    return out


def _conditions(terms):
    by_tid = {t["tid"]: set(t["capabilities"]) for t in terms}

    def has(cap):
        return [t["tid"] for t in terms if cap in t["capabilities"]]

    def both(c1, c2):
        return [t["tid"] for t in terms
                if c1 in t["capabilities"] and c2 in t["capabilities"]]

    cond = {
        "host_expansion": has("host_ability"),
        "fiendsmith_expansion": [t["tid"] for t in terms if
                                 any(c in t["capabilities"] for c in
                                     ("effective_terminal_any", "caesar_2mat",
                                      "necroquip_caesar"))],
        "both_in_same_duel": [t["tid"] for t in terms if
                              "host_ability" in t["capabilities"] and
                              any(c in t["capabilities"] for c in
                                  ("caesar_2mat", "necroquip_caesar"))],
        "host_plus_musket_st": [t["tid"] for t in terms if
                                "host_ability" in t["capabilities"] and
                                "musket_st_destroy_opp" in t["capabilities"]],
        "fiendsmith_plus_musket_condition": [
            t["tid"] for t in terms if "host_ability" in t["capabilities"]
            and any(c in t["capabilities"] for c in
                    ("caesar_2mat", "necroquip_caesar"))],
        "preserve_normal_summon": [t["tid"] for t in terms
                                   if not t["resources"].get("normal_used")],
        "preserve_handtrap": has("disruption_any"),
        "at_least_one_independent_interruption": has("disruption_any"),
        "at_least_two_independent_interruptions": both(
            "disruption_two_independent", "disruption_any"),
        "protection_plus_disruption": [t["tid"] for t in terms if
                                       "protection_any" in t["capabilities"]
                                       and "disruption_any" in t["capabilities"]],
        "recovery_after_disruption": has("recover"),
        "next_turn_grind": has("next_turn_resource"),
    }
    # auto-add conditions from discovered terminals/capabilities
    caps = sorted({c for t in terms for c in t["capabilities"]})
    for c in caps:
        cond.setdefault("cap:" + c, has(c))
    return cond


def run():
    P.utf8_stdio()
    P.ensure()
    terms = _p0_terminals() + _probe_terminals()
    front = pareto(terms)
    doc = {"terminals": terms, "pareto_front": [t["tid"] for t in front],
           "conditions": _conditions(terms),
           "condition_names": sorted(BASE_CONDITIONS)}
    P.write_json("joint_eval.json", doc)
    return doc


if __name__ == "__main__":
    run()
