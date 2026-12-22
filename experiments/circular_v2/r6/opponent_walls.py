"""Wall definitions, pair replay, window scan, and replan helpers."""
import copy

from ..goaless_search import explore_goaless
from ..replay import entry_to_choice, prompt_hash
from .continuation import Driver, _pref_choice
from .core import R6_RESULTS, read_json, r6_cfg
from .fulfillment_common import state_summary

WALLS = {
    "empty": {"mzone": [], "szone": [], "grave": [], "code": None},
    "math_core": {
        "mzone": [{"code": 64211118, "position": 1, "sequence": 0},
                  {"code": 39138610, "position": 1, "sequence": 2},
                  {"code": 59859086, "position": 1, "sequence": 1}],
        "szone": [{"code": 87804365, "position": 0x0A, "sequence": 0}],
        "grave": [92422871, 36521307, 27182739, 17946349], "code": 39138610},
    "math_dragon_no_accord": {
        "mzone": [{"code": 64211118, "position": 1, "sequence": 0}],
        "szone": [{"code": 87804365, "position": 0x0A, "sequence": 0}],
        "grave": [92422871], "code": 92422871},
    "elf_base": {
        "mzone": [{"code": 84815190, "position": 1, "sequence": 2},
                  {"code": 50954680, "position": 1, "sequence": 3}],
        "szone": [{"code": 24092792, "position": 0x0A, "sequence": 0}],
        "grave": [], "code": 84815190},
    "elf_unprotected": {
        "mzone": [{"code": 84815190, "position": 1, "sequence": 2},
                  {"code": 50954680, "position": 1, "sequence": 3},
                  {"code": 79606837, "position": 1, "sequence": 4}],
        "szone": [{"code": 24092792, "position": 0x0A, "sequence": 0}],
        "grave": [], "code": 84815190},
    "elf_fuushi": {
        "mzone": [{"code": 84815190, "position": 1, "sequence": 2},
                  {"code": 50954680, "position": 1, "sequence": 3},
                  {"code": 33158448, "position": 1, "sequence": 1}],
        "szone": [{"code": 24092792, "position": 0x0A, "sequence": 0}],
        "grave": [], "code": 33158448},
}


def load_opp_baseline(root):
    ad = read_json(R6_RESULTS / "search_a" / "math_cand_nat_7.json")
    hits = []
    for t in ad["terminals"]:
        st = t.get("state") or {}
        fld = {e["code"] for e in st.get("field_entries") or ()}
        if 64211118 in fld and 87804365 in set(st.get("szone_codes") or ()):
            hits.append(t)
    hits.sort(key=lambda t: t["prefix_len"])
    term = hits[0]
    spec = copy.deepcopy(ad["spec"])
    spec["forbidden"] = set(spec.get("forbidden") or [])
    spec["opp_hand"] = []
    spec["opp_deck"] = [89631139] * 30
    spec["opp_extra"] = []
    return {"terminal": term, "prefix": term["prefix"], "spec": spec,
            "source_run": "math_cand_nat_7", "hand": spec["hand"],
            "seed": spec.get("seed")}


def _with_wall(spec, wall):
    sp = copy.deepcopy(spec)
    sp["opp_mzone"] = copy.deepcopy(wall["mzone"])
    sp["opp_szone"] = copy.deepcopy(wall["szone"])
    sp["opp_grave"] = list(wall["grave"])
    return sp


def _has_code(raw, codes):
    if not codes:
        return False
    return any(f"c{c}" in x["label"] for c in codes for x in raw)


def pair_replay(baseline, wall_name, root, corpus):
    wall = WALLS[wall_name]
    sp = _with_wall(baseline["spec"], wall)
    drv = Driver(sp, root, corpus)
    try:
        rr = drv.replay_prefix(baseline["prefix"], relax_hash=True)
        snap = drv.session.snapshot2()
        st = state_summary(snap)
        base_term = baseline["terminal"].get("state") or {}
        base_field = sorted(e["code"] for e in base_term.get("field_entries") or ())
        base_szone = sorted(base_term.get("szone_codes") or ())
        cur_field = sorted(e["code"] for e in st.get("our_field", ()))
        cur_szone = sorted(st.get("our_szone", ()))
        return {
            "wall": wall_name, "replay": rr,
            "baseline_field": base_field, "baseline_szone": base_szone,
            "replayed_field": cur_field, "replayed_szone": cur_szone,
            "pair_replay_equal": (rr.get("ok") and base_field == cur_field
                                  and base_szone == cur_szone),
            "state": st, "core_errors": list(drv.session.core.errors),
        }
    finally:
        drv.close()


def _scan_to_wall_window(prefix, sp, wall, root, corpus):
    drv = Driver(sp, root, corpus)
    wall_codes = [wall["code"]] if wall.get("code") else []
    for idx, ent in enumerate(prefix):
        matched = False
        for _ in range(12):
            if drv.ev["kind"] != "prompt":
                return drv, {"ok": False, "reason": "ended", "step": idx}
            p = drv.ev["prompt"]
            raw, err = drv.raw()
            if err:
                return drv, {"ok": False, "reason": "unsupported", "error": err}
            if p.get("player") == drv.opponent and wall_codes and \
                    _has_code(raw, wall_codes):
                return drv, {"ok": True, "step": idx, "prompt": p["name"],
                             "labels": [c["label"] for c in raw]}
            if ent.get("pt") == p["name"] and ent.get("ph") == prompt_hash(p):
                drv.respond(entry_to_choice(ent), "replay")
                matched = True
                break
            if p.get("player") == drv.opponent:
                ch = _pref_choice(raw) or raw[0]
                drv.respond(ch, "opp_pass")
                if ent.get("pt") == p["name"] and str(
                        ent.get("label", "")) in ("no_chain", "no:", "cancel",
                                                 "finish", "no", "to_ep", "to_bp"):
                    matched = True
                    break
                continue
            if ent.get("pt") == p["name"]:
                hit = next((c for c in raw
                            if c["label"] == ent.get("label")), None)
                if hit is not None:
                    drv.respond(hit, "replay_semantic")
                    matched = True
                    break
            return drv, {"ok": False, "reason": "prompt_mismatch",
                         "step": idx, "expected": ent.get("pt"),
                         "got": p["name"]}
        if not matched:
            return drv, {"ok": False, "reason": "not_matched", "step": idx}
    return drv, {"ok": False, "reason": "no_window"}


def _replan(sp, prefix, root, corpus, replan_nodes):
    cfg = r6_cfg(node_budget=replan_nodes, time_budget=20.0)
    res = explore_goaless(
        sp, mode=cfg.pruning_mode, max_nodes=replan_nodes, timeout=20.0,
        max_depth=cfg.max_depth, root=root, corpus=corpus,
        collect_snapshots=True, measure_memory=False,
        dedup_states=cfg.effective_dedup(),
        symmetry_prune=cfg.symmetry_prune(), start_prefix=prefix,
        script_source="lua", strict_scripts=False,
        allow_missing_scripts=True, collect_features=True)
    terms = res.get("terminals", ())
    best, best_key, best_state = None, None, None
    for t in terms:
        snap = t.get("snapshot")
        if snap is None:
            continue
        st = state_summary(snap)
        metric = (len(st["our_field"]) + len(st["our_szone"]),
                  (t.get("features") or {}).get("activation_count", 0),
                  -(t.get("prefix_len") or 10 ** 9))
        if best_key is None or metric > best_key:
            best, best_key, best_state = t, metric, st
    return {
        "nodes": res.get("stats", {}).get("nodes_explored"),
        "terminals": len(terms), "budget": res.get("stats", {}).get("budget"),
        "elapsed_sec": res.get("stats", {}).get("elapsed_sec"),
        "best_state": best_state,
        "best_termination": (best or {}).get("termination"),
        "best_prefix_sha256": (best or {}).get("prefix_sha256"),
        "best_prefix_len": (best or {}).get("prefix_len"),
    }


def _compare(baseline, replan, post=None):
    base_st = baseline["terminal"].get("state") or {}
    base_field = {e["code"] for e in base_st.get("field_entries") or ()}
    base_szone = set(base_st.get("szone_codes") or ())
    best_state = replan.get("best_state")
    best_field = {e["code"] for e in (best_state or {}).get("our_field", ())}
    best_szone = set((best_state or {}).get("our_szone", ()))
    out = {
        "baseline_field": sorted(base_field),
        "baseline_szone": sorted(base_szone),
        "replan_field": sorted(best_field),
        "replan_szone": sorted(best_szone),
        "baseline_field_present_in_replan": sorted(base_field & best_field),
        "baseline_field_missing_in_replan": sorted(base_field - best_field),
        "baseline_szone_present_in_replan": sorted(base_szone & best_szone),
        "baseline_szone_missing_in_replan": sorted(base_szone - best_szone),
        "replan_budget": replan.get("budget"),
    }
    if post is not None:
        out["wall_resources_after"] = {
            "wall_field": post["opp_field"], "wall_szone": post["opp_szone"],
            "wall_grave": post["opp_grave"]}
    return out
