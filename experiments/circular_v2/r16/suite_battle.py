"""Suite section: deck inventory and full real battle regression records."""
import json
import os

from . import decks
from .battle_runner import run_directed
from .battle_scenarios import build_cases

DIFF_LUA_SCENARIOS = (
    "piercing", "honest_damage_step", "battle_destruction_trigger",
    "attack_negated", "target_removed_replay", "lp_recovery_with_heal",
    "acid_golem_no_attack", "effect_damage_lethal", "special_victory_exodia",
)


def _diff_key(res):
    return {
        "status": res["status"],
        "win": ((res["win_event"]["player"], res["win_event"]["reason"])
                if res["win_event"] else None),
        "damage": [(e["player"], e["amount"])
                   for e in res["events"] if e["kind"] in ("damage", "recover")],
        "battles": [(e["attacker_atk"], e["target_atk"],
                     e["attacker_destroyed"], e["target_destroyed"])
                    for e in res["events"] if e["kind"] == "battle"],
        "attacks": [(e["attacker"]["player"], e["attacker"]["sequence"],
                     None if e["target"] is None
                     else (e["target"]["player"], e["target"]["sequence"]))
                    for e in res["events"] if e["kind"] == "attack"],
        "draws": [(e["player"], e["count"], e["codes"])
                  for e in res["events"] if e["kind"] == "draw"],
        "actions": [a["label"] for a in res["actions"]],
    }


def run_inventory(out_dir):
    paths = dict(decks.key_deck_paths())
    for key in ("r5/原神.ydk", "r5/耀圣.ydk", "r5/原神_45.ydk",
                "r5/耀圣_45.ydk"):
        p = os.path.join(decks.R5, os.path.basename(key))
        if os.path.exists(p):
            paths[key] = p
    inv = []
    for tag, path in sorted(paths.items()):
        if not os.path.exists(path):
            continue
        item = decks.inventory(path)
        if item["main_is_40"]:
            inv.append(item)
    paired_root = os.path.join(
        "experiments", "circular_v2", "r16_results", "paired", "paired_decks")
    out = {
        "schema": "r16_deck_inventory_v1",
        "banlist": decks.BANLIST_NOTE,
        "decks": inv,
        "paired_decks_present": sorted(os.listdir(paired_root))
        if os.path.isdir(paired_root) else [],
        "note": "inventory includes main-40 decks across R5/R10/R11; 45-card "
                "originals remain separate non-formal controls",
    }
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "deck_inventory.json"), "w",
              encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    return {"decks": len(inv), "names": [d["file"] for d in inv]}


def run_battle(out_dir):
    cases = build_cases()
    records, diffs = {}, {}
    for name, cfg in cases.items():
        res = run_directed(
            cfg["spec"], cfg["policy"], opp_policy=cfg.get("opp_policy"),
            prefix=cfg.get("prefix", ()), name=name,
            stop_fn=cfg.get("stop"), max_prompts=cfg.get("max_prompts", 300),
            max_turns=cfg.get("max_turns"), mode="v2")
        records[name] = res
        if name in DIFF_LUA_SCENARIOS:
            lua = run_directed(
                cfg["spec"], cfg["policy"],
                opp_policy=cfg.get("opp_policy"),
                prefix=cfg.get("prefix", ()), name=name,
                stop_fn=cfg.get("stop"),
                max_prompts=cfg.get("max_prompts", 300),
                max_turns=cfg.get("max_turns"), mode="lua")
            key_lua, key_v2 = _diff_key(lua), _diff_key(res)
            diffs[name] = {
                "match": key_lua == key_v2,
                "lua_fallback": lua["fallback_scripts"],
                "v2_fallback": res["fallback_scripts"],
                "lua_replay_ok": lua["replay_consistency"].get("ok"),
                "v2_replay_ok": res["replay_consistency"].get("ok"),
                "lua_diff_key": key_lua,
                "v2_diff_key": key_v2,
            }
    raw_types = sorted({t for r in records.values()
                        for t in r["raw_message_types"]})
    prompt_types = sorted({p["name"] for r in records.values()
                           for p in r["prompts"]})
    out = {
        "schema": "r16_battle_regression_v1",
        "scenario_count": len(records),
        "all_replay_ok": all(r["replay_consistency"].get("ok")
                             for r in records.values()),
        "all_no_fallback": all(not r["fallback_scripts"]
                               for r in records.values()),
        "observed_raw_message_types": raw_types,
        "observed_prompt_types": prompt_types,
        "lua_v2_differential": diffs,
        "records": records,
    }
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "battle_regression.json"), "w",
              encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    return {
        "scenarios": len(records),
        "all_replay_ok": out["all_replay_ok"],
        "all_no_fallback": out["all_no_fallback"],
        "raw_message_types": raw_types,
        "prompt_types": prompt_types,
        "lua_v2_match": {k: v["match"] for k, v in diffs.items()},
    }
