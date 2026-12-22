"""Route-specific semantic assertions over replay snapshots."""
from .core import ROUTE_CODES


def _zone(snap, name):
    return (snap or {}).get("self", {}).get(name, [])


def _codes(snap, name):
    return [x["code"] for x in _zone(snap, name)]


def _has(snap, name, code, seq=None):
    for x in _zone(snap, name):
        if x["code"] == code and (seq is None or x["sequence"] == seq):
            return True
    return False


def _level(snap, code):
    for x in _zone(snap, "mzone"):
        if x["code"] == code:
            return x.get("level")
    return None


def _run_checks(steps, step_records, records, cards, self_player=0):
    checks = {}
    by_kind = {}
    for st, rec in zip(steps, step_records):
        by_kind.setdefault(st[0], []).append((st, rec))
    final = step_records[-1]["after"] if step_records else None
    checks["lucina_center"] = any(_has(r["after"], "mzone", ROUTE_CODES["lucina"], 2)
                                  for s, r in by_kind.get("special_center", [])
                                  if s[1] == ROUTE_CODES["lucina"])
    checks["blue_center"] = any(_has(r["after"], "mzone", ROUTE_CODES["blue"], 2)
                                for s, r in by_kind.get("special_center", [])
                                if s[1] == ROUTE_CODES["blue"])
    synchro_idx = next((i for i, s in enumerate(steps)
                        if s[0] == "synchro" and s[1] == 42302563), -1)
    synchro_end = (step_records[synchro_idx]["records"][1]
                   if synchro_idx >= 0 and synchro_idx < len(step_records) else 0)
    chick_trigger = [r for r in records
                     if r["step"] >= synchro_end - 1
                     and r["prompt"] == "SELECT_EFFECTYN"
                     and f"yes:c{ROUTE_CODES['chick']}" in r["chosen"]["label"]]
    checks["chick_be_material_trigger"] = bool(chick_trigger)
    checks["chick_trigger_after_synchro"] = bool(
        chick_trigger and synchro_idx >= 0 and
        step_records[synchro_idx]["meta"].get("materials"))
    revive_idx = next((i for i, s in enumerate(steps)
                       if s[0] == "revive_no_level_drop"), None)
    rooster_lv = None
    if revive_idx is not None:
        after = step_records[revive_idx]["after"]
        rooster_lv = _level(after, ROUTE_CODES["rooster"])
    checks["rooster_decline_level_drop"] = rooster_lv == 7
    cw_idx = next((i for i, s in enumerate(steps)
                   if s[0] == "synchro_leave_center_free"), None)
    cw_after = step_records[cw_idx]["after"] if cw_idx is not None else None
    checks["crystal_not_center"] = bool(
        cw_after and _has(cw_after, "mzone", ROUTE_CODES["crystal"])
        and not _has(cw_after, "mzone", ROUTE_CODES["crystal"], 2))
    checks["center_free_after_crystal"] = bool(
        cw_after and not any(x["sequence"] == 2 for x in _zone(cw_after, "mzone")))
    green_idx = next((i for i, s in enumerate(steps)
                      if s[0] == "send_summon_center_defense"), None)
    green_after = step_records[green_idx]["after"] if green_idx is not None else None
    wind = next((x for x in _zone(green_after, "mzone")
                 if x["code"] == ROUTE_CODES["wind"]), None)
    checks["wind_center_defense"] = bool(
        wind and wind["sequence"] == 2 and wind["position"] == 4)
    sum_idx = next((i for i, s in enumerate(steps)
                    if s[0] == "summon_from_deck"), None)
    sum_after = step_records[sum_idx]["after"] if sum_idx is not None else None
    checks["wind_summon_yellow"] = bool(
        sum_after and _has(sum_after, "mzone", ROUTE_CODES["yellow"]))
    red_idx = next((i for i, s in enumerate(steps)
                    if s[0] == "place_faceup" and s[1] == ROUTE_CODES["yellow"]), None)
    red_after = step_records[red_idx]["after"] if red_idx is not None else None
    checks["yellow_place_red_faceup"] = bool(
        red_after and any(x["code"] == ROUTE_CODES["red"] and x["position"] & 8 == 0
                          for x in _zone(red_after, "szone")))
    lv_idx = next((i for i, s in enumerate(steps)
                   if s[0] == "level_plus_3_skip_optional_synchro"), None)
    lv_before = _level(step_records[lv_idx]["before"], ROUTE_CODES["wind"]) if lv_idx is not None else None
    lv_after = _level(step_records[lv_idx]["after"], ROUTE_CODES["wind"]) if lv_idx is not None else None
    checks["wind_level_plus_3"] = (lv_before, lv_after, lv_after == (lv_before or 0) + 3)
    checks["wind_recover_hand"] = bool(
        final and _has(final, "hand", ROUTE_CODES["wind"])
        and not _has(final, "grave", ROUTE_CODES["wind"]))
    field_codes = set(_codes(final, "mzone"))
    szone_faceup = {x["code"] for x in _zone(final, "szone")
                    if (x.get("position", 0) & 8) == 0}
    hand_codes = set(_codes(final, "hand"))
    checks["final_field_expected"] = {ROUTE_CODES["baronne"], ROUTE_CODES["crystal"]} <= field_codes
    checks["final_backrow_expected"] = {ROUTE_CODES["green"], ROUTE_CODES["red"]} <= szone_faceup
    checks["final_hand_contains_wind"] = ROUTE_CODES["wind"] in hand_codes
    normal_act = (final or {}).get("normal_summon_activity", [0, 0])
    checks["normal_summon_used"] = bool(normal_act[self_player] > 0)
    checks["baronne_center_optional"] = bool(
        final and _has(final, "mzone", ROUTE_CODES["baronne"], 2))
    return {"checks": checks, "final": final}
