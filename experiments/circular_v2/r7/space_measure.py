"""Measure the actual response/decision space of the Lucina route."""
import math
from collections import Counter

from .core import ELF_CAND, ensure_dir, write_artifact
from .route_checkpoints import collect_route_checkpoints
from .route_replay import replay_route
from .space_measure_report import _zone_constraint_facts, render_space_zh


def _prompt_kind(prompt):
    return prompt


def measure_space(deck_name=ELF_CAND, replay=None, root=None, corpus=None,
                  script_source="lua", write=True):
    rep = replay_route(deck_name, root=root, corpus=corpus, replay=replay,
                       script_source=script_source, write=False)
    records = rep["records"]
    steps = {}
    by_prompt = Counter()
    by_chosen = Counter()
    raw_product = 1
    filtered_product = 1
    decisions = forced = 0
    log_raw = 0.0
    log_filtered = 0.0
    for r in records:
        n_raw = len(r["choices"])
        n_filtered = n_raw
        step = r["semantic_step"]
        st = steps.setdefault(step, {
            "semantic_kind": r["semantic_kind"], "prompts": 0,
            "decisions": 0, "forced": 0, "raw_product": 1,
            "raw_log10": 0.0, "max_raw_choices": 0,
            "prompt_types": {}, "chosen": [],
        })
        st["prompts"] += 1
        st["prompt_types"][r["prompt"]] = st["prompt_types"].get(r["prompt"], 0) + 1
        st["chosen"].append({"prompt": r["prompt"], "chosen": r["chosen"]["label"],
                             "raw_choices": n_raw, "note": r.get("note")})
        by_prompt[r["prompt"]] += 1
        by_chosen[r["chosen"]["label"].split(":", 1)[0]] += 1
        if n_raw > 1:
            decisions += 1
            st["decisions"] += 1
            st["raw_product"] *= n_raw
            st["raw_log10"] += math.log10(n_raw)
            st["max_raw_choices"] = max(st["max_raw_choices"], n_raw)
            raw_product *= n_raw
            log_raw += math.log10(n_raw)
            filtered_product *= n_filtered
            log_filtered += math.log10(n_filtered)
        else:
            forced += 1
            st["forced"] += 1
    route_choice_kinds = Counter()
    for r in records:
        lab = r["chosen"]["label"]
        route_choice_kinds[lab.split(":", 1)[0]] += 1
    zone_facts = _zone_constraint_facts(rep, root, corpus)
    cps = collect_route_checkpoints(deck_name=deck_name, root=root,
                                    corpus=corpus, replay=replay)
    filtered_product, log_filtered = 1, 0.0
    for cp in cps["checkpoints"]:
        if cp.get("state_hash") is None:
            continue
        n = max(1, int(cp["filtered_count"]))
        filtered_product *= n
        log_filtered += math.log10(n)
    # decision-type branch cost on the route
    decision_types = {}
    for r in records:
        if len(r["choices"]) <= 1:
            continue
        p = r["prompt"]
        d = decision_types.setdefault(p, {"count": 0, "branch_sum": 0,
                                          "branch_product": 1,
                                          "max_branch": 0})
        d["count"] += 1
        d["branch_sum"] += len(r["choices"])
        d["branch_product"] *= len(r["choices"])
        d["max_branch"] = max(d["max_branch"], len(r["choices"]))
    out = {
        "schema": "r7_space_measure_v1", "deck": deck_name,
        "legal": rep["legal"], "steps": rep["steps_completed"],
        "prompts_total": len(records), "decisions": decisions,
        "forced_operations": forced,
        "decision_ratio": round(decisions / max(1, len(records)), 4),
        "raw_branch_product": raw_product,
        "raw_branch_log10": round(log_raw, 4),
        "max_raw_choices": max((len(r["choices"]) for r in records), default=0),
        "filtered_branch_product": filtered_product,
        "filtered_branch_log10": round(log_filtered, 4),
        "by_prompt": dict(by_prompt),
        "chosen_prefix_counts": dict(by_chosen),
        "choice_kinds": dict(route_choice_kinds),
        "decision_types": decision_types,
        "per_step": {str(k): v for k, v in sorted(
            steps.items(), key=lambda kv: -1 if kv[0] is None else kv[0])},
        "zone_constraints": zone_facts,
        "position_choices": sum(1 for r in records if r["prompt"] == "SELECT_POSITION"
                                and len(r["choices"]) > 1),
        "material_or_card_choices": sum(
            1 for r in records if r["prompt"] in ("SELECT_CARD", "SELECT_SUM")
            and len(r["choices"]) > 1),
        "activation_choices": sum(
            1 for r in records if r["prompt"] in
            ("SELECT_IDLECMD", "SELECT_EFFECTYN") and len(r["choices"]) > 1),
        "optional_chain_decisions": sum(
            1 for r in records if r["prompt"] == "SELECT_CHAIN"
            and len(r["choices"]) > 1
            and any(c["label"] == "no_chain" for c in r["choices"])),
        "forced_chain_prompts": sum(
            1 for r in records if r["prompt"] == "SELECT_CHAIN"
            and len(r["choices"]) <= 1),
    }
    if write:
        rec = write_artifact("C", "space_measure.json", out)
        ensure_dir("C").joinpath("space_measure_zh.txt").write_text(
            render_space_zh(out), encoding="utf-8")
        out["_artifact"] = rec
    return out


if __name__ == "__main__":
    import json
    r = measure_space()
    print(json.dumps({k: r[k] for k in (
        "legal", "prompts_total", "decisions", "forced_operations",
        "raw_branch_product", "raw_branch_log10", "max_raw_choices",
        "position_choices", "material_or_card_choices", "activation_choices",
        "optional_chain_decisions")}, ensure_ascii=False, indent=1))
