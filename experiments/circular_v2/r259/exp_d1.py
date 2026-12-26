"""D1 deck builder (split from exp_decks)."""
import hashlib
from collections import Counter

from . import builder_report as BR, build_core as BC, deck_verify as DV
from . import handeval as HE, paths as P, recipes as RC, witch_probe as WP


def _h(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def build_d1(seed=259):
    """D1: 魔女的一击 deck (4-card opponent-negation route; preloaded evidence)."""
    idx = BC.load_index("case_witch_strike")
    core = [36458063, 78700060, 7672244, 423585]
    synth = {"id": "d1_witch_route", "starter": core[0],
             "slots": {"H": [{"k": "named", "cid": c, "zone": "HAND",
                              "source_cid": c} for c in core],
                       "D": [], "E": []},
             "slots_info": {"required_main": {str(c): 1 for c in core},
                            "required_extra": {}},
             "plan": {"steps": [], "outcomes": [], "hand_init": core},
             "evidence": "S4_preloaded",
             "P": {"opponent_play_required": True,
                   "external": [{"kind": "preloaded_opponent_negator_trap"}]}}
    pool = [c for c in idx.main if c not in core]
    pool.sort(key=lambda c: _h(seed, "d1fill", c))
    rows = []
    for a in range(1, 4):
        for b in range(1, 4):
            for c in range(1, 4):
                for d in range(1, 4):
                    counts = Counter({core[0]: a, core[1]: b, core[2]: c,
                                      core[3]: d})
                    rest = 40 - sum(counts.values())
                    fill, left = RC.allocate_fill(pool, rest, max_copies=3,
                                                  current=counts)
                    counts.update(fill)
                    if sum(counts.values()) != 40:
                        continue
                    m = HE.exact_metrics(counts, {}, [synth], index=idx)
                    rows.append({"main": dict(counts),
                                 "metrics": {"p_combo": m["p_combo"],
                                             "p_one_card": m["p_one_card"],
                                             "p_multi_line": m["p_multi_line"],
                                             "p_brick": m["p_brick"],
                                             "p_utility": m["p_utility"],
                                             "p_dup_hopt": m["p_dup_hopt"],
                                             "per_tactic": m["per_tactic"]}})
    rows.sort(key=lambda r: (-r["metrics"]["p_combo"],
                             r["metrics"]["p_brick"]))
    chosen = rows[0]
    main_c = Counter(chosen["main"])
    arr = sorted(main_c.elements())
    probes = WP.run_all()
    deck = {"main": arr, "extra": [], "side": []}
    hc = DV.classify_hands(arr, [synth], index=idx, n_hands=200, seed=seed)
    rec = {
        "ok": True, "name": "d1_witch_strike", "pool": idx.name,
        "variant": "witch_preloaded_route", "seed": seed, "target": 36458063,
        "main_size": 40, "extra_limit": 15, "max_copies": 3,
        "main_counts": {str(k): v for k, v in sorted(main_c.items())},
        "extra_counts": {}, "deck": deck, "metrics": chosen["metrics"],
        "hand_classes": {"n_hands": hc["n_hands"], "counts": hc["counts"],
                         "probabilities": hc["probabilities"]},
        "core_tactic_ids": [synth["id"]],
        "core_tactics_summary": [{
            "id": synth["id"], "evidence": "S4_preloaded",
            "hand": core,
            "steps": [["preloaded_probe", "36458063", "e3"]],
            "required_main": {str(c): 1 for c in core},
            "opponent": True, "external": synth["P"]["external"]}],
        "tactic_verification": [{
            "tactic_id": "probe_activation_negated",
            "ok": probes["activation_negated"]["engine_verification"],
            "checks": probes["activation_negated"]["checks"]},
            {"tactic_id": "probe_doomcaliber_gift",
             "ok": probes["doomcaliber_gift"]["engine_verification"],
             "checks": probes["doomcaliber_gift"]["checks"]}],
        "pair_verification": [],
        "pareto": [{"main": {str(k): v for k, v in r["main"].items()},
                    "p_combo": r["metrics"]["p_combo"],
                    "p_brick": r["metrics"]["p_brick"]} for r in rows[:8]],
        "counts_optimization": {"n_evaluated": len(rows),
                                "variable_cards": core,
                                "chosen_var": {str(c): chosen["main"][c]
                                               for c in core}},
        "unverified_cards": [c for c in sorted(main_c) if c not in core][:20],
        "engine_traces": {"probes": {k: {"checks": v.get("checks"),
                                         "trace_n": len(v.get("trace") or [])}
                                     for k, v in probes.items()}},
        "notes": [
            "通用己方回合规划器无法表示对手无效事件，目标发现返回 0 条；"
            "本卡组路线由 4 张指定牌（魔女的一击/死灵骑士/紫烟的间者/召唤僧）"
            "构成，真实引擎证据为预载初态探针（魔女已盖放+对手已设神之宣告；"
            "或魔女已盖放+我方场上死灵骑士），非自然起手单回合完整验证。",
            "四卡齐上手概率极低（见精确起手概率）；这是当前技术的明确瓶颈，"
            "不是可用竞技卡组。"],
        "elapsed_s": 0,
    }
    rec["core_tactics"] = [synth]
    paths = BR.write_build(rec, idx)
    rec.pop("core_tactics", None)
    rec["outputs"] = paths
    return rec
