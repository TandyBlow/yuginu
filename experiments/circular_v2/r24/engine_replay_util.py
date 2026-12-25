"""Helpers for real-engine replay: plan prefixes, label parsing, matching."""
from experiments.circular_v2.r23 import identity as ID

from . import model as MD
from . import solver as SV

ACTION_HEADS = {"summon": "normal_summon", "spsummon": "extra_summon",
                "activate": "activate", "chain": "activate",
                "yes": "trigger", "sset": "set_trap", "mset": "set_trap",
                "place": "activate_place", "no_chain": "skip_pending"}


def name(cid):
    try:
        return ID.name(int(cid))
    except Exception:
        return str(cid)


def label_action(label):
    parts = (label or "").split(":")
    head = parts[0]
    if head not in ACTION_HEADS:
        return None
    cid = None
    for p in parts[1:3]:
        if p.startswith("c") and p[1:].isdigit():
            cid = int(p[1:])
            break
    return {"engine_type": ACTION_HEADS[head], "cid": cid, "label": label}


def prefixes(actions):
    out = []
    for a in actions:
        t, cid = a.get("type"), a.get("cid")
        if t in ("normal_summon", "tribute_summon"):
            out.append("summon:c%d" % cid)
        elif t == "extra_summon":
            out.append("spsummon:c%d" % cid)
        elif t in ("activate", "trigger"):
            out += ["activate:c%d" % cid, "chain:0:c%d" % cid,
                    "chain:1:c%d" % cid, "spsummon:c%d" % cid]
        elif t == "set_trap":
            out += ["sset:c%d" % cid, "mset:c%d" % cid]
        elif t == "skip_pending":
            out.append("no_chain")
        elif t == "activate_place":
            out.append("activate:c%d" % cid)
        if cid:
            out += ["select:c%d" % cid, "yes:c%d" % cid]
    seen, uniq = set(), []
    for p in out:
        if p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq


def abstract(deck, hand, depth=3, budget=120):
    st = MD.build_state(deck, hand)
    res = SV.Solver(choice_cap=2).dfs(st, depth=depth, budget=budget)
    best = SV.best_record(res)
    if not best:
        return {"plan": [], "cap_count": 0, "terminal": False,
                "effective": False, "steps": []}
    plan = [a for a in best["actions"] if a.get("type") != "skip_pending"]
    return {"plan": [{"type": a["type"], "cid": a.get("cid"),
                      "name": name(a.get("cid"))} for a in plan],
            "cap_count": best["capability"]["cap_count"],
            "terminal": bool(best["capability"]["terminal"]),
            "effective": bool(best["capability"]["effective"]),
            "steps": best["depth"]}


def _compat(p, e):
    if e["engine_type"] == p["type"]:
        return True
    return (p["type"] in ("activate", "trigger")
            and e["engine_type"] in ("activate", "extra_summon", "trigger"))


def match(plan, chosen):
    execs = [x for x in (label_action(c) for c in chosen) if x]
    matched, missing, mismatches, used = [], [], [], set()
    for p in plan:
        cand = [i for i, x in enumerate(execs) if i not in used
                and x["cid"] == p["cid"] and _compat(p, x)]
        if not cand:
            cand = [i for i, x in enumerate(execs) if i not in used
                    and x["cid"] == p["cid"]]
        if not cand:
            missing.append(p)
            continue
        i = cand[0]
        used.add(i)
        rec = {"plan": p, "engine": execs[i], "type_ok": _compat(p, execs[i])}
        (matched if rec["type_ok"] else mismatches).append(rec)
    hand_cids = {p["cid"] for p in plan}
    return {"executed_actions": execs, "matched": matched,
            "missing": missing, "type_mismatches": mismatches,
            "planned_cids_seen": sorted({x["cid"] for x in execs
                                         if x["cid"] in hand_cids})}


def compact(run):
    steps = [{"i": s.get("i"), "prompt": s.get("prompt"),
              "labels": (s.get("labels") or [])[:12],
              "chosen": s.get("chosen"), "events": s.get("events")}
             for s in run.get("steps") or ()]
    fin = run.get("final") or {}
    zones = {}
    for loc, items in ((fin.get("zones") or {}).get("0") or {}).items():
        if loc in ("hand", "mzone", "szone", "emz", "grave", "removed",
                   "extra", "fzone"):
            zones[loc] = [{"code": x.get("code"),
                           "name": name(x.get("code"))} for x in items]
    return {"steps": steps, "final_zones": zones,
            "final_deck_counts": fin.get("deck_counts"),
            "error": run.get("error")}
