"""Corrected engine replay: offered-vs-chosen mapping and alternative routes."""
import time

from experiments.circular_v2.r231 import decks as DK
from experiments.circular_v2.r24 import engine_drive as ED
from experiments.circular_v2.r24 import engine_replay as ER
from experiments.circular_v2.r24 import engine_replay_util as U
from . import paths
from . import replay_plan as RP

GENERIC = ["yes:", "activate:", "chain:", "spsummon:", "summon:", "place:",
           "select:", "sset:", "mset:", "no_chain"]
def _choose(policy, plan, labels, used, seen):
    first = next((i for i in range(len(plan)) if i not in used), None)
    cands = RP.plan_candidates(plan, labels, used)
    wrong = RP.wrong_type_candidates(plan, labels, used)
    for _, _, lab, _k in wrong:
        seen.add(lab)
    for _, _, lab in cands:
        seen.add(lab)
    if cands:
        cands.sort(key=lambda x: x[0])
        i, j, lab = cands[0]
        return j, lab, ("match" if i == first else "out_of_order"), i
    if policy == "alternative":
        wfirst = [w for w in wrong if w[0] == first]
        if wfirst:
            i, j, lab, _ = wfirst[0]
            return j, lab, "alternative_type", i
    for pref in GENERIC:
        for j, lab in enumerate(labels):
            if lab == pref or lab.startswith(pref):
                return j, lab, "fallback", None
    return 0, labels[0] if labels else "", "filler", None


def _run_once(probe, plan, policy):
    BC, Driver, CF = ED._bc()
    drv = Driver(ED.build_spec(probe))
    used, matched, steps, seen = set(), [], [], set()
    wrong_offered = []
    try:
        for step in range(30):
            p = drv.ev.get("prompt")
            if not p:
                break
            raw, err = CF.prompt_choices(p) if p else (None, None)
            if not raw:
                steps.append({"i": step, "prompt": p.get("name"),
                              "labels": [], "error": err})
                break
            labels = [c.get("label") or "" for c in raw]
            before = ED.snap(drv.session)
            j, lab, kind, plan_idx = _choose(policy, plan, labels, used, seen)
            # record wrong-type offers for the first unmatched action
            first = next((i for i in range(len(plan)) if i not in used), None)
            if first is not None:
                for w in RP.wrong_type_candidates(plan, labels, used):
                    if w[0] == first and (first, w[2]) not in wrong_offered:
                        wrong_offered.append((first, w[2], w[3]))
            pick = raw[j] if j < len(raw) else raw[0]
            drv.session.respond(pick)
            drv.ev = drv.session.advance()
            after = ED.snap(drv.session)
            if kind in ("match", "out_of_order", "alternative_type")                     and plan_idx is not None:
                used.add(plan_idx)
                matched.append(plan_idx)
            steps.append({
                "i": step, "prompt": p.get("name"),
                "labels": labels, "chosen": pick.get("label"),
                "kind": kind, "plan_idx": plan_idx,
                "before": before, "after": after,
            })
        final = ED.snap(drv.session)
        events = drv.session.events
        ev = [e.get("kind") for e in events]
        final_cids = set()
        for loc_items in ((final.get("zones") or {}).get("0") or {}).values():
            for x in loc_items or ():
                if x.get("code"):
                    final_cids.add(int(x["code"]))
        plan_cids = [int(a["cid"]) for a in plan if a.get("cid")]
        missing = [{"plan_idx": i, "type": plan[i].get("type"),
                    "cid": plan[i].get("cid"),
                    "name": plan[i].get("name"),
                    "correct_label_seen": any(
                        RP.match_label(l, RP.expected_labels(plan[i]))
                        for l in seen),
                    "wrong_type_seen": any(
                        w[0] == i for w in wrong_offered)}
                   for i in range(len(plan)) if i not in used]
        result = {
            "policy": policy, "steps": steps, "final": final,
            "plan_total": len(plan), "matched": matched,
            "missing": missing, "used": sorted(used),
            "wrong_type_offered": [{"plan_idx": i, "label": l, "kind": k}
                                   for i, l, k in wrong_offered],
            "out_of_order": any(s.get("kind") == "out_of_order" for s in steps),
            "type_remapped": any(s.get("kind") == "alternative_type"
                                 for s in steps),
            "alternative_steps": [s for s in steps
                                  if s.get("kind") in ("alternative_type",
                                                       "out_of_order")],
            "plan_cids_in_final": sorted(set(plan_cids) & final_cids),
            "plan_cids_total": len(set(plan_cids)),
            "chain_activate": ev.count("chain_activate"),
            "chain_solved": ev.count("chain_solved"),
            "chain_negated": ev.count("chain_negated"),
            "core_errors": list(drv.session.core.errors),
        }
        return result
    finally:
        try:
            drv.close()
        except Exception:
            pass


def _compact(run):
    return {k: run.get(k) for k in (
        "policy", "plan_total", "matched", "missing", "out_of_order",
        "type_remapped", "wrong_type_offered", "plan_cids_in_final",
        "plan_cids_total", "chain_activate", "chain_solved",
        "chain_negated", "core_errors")} | {
        "chosen": [s.get("chosen") for s in run.get("steps") or ()],
        "kinds": [s.get("kind") for s in run.get("steps") or ()],
        "steps": [{"i": s.get("i"), "prompt": s.get("prompt"),
                   "chosen": s.get("chosen"), "kind": s.get("kind"),
                   "plan_idx": s.get("plan_idx"),
                   "labels": (s.get("labels") or [])[:10]}
                  for s in run.get("steps") or ()]}


def run():
    t0 = time.perf_counter()
    real = paths.read_json(paths.R24_OUT / "real_hands_r24.json")
    rdir = paths.ensure(paths.OUT / "replays_v2")
    rows = []
    for row in ER._rows(real):
        deck = DK.load_deck(row["deck"])
        hand = row["hand"]
        absr = U.abstract(deck, hand)
        plan = absr["plan"]
        probe = {"setup": {"hand": hand, "deck": deck["main"],
                           "extra": deck["extra"]},
                 "prefer": U.prefixes(plan) + GENERIC}
        orig = _run_once(probe, plan, "original") if plan else None
        alt = _run_once(probe, plan, "alternative") if plan else None
        if orig:
            paths.write_json(rdir / (row["label"] + "_original.json"),
                             _compact(orig))
        if alt:
            paths.write_json(rdir / (row["label"] + "_alternative.json"),
                             _compact(alt))
        rows.append({
            "label": row["label"], "deck": row["deck"],
            "source": row["source"], "hand": hand,
            "hand_names": [U.name(c) for c in hand],
            "abstract": absr,
            "original": _compact(orig) if orig else None,
            "alternative": _compact(alt) if alt else None,
            "original_full_success": bool(
                orig and not orig["missing"] and not orig["out_of_order"]),
            "original_actions_covered": bool(orig and not orig["missing"]),
            "alternative_full_success": bool(alt and not alt["missing"]),
            "alternative_type_remapped": bool(alt and alt.get("type_remapped")),
            "alternative_progress": bool(
                alt and orig and (len(alt["matched"]) > len(orig["matched"])
                                  or len(alt["plan_cids_in_final"])
                                  > len(orig["plan_cids_in_final"]))),
        })
    stats = {
        "hands": len(rows), "with_plan": sum(1 for r in rows if r["abstract"]["plan"]),
        "original_full_success": sum(1 for r in rows if r["original_full_success"]),
        "original_actions_covered": sum(1 for r in rows if r["original_actions_covered"]),
        "alternative_full_success": sum(1 for r in rows if r["alternative_full_success"]),
        "alternative_type_remapped": sum(1 for r in rows if r["alternative_type_remapped"]),
        "alternative_progress": sum(1 for r in rows if r["alternative_progress"]),
        "original_matched_total": sum(len(r["original"]["matched"]) for r in rows if r["original"]),
        "alternative_matched_total": sum(len(r["alternative"]["matched"]) for r in rows if r["alternative"]),
        "original_missing_total": sum(len(r["original"]["missing"]) for r in rows if r["original"]),
        "alternative_missing_total": sum(len(r["alternative"]["missing"]) for r in rows if r["alternative"]),
        "wrong_type_offered_total": sum(len(r["original"]["wrong_type_offered"]) for r in rows if r["original"]),
    }
    out = {"schema": "r25_engine_replay_v2", "rows": rows, "stats": stats,
           "elapsed_s": round(time.perf_counter() - t0, 3),
           "note": "original=strict plan order; alternative=out-of-order/"
                   "wrong-type fallback; replay files in replays_v2/"}
    paths.write_json(paths.OUT / "engine_replay_v2.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print(d["stats"])
    for r in d["rows"]:
        o, a = r["original"], r["alternative"]
        print(r["label"], o["matched"], "alt", a["matched"],
              "remap", a.get("type_remapped"))
    print("elapsed", d["elapsed_s"])
