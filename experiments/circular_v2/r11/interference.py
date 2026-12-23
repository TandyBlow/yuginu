"""Real-engine interference enumeration from stored endboard prefixes."""
import itertools

from ..choice_filter import prompt_choices
from . import common, snapshot_r11 as S11
from .interference_core import (baseline_action, drive_branch, replay,
                                spec_from_record)


def probe_action(rec, action_labels, corpus=None, max_options=8,
                 max_branches=16):
    base = baseline_action(rec, action_labels, corpus=corpus)
    if not base["ok"] and base["status"] != "opponent_idle":
        return {"endboard_id": rec.get("id"), "actions": action_labels,
                "baseline_status": base["status"],
                "failure": base.get("failure"), "windows": [],
                "single_responses": [], "combinations": [],
                "caps": {"max_options": max_options,
                         "max_branches": max_branches},
                "unexplained": [base.get("failure")] if base.get("failure")
                else []}
    rows, tried = [], 0
    unexplained = []
    for w in base["windows"]:
        for opt in w["options"][:max_options]:
            if tried >= max_branches:
                break
            tried += 1
            br = drive_branch(rec, action_labels,
                              {w["window"]: opt["index"]}, corpus=corpus)
            diff = S11.diff_state(base["final_state"], br["final_state"])
            code = None
            lab = opt["label"] or ""
            parts = lab.split(":")
            for tok in parts:
                if tok.startswith("c") and tok[1:].isdigit():
                    code = int(tok[1:])
                    break
            rows.append({
                "window": w["window"], "prompt": w["prompt"],
                "response_label": lab, "response_code": code,
                "branch_status": br["status"], "branch_ok": br["ok"],
                "hit": br["decisions_hit"],
                "impact": S11.impact_signature(diff),
                "resource_diff": diff,
                "steps": br["steps"],
            })
            if not br["ok"] and br["status"] not in ("end", "opponent_idle"):
                unexplained.append({"window": w["window"],
                                    "label": lab,
                                    "status": br["status"],
                                    "failure": br.get("failure")})
    combos = []
    pairs = []
    for w in base["windows"]:
        for opt in w["options"][:max_options]:
            pairs.append((w["window"], opt["index"], opt["label"]))
    for combo in list(itertools.combinations(pairs, 2))[:8]:
        if len({c[0] for c in combo}) < 2:
            continue
        dec = {c[0]: c[1] for c in combo}
        br = drive_branch(rec, action_labels, dec, corpus=corpus)
        diff = S11.diff_state(base["final_state"], br["final_state"])
        combos.append({
            "decisions": [{"window": c[0], "index": c[1],
                           "label": c[2]} for c in combo],
            "branch_status": br["status"], "branch_ok": br["ok"],
            "hit": br["decisions_hit"],
            "impact": S11.impact_signature(diff),
            "resource_diff": diff,
        })
        if not br["ok"] and br["status"] not in ("end", "opponent_idle"):
            unexplained.append({"combo": [c[2] for c in combo],
                                "status": br["status"],
                                "failure": br.get("failure")})
    return {"endboard_id": rec.get("id"), "actions": action_labels,
            "baseline_status": base["status"],
            "baseline_windows": base["windows"],
            "single_responses": rows, "combinations": combos,
            "caps": {"max_options": max_options, "max_branches": max_branches,
                     "max_combos": 8},
            "unexplained": unexplained}


def list_opponent_actions(rec, corpus=None, max_unique=12):
    rp = replay(rec, corpus=corpus)
    if not rp.get("ok"):
        return []
    p = rp["ev"]["prompt"]
    raw, _ = prompt_choices(p)
    rp["session"].close()
    if rp.get("owns_corpus") and hasattr(rp.get("corpus"), "close"):
        rp["corpus"].close()
    seen, out = set(), []
    for c in raw:
        lab = c.get("label") or ""
        key = (lab.split(":", 1)[0], lab.split(":")[1] if ":" in lab else lab)
        if key in seen:
            continue
        seen.add(key)
        if lab.startswith(("to_bp", "to_ep", "shuffle_hand")):
            continue
        out.append(lab)
        if len(out) >= max_unique:
            break
    return out


def run_matrix(records, corpus=None, out_name="matrix_r11"):
    out_dir = common.ensure("interference")
    all_rows = []
    for rec in records:
        actions = list_opponent_actions(rec, corpus=corpus, max_unique=8)
        for act in actions:
            res = probe_action(rec, [act], corpus=corpus)
            all_rows.append(res)
    for rec in records[:2]:
        actions = list_opponent_actions(rec, corpus=corpus, max_unique=10)
        usable = [a for a in actions
                  if a.startswith(("spsummon:", "activate:", "sset:"))]
        pairs = []
        if actions and usable:
            pairs.append((actions[0], usable[0]))
        for a, b in itertools.combinations(usable[:3], 2):
            pairs.append((a, b))
        for a, b in pairs[:3]:
            b_prefix = ":".join(b.split(":")[:2])
            res = probe_action(rec, [a, b_prefix], corpus=corpus,
                               max_options=4, max_branches=8)
            res["sequence_probe"] = True
            all_rows.append(res)
    out = {"schema": "r11_interference_matrix_v1",
           "endboard_ids": [r.get("id") for r in records],
           "actions_per_endboard": 8, "rows": all_rows,
           "summary": {
               "actions_tested": len(all_rows),
               "actions_with_windows": sum(
                   1 for r in all_rows if r.get("baseline_windows")),
               "single_responses_tried": sum(
                   len(r.get("single_responses") or ()) for r in all_rows),
               "combos_tried": sum(
                   len(r.get("combinations") or ()) for r in all_rows),
               "unexplained": sum(
                   len(r.get("unexplained") or ()) for r in all_rows),
           }}
    common.write_json(out_dir / f"{out_name}.json", out)
    return out
