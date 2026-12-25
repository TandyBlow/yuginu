"""Real-engine replay of abstract-positive five-card plans (R24 P1)."""
import json
import time

from experiments.circular_v2.r231 import decks as DK

from . import engine_drive as ED
from . import engine_replay_util as U
from . import paths

FOCUS_CARD = {"zhanji": "斩机 圆武", "yaosheng": "耀圣之花诗 卢西娜"}
SPECIFIED = (("zhanji", "deterministic_starter"),
             ("zhanji", "multiple_starters"),
             ("zhanji", "deck_targets_in_hand"),
             ("yaosheng", "deterministic_starter"),
             ("yaosheng", "multiple_starters"),
             ("yaosheng", "multiple_ns_starters"),
             ("yaosheng", "deck_targets_in_hand"))
GENERIC = ["activate:", "spsummon:", "summon:", "select:", "yes:", "place:"]


def _rows(real):
    rows = []
    for dn, sn in SPECIFIED:
        rows.append({"label": "%s_%s" % (dn, sn), "deck": dn,
                     "hand": real["specified"][dn][sn]["hand"],
                     "source": "specified"})
    for dn, cname in FOCUS_CARD.items():
        hit = next((r for r in real["natural"][dn] if cname in r["names"]),
                   None)
        if hit:
            rows.append({"label": "%s_natural_focus" % dn, "deck": dn,
                         "hand": hit["hand"], "source": "natural"})
    for i in range(2):
        rows.append({"label": "hero_natural_%d" % i, "deck": "hero",
                     "hand": real["natural"]["hero"][i]["hand"],
                     "source": "natural"})
    return rows


def run():
    t0 = time.perf_counter()
    real = paths.read_json(paths.OUT / "real_hands_r24.json")
    rdir = paths.ensure(paths.OUT / "replays")
    out_rows = []
    for row in _rows(real):
        deck = DK.load_deck(row["deck"])
        hand = row["hand"]
        absr = U.abstract(deck, hand)
        pref = U.prefixes(absr["plan"]) + GENERIC
        probe = {"setup": {"hand": hand, "deck": deck["main"],
                           "extra": deck["extra"]}, "prefer": pref}
        try:
            run_ = ED.run_steps(probe, max_steps=24)
        except Exception as exc:
            run_ = {"error": repr(exc), "steps": [], "final": {}}
        chosen = [s.get("chosen") for s in run_.get("steps") or ()
                  if s.get("chosen")]
        cmp_ = U.match(absr["plan"], chosen)
        comp = U.compact(run_)
        paths.write_json(rdir / (row["label"] + ".json"), comp)
        out_rows.append({
            "label": row["label"], "deck": row["deck"],
            "source": row["source"], "hand": hand,
            "hand_names": [U.name(c) for c in hand],
            "abstract": absr, "prefer": pref[:12], "chosen": chosen,
            "chosen_actions": [x for x in (U.label_action(c) for c in chosen)
                               if x],
            "match": cmp_, "n_steps": len(run_.get("steps") or ()),
            "run_error": run_.get("error"),
            "final_zones": comp["final_zones"],
            "replay_file": paths.rel(rdir / (row["label"] + ".json"))})
    with_plan = [r for r in out_rows if r["abstract"]["plan"]]
    full = [r for r in with_plan if r["match"]["matched"]
            and not r["match"]["missing"]
            and not r["match"]["type_mismatches"]]
    stats = {
        "hands": len(out_rows), "with_abstract_plan": len(with_plan),
        "all_plan_actions_executed": len(full),
        "plan_actions_total": sum(len(r["abstract"]["plan"])
                                  for r in with_plan),
        "plan_actions_matched": sum(len(r["match"]["matched"])
                                    for r in with_plan),
        "plan_actions_missing": sum(len(r["match"]["missing"])
                                    for r in with_plan),
        "type_mismatches": sum(len(r["match"]["type_mismatches"])
                               for r in with_plan),
        "replay_errors": sum(1 for r in out_rows if r["run_error"])}
    out = {"schema": "r24_engine_replay_v1", "rows": out_rows,
           "stats": stats, "elapsed_s": round(time.perf_counter() - t0, 3),
           "note": "ocgcore read-only replay of abstract V0 plans; generic "
                   "fill for non-plan prompts; replays in replays/"}
    paths.write_json(paths.OUT / "engine_replay_r24.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print(json.dumps(d["stats"], ensure_ascii=False))
    for r in d["rows"]:
        print(r["label"], "plan", [(p["type"], p["name"])
                                   for p in r["abstract"]["plan"]],
              "matched", len(r["match"]["matched"]),
              "missing", [p["name"] for p in r["match"]["missing"]],
              "mismatch", [(x["plan"]["name"], x["engine"]["label"])
                           for x in r["match"]["type_mismatches"]],
              "chosen", r["chosen"][:6])
