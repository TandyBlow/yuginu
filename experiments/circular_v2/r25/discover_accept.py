"""R25 acceptance wrapper: runs generic discovery on fixed hands and compares
with acceptance-only player hypotheses. Generic modules never import this."""
import time

from . import acceptance_cases as AC
from . import decks_r25 as DR
from . import discover_plan as DP
from . import paths

Z_FILL = [14558127, 23434538, 59438930, 42141493]
Y_FILL = [14558127, 23434538, 59438930, 42141493]

Z_CASES = {
    "yuuwu_single": [36521307] + Z_FILL,
    "yuuwu_plus_diameter": [36521307, 17946349] + Z_FILL[:3],
    "five_card_combo": [36521307, 27182739, 17946349, 87804365, 74652966],
    "no_starter_diagnostic": Z_FILL + [73642296],
}
Y_CASES = {
    "huashi_single": [13597785] + Y_FILL,
    "regina_single": [56651978] + Y_FILL,
    "dina_single": [59581480] + Y_FILL,
    "fortuna_single": [85976588] + Y_FILL,
    "jail_yaosheng_joint": [10266279, 13597785, 56651978, 25661743, 23434538],
    "no_lower_diagnostic": Y_FILL + [25661743],
}
Z_ENGINE = {
    64211118: "math.spell_trap_negate_via_grave",
    92422871: "math.spell_trap_negate_via_grave",
    39138610: "math.accord",
    87804365: "math.superfact",
    88021907: "math.superfact",
    17946349: "math.superfact",
    74652966: "math.accel_link_13203964",
    13203964: "math.accel_link_13203964",
    68934651: "math.darkfluid_counter_negate",
}
Y_ENGINE = {
    84815190: "elf_base.baronne",
    50954680: "elf_base.crystal_wing",
    79606837: "elf_base.arc_light",
    33158448: "elf_base.formula_athlete",
    5559570: "elf_base.june_pride",
    24092792: "elf_base.rhapsodia_trap",
    13597785: "elf_lower.huashi",
    59581480: "elf_lower.boshi",
    85976588: "elf_lower.tsukishi",
    56651978: "elf_lower.fushi",
}


def _cards(ev):
    return set(ev["field_cids"]) | set(ev["backrow_cids"]) | set(ev["grave_cids"])


def _summarize(disc, hypothesis_cards, engine_map, key_cards):
    modes = {}
    boards = set()
    for mode, m in disc["modes"].items():
        b = m["best"]
        cards = _cards(b)
        boards.add((tuple(sorted(b["field_cids"])),
                    tuple(sorted(b["backrow_cids"]))))
        cons = m.get("constraints") or {}
        modes[mode] = {
            "reached": m["reached"], "nodes": m["nodes"],
            "duplicates": m["duplicates"],
            "budget_exhausted": m["budget_exhausted"],
            "depth_exhausted": m["depth_exhausted"],
            "elapsed_s": m["elapsed_s"],
            "best": b, "constraints": {
                k: cons.get(k) for k in (
                    "actions", "independent_effect_units", "co_usable",
                    "temporal", "opponent_realized", "resolved")},
            "hypothesis_cards_present": sorted(set(hypothesis_cards) & cards),
            "key_cards_present": sorted(set(key_cards) & cards),
            "engine_verified_pieces": sorted(
                {v for k, v in engine_map.items() if k in cards}),
            "assumptions": sorted(set(
                b.get("assumptions") or ())
                | {"search_target_filter_unmodeled",
                   "generic_extra_deck_materials_unmodeled"}),
        }
    return {"modes": modes, "distinct_boards": len(boards),
            "providers": disc["modes"]["B"]["providers"] if "B" in
            disc["modes"] else []}


def run():
    t0 = time.perf_counter()
    out = {"schema": "r25_discovery_acceptance_v1", "cases": {},
           "answer_isolation": {
               "generic_modules": [
                   "discover_roles.py", "discover_state.py",
                   "discover_plan.py", "discover_constraints.py"],
               "inputs": ["YDK deck", "five-card hand", "V2 caps",
                          "card metadata", "generic game rules"],
               "forbidden_inputs_used": []},
           "notes": [
               "engine_verified_pieces are piece-level R6 probes; full-board "
               "co-existence is not engine-confirmed",
               "generic extra deck material/link/timing rules unmodeled",
               "search target filters unmodeled in abstract access actions",
           ]}
    zdeck = DR.read_ydk(paths.OUT / "decks" / "zhanji_r25_40_15.ydk")
    ydeck = DR.read_ydk(paths.OUT / "decks" / "yaosheng_r25_40_15.ydk")
    for name, hand in Z_CASES.items():
        d = DP.discover(zdeck, hand, target_units=6, budget=500)
        out["cases"]["zhanji_" + name] = {
            "deck": "zhanji_r25_40_15", "hand": hand,
            "summary": _summarize(
                d, AC.ZHANJI["six_impedance_cards"] + [13203964],
                Z_ENGINE, AC.ZHANJI["all_cards"]),
            "raw": d}
    for name, hand in Y_CASES.items():
        d = DP.discover(ydeck, hand, target_units=6, budget=500)
        out["cases"]["yaosheng_" + name] = {
            "deck": "yaosheng_r25_40_15", "hand": hand,
            "summary": _summarize(
                d, AC.YAOSHENG["base"] + AC.YAOSHENG["common_extra"]
                + AC.YAOSHENG["lower"], Y_ENGINE,
                AC.YAOSHENG["all_cards"] + [50954680]),
            "raw": d}
    out["elapsed_s"] = round(time.perf_counter() - t0, 3)
    paths.write_json(paths.OUT / "discovery_acceptance.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for k, v in d["cases"].items():
        s = v["summary"]
        print("====", k, "distinct", s["distinct_boards"])
        for m, x in s["modes"].items():
            b = x["best"]
            print(" ", m, "reach", x["reached"], "nodes", x["nodes"],
                  "trunc", x["budget_exhausted"],
                  "imp", b["field_impedance"], "ready", b["ready_impedance"],
                  "cov", b["provider_coverage"], "/", b["providers_total"],
                  "cons", x["constraints"],
                  "hyp", x["hypothesis_cards_present"],
                  "eng", x["engine_verified_pieces"])
    print("elapsed", d["elapsed_s"])
