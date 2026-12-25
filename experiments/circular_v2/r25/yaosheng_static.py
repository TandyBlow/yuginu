"""S1 static recognition for the Yaosheng terminal and engine evidence."""
from . import acceptance_cases as AC
from . import cap_cache as CC
from . import decks_r25 as DR
from . import paths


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
    cards = {}
    for cid in AC.YAOSHENG["all_cards"]:
        caps = [c.to_dict() for c in CC.caps_for(cid)]
        cards[str(cid)] = {"id": cid, "name": CC.name(cid), "caps": caps}
    ck = {}
    c = cards["84815190"]["caps"]
    ck["84815190_omni_negate_hard_once_duel"] = bool(_any(
        c, kind="negate", negate_mode="activate", negate_scope="omni",
        hardness="hard", uses="once_per_duel"))
    ck["84815190_destroy_removal"] = bool(_any(
        c, kind="removal", removal_subtype="destroy"))
    c = cards["50954680"]["caps"]
    ck["50954680_monster_negate_hard"] = bool(_any(
        c, kind="negate", negate_mode="activate", negate_scope="monster",
        hardness="hard"))
    c = cards["24092792"]["caps"]
    ck["24092792_field_erase"] = bool(_any(c, kind="erase"))
    ck["24092792_revive_gy"] = bool(_any(
        c, kind="recovery", subtypes=lambda v, _c: "revive_gy" in (v or [])))
    ck["24092792_battle_target_protection"] = bool(_any(
        c, kind="protection", subtypes=lambda v, _c:
        "battle_target" in (v or [])))
    c = cards["33158448"]["caps"]
    ck["33158448_spell_trap_negate_hard"] = bool(_any(
        c, kind="negate", negate_mode="activate", negate_scope="spell_trap",
        hardness="hard"))
    c = cards["79606837"]["caps"]
    ck["79606837_omni_negate_hard"] = bool(_any(
        c, kind="negate", negate_mode="activate", negate_scope="omni",
        hardness="hard"))
    c = cards["13597785"]["caps"]
    ck["13597785_bounce_opponent_monster"] = bool(_any(
        c, kind="removal", removal_subtype="to_hand", target_zone="MZONE"))
    c = cards["85976588"]["caps"]
    ck["85976588_bounce_onfield_card"] = bool(_any(
        c, kind="removal", removal_subtype="to_hand", target_zone="ONFIELD"))
    c = cards["59581480"]["caps"]
    ck["59581480_random_temp_banish_1"] = bool(_any(
        c, kind="discard", target_scope="random", target_count=1,
        subtypes=lambda v, _c: "temporary_banish" in (v or [])))
    ck["59581480_not_field_removal"] = not _any(c, kind="removal")
    c = cards["56651978"]["caps"]
    ck["56651978_hand_self_summon"] = bool(_any(
        c, kind="resource", subtypes=lambda v, _c:
        "hand_self_summon" in (v or [])))
    ck["56651978_deck_summon"] = bool(_any(
        c, kind="recovery", subtypes=lambda v, _c:
        "summon_deck" in (v or [])))
    ck["56651978_return_self_to_hand"] = bool(_any(
        c, kind="recovery", subtypes=lambda v, _c:
        "return_to_hand" in (v or [])))
    c = cards["70488851"]["caps"]
    ck["70488851_grave_banish_all"] = bool(_any(
        c, kind="grave_banish", target_count="all"))
    ck["70488851_immune_effect"] = bool(_any(
        c, kind="protection", subtypes=lambda v, _c:
        "immune_effect" in (v or [])))
    c = cards["5914858"]["caps"]
    ck["5914858_field_erase"] = bool(_any(c, kind="erase"))
    c = cards["12375297"]["caps"]
    ck["12375297_extra_synchro_summon"] = bool(_any(
        c, kind="resource", subtypes=lambda v, _c:
        "extra_synchro_summon" in (v or [])))
    c = cards["5559570"]["caps"]
    ck["5559570_raw_fallback"] = bool(c) and all(
        x.get("source") == "raw_lua" for x in c)
    ck["5559570_attack_lock"] = bool(_any(
        c, kind="lock", subtypes=lambda v, _c: "attack" in (v or [])))
    return {"cards": cards, "checks": ck,
            "all_expected_recognized": all(ck.values())}


def deck_checks(decks):
    y = decks.get("yaosheng") or {}
    orig = DR.read_ydk(AC.YAOSHENG_ORIGINAL)
    legal = DR.read_ydk(AC.YAOSHENG_CANDIDATE.parent / ".." /
                        ".." / "r25_results" / "decks" /
                        "yaosheng_r25_40_15.ydk") if False else \
        DR.read_ydk(paths.OUT / "decks" / "yaosheng_r25_40_15.ydk")
    all_orig = orig["main"] + orig["extra"] + orig["side"]
    all_legal = legal["main"] + legal["extra"] + legal["side"]
    return {
        "original_main": len(orig["main"]),
        "original_extra": len(orig["extra"]),
        "legal_main": len(legal["main"]),
        "legal_extra": len(legal["extra"]),
        "soritsu_48546368_absent_original": 48546368 not in all_orig,
        "soritsu_48546368_absent_legal": 48546368 not in all_legal,
        "nikko_79606837_in_original": 79606837 in all_orig,
        "nikko_79606837_in_legal_extra": 79606837 in legal["extra"],
        "june_pride_5559570_in_original": 5559570 in all_orig,
        "june_pride_5559570_in_legal_extra": 5559570 in legal["extra"],
        "regina_56651978_in_legal_main": 56651978 in legal["main"],
        "legal_main_equals_original_main": legal["main"] == orig["main"],
        "candidate_meta": y,
    }


def run():
    static = static_pieces()
    decks = DR.build_legal_copies()
    engine = paths.read_json(paths.OUT / "engine_samples_yaosheng.json") \
        if (paths.OUT / "engine_samples_yaosheng.json").exists() else {}
    dck = deck_checks(decks)
    out = {"schema": "r25_yaosheng_static_v1", "static": static,
           "decks": decks.get("yaosheng"), "deck_checks": dck,
           "engine_samples": engine,
           "hypothesis_units": {
               "base": ["84815190 Baronne omni activation negate (hard)",
                        "50954680 Crystal Wing monster activation negate",
                        "24092792 Rhapsodia field erase + grave revive"],
               "common": ["33158448 Formula Athlete S/T negate",
                          "79606837 Arc Light omni negate (NOT Soritsu)"],
               "lower": ["13597785 bounce monster",
                         "85976588 bounce on-field card",
                         "59581480 random hand temp banish"],
               "note": "player knowledge of 6-impedance Yaosheng routes is "
                       "acceptance-only; generic search is targetless"}}
    paths.write_json(paths.OUT / "yaosheng_static.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print("all", d["static"]["all_expected_recognized"])
    for k, v in d["static"]["checks"].items():
        print(" ", k, v)
    for k, v in d["deck_checks"].items():
        if k != "candidate_meta":
            print(" D", k, v)
