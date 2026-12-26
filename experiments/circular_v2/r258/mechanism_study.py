"""Mechanism-specific statistics from real-engine branch probes."""
from collections import Counter, defaultdict

from experiments.circular_v2.r258 import env_table as ET, paths as P


def _summ_card(detail):
    samples = detail.get("samples") or ()
    br = [s for s in samples if s.get("outcome")]
    outcomes = Counter(s.get("outcome") for s in br)
    lost = Counter()
    gained = Counter()
    mech_kinds = Counter()
    draws, summons = [], []
    draw_codes = Counter()
    negated_codes = Counter()
    zero = 0
    for s in br:
        for k in s.get("observed_lost") or ():
            lost[k] += 1
        for k in s.get("observed_gained") or ():
            gained[k] += 1
        m = s.get("mechanism") or {}
        if m.get("negated"):
            mech_kinds["negated_opponent"] += 1
        for k in ("activation_negated", "effect_negated", "summon_negated"):
            if m.get(k):
                mech_kinds[k] += 1
        for k in ("our_activation_negated", "our_effect_negated"):
            if m.get(k):
                mech_kinds[k] += 1
        if m.get("destroyed"):
            mech_kinds["destroyed"] += 1
        if m.get("gy_to_removed"):
            mech_kinds["gy_to_removed"] += 1
        if m.get("our_draw_count", 0) > 0:
            mech_kinds["drew_cards"] += 1
        if (not m.get("our_activation_negated") and
                not m.get("our_effect_negated") and not s.get("has_impact")):
            zero += 1
        draws.append(int(m.get("our_draw_count") or 0))
        summons.append(int(m.get("summon_events") or 0))
        for c in m.get("our_draw_codes") or ():
            draw_codes[str(c)] += 1
        for c in m.get("negator_codes") or ():
            negated_codes[str(c)] += 1
    n = len(br)
    return {
        "branch_samples": n,
        "offered_records": sum(1 for s in samples if s.get("offered")),
        "outcome_counts": dict(outcomes),
        "lost_predicate_counts": dict(lost),
        "gained_predicate_counts": dict(gained),
        "mechanism_kind_counts": dict(mech_kinds),
        "zero_benefit_samples": zero,
        "draw_total": sum(draws),
        "draw_per_branch_mean": sum(draws) / n if n else None,
        "draw_per_summon_event": (sum(draws) / sum(summons)
                                  if sum(summons) else None),
        "summon_events_total": sum(summons),
        "draw_codes": dict(draw_codes),
        "negator_codes": dict(negated_codes),
        "same_endboard_rate": (sum(1 for s in br if s.get("same_endboard"))
                               / n if n else None),
        "interrupt_rate": (sum(1 for s in br if s.get(
            "fixed_route_status") == "interrupted") / n if n else None),
        "loss_rate": (sum(1 for s in br if s.get("observed_lost"))
                      / n if n else None),
        "gain_rate": (sum(1 for s in br if s.get("observed_gained"))
                      / n if n else None),
        "impact_rate": (sum(1 for s in br if s.get("has_impact"))
                        / n if n else None),
        "unknown_ratio_mean": (sum(s.get("unknown_ratio") or 0
                                   for s in br) / n if n else None),
        "target_outcomes": [
            {"seed": s.get("seed"), "prompt": s.get("window_prompt"),
             "outcome": s.get("outcome"),
             "interrupt": s.get("fixed_route_status"),
             "lost": s.get("observed_lost"), "impact": s.get("has_impact"),
             "mechanism": s.get("mechanism"),
             "opp_resources": s.get("opponent_resources")}
            for s in br[:6]],
    }


def summarize_env(env):
    doc = ET.load_env_probe(env)
    cards = {}
    for cid, st in (doc.get("branch_cards") or {}).items():
        cards[cid] = _summ_card((doc.get("branch_detail") or {}).get(cid) or {})
    return {"env": env, "n_natural": doc.get("n_natural"),
            "cards": cards}


def summarize_all(envs=("yaosheng", "zhanji")):
    out = {env: summarize_env(env) for env in envs}
    cross = {}
    for env in envs:
        for cid, row in out[env]["cards"].items():
            cross.setdefault(cid, {})[env] = {
                "impact_rate": row["impact_rate"],
                "same_endboard_rate": row["same_endboard_rate"],
                "interrupt_rate": row["interrupt_rate"],
                "draw_total": row["draw_total"],
                "branch_samples": row["branch_samples"]}
    return {"schema": "r258_mechanism_v1", "envs": out, "cross_env": cross}
