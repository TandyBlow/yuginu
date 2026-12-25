"""S1 static recognition of the Zhanji six-piece terminal and engine evidence."""
from . import acceptance_cases as AC
from . import cap_cache as CC
from . import decks_r25 as DR
from . import paths
from . import v2_db as DB


def _caps(cid):
    return [c.to_dict() for c in CC.caps_for(cid)]


def _any(caps, **kw):
    for c in caps:
        ok = True
        for k, v in kw.items():
            if isinstance(v, (list, tuple, set)):
                if c.get(k) not in v:
                    ok = False
                    break
            elif callable(v):
                if not v(c.get(k), c):
                    ok = False
                    break
            elif c.get(k) != v:
                ok = False
                break
        if ok:
            return c
    return None


def static_pieces():
    out = {}
    checks = {}
    for cid in AC.ZHANJI["all_cards"]:
        out[str(cid)] = {"id": cid, "name": CC.name(cid),
                         "caps": _caps(cid)}
    # checks against player hypothesis, grounded in extracted caps
    c = out["64211118"]["caps"]
    checks["64211118_battle_monster_effect_negate"] = bool(_any(
        c, kind="negate", negate_mode="effect", negate_scope="monster",
        hardness="soft"))
    checks["64211118_send_deck_or_extra_to_grave"] = bool(_any(
        c, kind="resource", subtypes=lambda v, _c: "send_deck_or_extra_to_grave" in (v or [])))
    c = out["92422871"]["caps"]
    checks["92422871_spell_trap_activation_negate_soft"] = bool(_any(
        c, kind="negate", negate_mode="activate", negate_scope="spell_trap",
        hardness="soft"))
    checks["92422871_banish_self_cost"] = bool(_any(
        c, kind="negate", costs=lambda v, _c: "banish" in (v or [])))
    checks["92422871_grave_range"] = bool(_any(
        c, kind="negate", extra=lambda v, _c: any(
            "LOCATION_GRAVE" in r for r in ((v or {}).get("ranges") or ()))))
    c = out["39138610"]["caps"]
    checks["39138610_omni_activation_negate_hard"] = bool(_any(
        c, kind="negate", negate_mode="activate", negate_scope="omni",
        hardness="hard"))
    checks["39138610_release_cost_once_per_turn"] = bool(_any(
        c, kind="negate", uses="once_per_turn",
        costs=lambda v, _c: "release" in (v or [])))
    c = out["87804365"]["caps"]
    checks["87804365_extra_xyz_and_synchro"] = bool(_any(
        c, kind="resource", subtypes=lambda v, _c:
        "extra_xyz_summon" in (v or []) and "extra_synchro_summon" in (v or [])))
    c = out["88021907"]["caps"]
    checks["88021907_one_effect_multi_send"] = bool(_any(
        c, kind="removal", removal_subtype="send_grave",
        target_scope="multi", target_count=3))
    checks["88021907_discard_random_one"] = bool(_any(
        c, kind="discard", target_scope="random", target_count=1))
    checks["88021907_detach_cost"] = bool(_any(
        c, kind="removal", costs=lambda v, _c: "detach" in (v or [])))
    c = out["17946349"]["caps"]
    checks["17946349_granted_effect_negate"] = bool(_any(
        c, kind="negate", negate_mode="effect", negate_scope="omni",
        hardness="soft", effect_id="granted:e1@effop"))
    checks["17946349_granted_needs_material"] = bool(_any(
        c, kind="negate", generated_from="e2"))
    c = out["74652966"]["caps"]
    checks["74652966_extra_link_summon_gy"] = bool(_any(
        c, kind="resource", subtypes=lambda v, _c:
        "extra_link_summon" in (v or [])))
    checks["74652966_banish_cost"] = bool(_any(
        c, kind="resource", costs=lambda v, _c: "banish" in (v or [])))
    c = out["13203964"]["caps"]
    checks["13203964_field_wipe_all_monsters"] = bool(_any(
        c, kind="removal", removal_subtype="destroy", target_scope="all",
        target_zone="MZONE"))
    checks["13203964_immune_and_destroy_replace"] = bool(_any(
        c, kind="protection", subtypes=lambda v, _c:
        "immune_effect" in (v or []) and "destroy_replacement" in (v or [])))
    checks["13203964_raw_script_fallback"] = all(
        x.get("source") == "raw_lua" for x in c)
    c = out["68934651"]["caps"]
    checks["68934651_monster_activation_negate_soft"] = bool(_any(
        c, kind="negate", negate_mode="activate", negate_scope="monster",
        hardness="soft"))
    checks["68934651_counter_limited"] = bool(_any(
        c, kind="negate", uses="counter_limited",
        costs=lambda v, _c: "remove_counter" in (v or [])))
    return {"cards": out, "checks": checks,
            "all_expected_recognized": all(checks.values()),
            "source_notes": {
                "13203964": "not in V2 sqlite/script.zip; overlay raw Lua "
                            "used, V0_raw_lua",
                "17946349": "granted effect extracted from generated record "
                            "e1@effop under e2 EVENT_BE_MATERIAL",
            }}


def run():
    static = static_pieces()
    decks = DR.build_legal_copies()
    engine_path = paths.OUT / "engine_samples_zhanji.json"
    engine = paths.read_json(engine_path) if engine_path.exists() else {}
    out = {"schema": "r25_zhanji_static_v1", "static": static,
           "decks": decks.get("zhanji"), "engine_samples": engine,
           "hypothesis_units": {
               "negates": ["92422871 S/T activation (soft)",
                           "39138610 omni activation (hard)",
                           "17946349 granted effect negate (soft)",
                           "68934651 monster activation (soft)"],
               "removals": ["88021907 Laplace multi send (1 unit, 3 categories)",
                            "13203964 driver wipe (1 unit, all monsters)"],
               "discard": ["88021907 random 1 hand card (separate)"],
               "total_impedance": 6, "discard_units": 1}}
    paths.write_json(paths.OUT / "zhanji_static.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print("all_expected_recognized", d["static"]["all_expected_recognized"])
    for k, v in d["static"]["checks"].items():
        print(" ", k, v)
    print("legal", d["decks"]["legal_copy"]["main"],
          d["decks"]["legal_copy"]["extra"])
