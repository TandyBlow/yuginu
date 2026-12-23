"""R11 real endboard DB: program-discovered verified openings advanced live."""
import json
import random
from collections import Counter

from ..r8 import core
from ..r8.goalcheck import snapshot_summary
from ..r8.semantics import SemanticSource
from ..r6.core import load_r6_deck
from ..r9 import specs, solver
from ..r10 import identity, routes as R
from . import common, prefix_runner as PR, semantics_r11, snapshot_r11 as S11

TARGETS = {"鲜花": 84815190, "水晶翼": 50954680, "红阵": 24092792,
           "电光赛道名将": 33158448, "小绿在手": 56651978,
           "虹光": 98506199, "小车": 37675907}


def _deck(name):
    aliases = {"耀圣": core.ELF_ORIG, "elf": core.ELF_ORIG,
               "斩机": core.MATH_ORIG, "原神": core.MATH_ORIG,
               "mathmech": core.MATH_ORIG}
    return load_r6_deck(aliases.get(name, name))


def _shuffled(items, seed):
    out = [int(x) for x in items]
    random.Random(int(seed)).shuffle(out)
    return out


def make_duel_spec(main_counts, extra_cards, seed, opp_deck="耀圣",
                   opp_extra_n=None, opp_hand_n=6):
    """Our natural opening + opponent deck with marked 5 opening + 1 draw."""
    main = [int(c) for c, n in sorted(main_counts.items())
            for _ in range(int(n))]
    sp = specs.opening_from_counts(main_counts, extra_cards, seed)
    od = _deck(opp_deck)
    opp_main = _shuffled(od["main"], int(seed) + 50000)
    opp_extra = _shuffled(od["extra"], int(seed) + 50050)
    sp = dict(sp)
    sp["opp_hand"] = opp_main[:opp_hand_n]
    sp["opp_deck"] = opp_main[opp_hand_n:]
    sp["opp_extra"] = opp_extra if opp_extra_n is None else opp_extra[:opp_extra_n]
    sp["_r11_opp_meta"] = {
        "opp_deck": opp_deck, "opp_hand_n": opp_hand_n,
        "opening_5": opp_main[:min(5, opp_hand_n)],
        "drawn_6th": opp_main[5] if opp_hand_n > 5 and len(opp_main) > 5 else None,
        "engine_auto_draw": False,
        "note": "6th card placed in hand to model turn-2 draw; debug mode does not auto-draw",
    }
    return sp, od


def _features(state):
    z0 = (state.get("zones") or {}).get("0") or {}
    z1 = (state.get("zones") or {}).get("1") or {}
    codes = set(int(c["code"]) for name in ("hand", "mzone", "szone", "grave")
                for c in z0.get(name, ()))
    return {
        "field_codes": sorted(int(c["code"]) for c in z0.get("mzone", ())),
        "faceup_szone_codes": sorted(
            int(c["code"]) for c in z0.get("szone", ())
            if int(c.get("position", 0)) & 8 == 0),
        "hand_codes": sorted(int(c["code"]) for c in z0.get("hand", ())),
        "grave_codes": sorted(int(c["code"]) for c in z0.get("grave", ())),
        "extra_faceup_codes": S11.faceup_extra(state, "0"),
        "opp_hand_codes": sorted(int(c["code"]) for c in z1.get("hand", ())),
        "opp_field_count": len(z1.get("mzone", ())),
        "normal_used": bool((state.get("normal_summon_activity") or [0, 0])[0]),
        "contains_targets": {name: (code in codes)
                             for name, code in TARGETS.items()},
    }


def build_one(spec, goal_name, goal, facts, src, out_idx):
    row = solver.solve_goal(
        spec, goal, src, facts, declared_hand=spec["hand"],
        max_expansions=1500, time_limit=8.0)
    if not row.get("engine_verified"):
        return {"ok": False, "status": row.get("status"),
                "goal_name": goal_name}
    plan = row["plan"]["steps"]
    res = PR.build_opening_turn(spec, plan, goal, facts,
                                corpus=src.corpus, script_source="lua")
    snap = res["snap"]
    state = S11.full_state(snap)
    summ = snapshot_summary(snap, 0)
    avail = list((res.get("stop_prompt") or {}).get("choices") or ())
    rec = {
        "schema": "r11_endboard_v1",
        "id": f"E{out_idx:03d}",
        "kind": "real_opening_endboard",
        "generated_from": {"seed": spec.get("seed"), "goal_name": goal_name,
                           "goal": goal, "algorithm": "greedy/goal_count",
                           "max_expansions": 1500, "time_limit": 8.0},
        "initial_hand": [int(x) for x in spec.get("hand", ())],
        "initial_deck_order": [int(x) for x in spec.get("deck", ())],
        "initial_full_deck_order": ([int(x) for x in spec.get("hand", ())] +
                                    [int(x) for x in spec.get("deck", ())]),
        "initial_opp_hand": [int(x) for x in spec.get("opp_hand", ())],
        "initial_opp_deck_order": [int(x) for x in spec.get("opp_deck", ())],
        "initial_opp_extra": [int(x) for x in spec.get("opp_extra", ())],
        "initial_rules": spec.get("rules"),
        "initial_extra": [int(x) for x in spec.get("extra", ())],
        "opponent_meta": spec.get("_r11_opp_meta"),
        "plan_steps": plan,
        "actions": res["actions"],
        "action_count": len(res["actions"]),
        "trace": res.get("trace"),
        "end_status": res["end_status"],
        "failure": res.get("failure"),
        "goal_satisfied_mid_combo": bool(
            row.get("engine_verified")),
        "state": state,
        "summary": summ,
        "available_followups_at_opponent_main": avail,
        "features": _features(state),
        "restore": {"method": "prefix_replay",
                    "prefix_len": len(res["actions"])},
        "unsupported": state.get("unsupported"),
    }
    return {"ok": True, "record": rec, "result": res, "solve_row": row}


def build_many(seeds, goals=("full", "pair", "hana", "crystal"),
               out_dir=None, opp_deck="耀圣", prefix="E"):
    out_dir = out_dir or common.ensure("endboards")
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    decks = common.deck_sets()
    main_counts = decks["C"]["main"]
    extra = decks["D"]["extra"]
    records, failures = [], []
    idx = 0
    for seed in seeds:
        spec, _od = make_duel_spec(main_counts, extra, seed, opp_deck=opp_deck)
        facts = src.load_all(list(core.semantic_scope(spec)))
        for gname in goals:
            goal = R.target_goals(include_user=True)[gname]
            try:
                out = build_one(spec, gname, goal, facts, src, idx)
            except Exception as exc:
                failures.append({"seed": seed, "goal": gname,
                                 "error": str(exc)})
                continue
            if out["ok"]:
                out["record"]["id"] = f"{prefix}{len(records):03d}"
                records.append(out["record"])
                idx += 1
                break
            failures.append({"seed": seed, "goal": gname,
                             "status": out.get("status")})
    index = {
        "schema": "r11_endboard_index_v1",
        "count": len(records),
        "seeds": list(seeds),
        "opp_deck": opp_deck, "goals": list(goals),
        "records": [{"id": r["id"], "seed": r["generated_from"]["seed"],
                     "goal": r["generated_from"]["goal_name"],
                     "features": r["features"],
                     "states": r["state"]} for r in records],
        "failures": failures,
    }
    common.write_json(out_dir / f"endboards_{prefix}.json", index)
    with (out_dir / f"endboards_{prefix}.jsonl").open(
            "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    src.close()
    return index, records


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="900000-900011")
    ap.add_argument("--opp", default="耀圣")
    ap.add_argument("--prefix", default="E")
    args = ap.parse_args()
    a, b = args.seeds.split("-")
    seeds = list(range(int(a), int(b) + 1))
    idx, recs = build_many(seeds, opp_deck=args.opp, prefix=args.prefix)
    print(json.dumps({"count": idx["count"],
                      "failures": len(idx["failures"]),
                      "targets": {n: sum(1 for r in recs
                                         if r["features"]["contains_targets"][n])
                                  for n in TARGETS}}, ensure_ascii=False))
