"""Shared-resource / timing model for the six-piece Zhanji terminal."""
import copy

from . import constraints as C

ANY_EVENTS = ["monster_effect", "spell_activation", "trap_activation"]


def _a(id_, **kw):
    d = {"id": id_, "uses": 1}
    d.update(kw)
    return d


def base_scenario():
    actions = [
        _a("setup_send_924", kind="resource", impedance=False,
           requires_resources={"field_642": 1},
           grants={"gy_924": 1}, group="642_once", group_limit=1),
        _a("summon_darkfluid", kind="resource", impedance=False,
           requires_resources={"gy_924": 1}, costs={"other_material": 1},
           grants={"field_darkfluid": 1, "counter_darkfluid": 1}),
        _a("accel_driver", kind="resource", impedance=False,
           requires_resources={"field_642": 1, "gy_746": 1},
           costs={"field_642": 1, "gy_746": 1, "linked_link": 1},
           grants={"field_driver": 1, "linked_link": 1},
           group="746_once", group_limit=1),
        _a("trap_activate", kind="resource", impedance=False,
           costs={"trap_set": 1, "mathmech_gy": 3, "field_slots": 1},
           grants={"laplace_field": 1}, group="878_once", group_limit=1),
        _a("attach_17946349", kind="resource", impedance=False,
           prereq=["trap_activate"], requires_resources={"laplace_field": 1},
           costs={"material_17946349": 1}, grants={"laplace_granted": 1}),
        _a("driver_wipe", kind="removal", impedance=True,
           removal_subtype="destroy", target_scope="all", target_count="all",
           prereq=["accel_driver"], targets={"opp_monster": 1},
           targets_all=True, tags=["field_wipe"]),
        _a("laplace_removal", kind="removal", impedance=True,
           removal_subtype="send_grave", target_scope="multi",
           target_count=3, prereq=["trap_activate"],
           requires_resources={"laplace_field": 1},
           targets={"opp_monster": 1, "opp_szone": 1}),
        _a("laplace_discard", kind="discard", impedance=False,
           prereq=["trap_activate"], requires_resources={"laplace_field": 1},
           targets={"opp_hand": 1}),
        _a("spell_trap_negate", kind="negate", impedance=True,
           negate_mode="activate", negate_scope="spell_trap",
           hardness="soft", event_options=["spell_activation",
                                           "trap_activation"],
           requires_resources={"gy_924": 1, "cyberse_link_gt4": 1},
           costs={"gy_924": 1}),
        _a("accord_omni", kind="negate", impedance=True,
           negate_mode="activate", negate_scope="omni", hardness="hard",
           event_options=ANY_EVENTS,
           requires_resources={"field_accord": 1, "linked_link": 1},
           costs={"linked_link": 1}),
        _a("darkfluid_negate", kind="negate", impedance=True,
           negate_mode="activate", negate_scope="monster", hardness="soft",
           event_options=["monster_effect"],
           requires_resources={"field_darkfluid": 1, "counter_darkfluid": 1},
           costs={"counter_darkfluid": 1}),
        _a("laplace_granted_negate", kind="negate", impedance=True,
           negate_mode="effect", negate_scope="omni", hardness="soft",
           event_options=ANY_EVENTS,
           requires_resources={"laplace_field": 1, "laplace_granted": 1}),
    ]
    return {
        "name": "zhanji_six_piece_base",
        "actions": actions,
        "initial_resources": {
            "field_642": 1, "field_accord": 1, "field_darkfluid": 1,
            "gy_746": 1, "gy_924": 0, "trap_set": 1, "mathmech_gy": 3,
            "material_17946349": 1, "other_material": 1,
            "linked_link": 1, "cyberse_link_gt4": 1,
            "counter_darkfluid": 0, "field_slots": 3,
        },
        "events": {"monster_effect": 2, "spell_activation": 1,
                   "trap_activation": 1},
        "targets": {"opp_monster": 3, "opp_szone": 1, "opp_hand": 5},
        "assumptions": [
            "64211118 e2 sends 92422871 to GY before 64211118 is consumed",
            "74652966 consumes 64211118; 13203964 placed in a linked zone",
            "39138610 releases linked 13203964 after driver wipe",
            "3 opponent monsters allow Laplace + driver wipe to each resolve",
        ],
    }


def variants():
    base = base_scenario()
    out = {"base": base}
    # negated superfactorial
    sc = copy.deepcopy(base)
    sc["name"] = "superfact_negated"
    for a in sc["actions"]:
        if a["id"] == "trap_activate":
            a["success"] = False
    out["superfact_negated"] = sc
    # one Mathmech GY target banished
    sc = copy.deepcopy(base)
    sc["name"] = "gy_target_banished"
    sc["initial_resources"]["mathmech_gy"] = 2
    out["gy_target_banished"] = sc
    # Diameter not attached as material
    sc = copy.deepcopy(base)
    sc["name"] = "17946349_not_material"
    sc["actions"] = [a for a in sc["actions"]
                     if a["id"] != "attach_17946349"]
    out["17946349_not_material"] = sc
    # Code of Soul unavailable, but Accor can still release 642
    sc = copy.deepcopy(base)
    sc["name"] = "74652966_unavailable"
    sc["actions"] = [a for a in sc["actions"] if a["id"] != "accel_driver"]
    sc["initial_resources"]["linked_link"] = 1
    sc["initial_resources"]["gy_746"] = 0
    out["74652966_unavailable"] = sc
    # extra targets removed (only 1 monster, no S/T)
    sc = copy.deepcopy(base)
    sc["name"] = "extra_targets_removed"
    sc["targets"]["opp_monster"] = 1
    sc["targets"]["opp_szone"] = 0
    out["extra_targets_removed"] = sc
    # material used early / 642 gone
    sc = copy.deepcopy(base)
    sc["name"] = "material_used_early"
    sc["initial_resources"]["field_642"] = 0
    sc["initial_resources"]["linked_link"] = 0
    out["material_used_early"] = sc
    # accord omni already used
    sc = copy.deepcopy(base)
    sc["name"] = "effect_already_used"
    sc["actions"] = [a for a in sc["actions"] if a["id"] != "accord_omni"]
    out["effect_already_used"] = sc
    # all free field zones occupied
    sc = copy.deepcopy(base)
    sc["name"] = "zone_occupied"
    sc["initial_resources"]["field_slots"] = 0
    out["zone_occupied"] = sc
    return out


def run():
    out = {}
    for name, sc in variants().items():
        m = C.all_metrics(sc)
        seqs = {mode: C.solve(sc, mode) for mode in
                ("co_usable", "temporal", "opponent", "resolved")}
        out[name] = {
            "independent_effect_units": m["independent_effect_units"],
            "independent_uses_upper": m["independent_uses_upper"],
            "co_usable": m["co_usable"]["max_impedance"],
            "temporal": m["temporal"]["max_impedance"],
            "opponent_realized": m["opponent_realized"]["max_impedance"],
            "resolved": m["resolved"]["max_impedance"],
            "sequences": {k: v["sequence"] for k, v in seqs.items()},
            "targets": sc.get("targets"),
            "events": sc.get("events"),
            "initial_resources": sc.get("initial_resources"),
            "assumptions": sc.get("assumptions", []),
        }
    return out


if __name__ == "__main__":
    d = run()
    for k, v in d.items():
        print(k, {x: v[x] for x in ("independent_effect_units",
                                    "independent_uses_upper", "co_usable",
                                    "temporal", "opponent_realized",
                                    "resolved")})
        print("  resolved seq", v["sequences"]["resolved"])
