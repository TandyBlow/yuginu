"""Counterexample-driven schema repair loop (generic unmodeled-requirement rule)."""
from experiments.circular_v2.r251 import cards as C

from . import backward as B
from . import engine_exec as EE
from . import executor as EX
from . import paths as P
from . import schema as S
from . import world as W


def _probe_specs(deck):
    """Build probes generically from schemas with unmodeled requirements."""
    out = []
    main = sorted(set(deck.get("main") or ()))
    for cid in main:
        for schema in S.card_schemas(cid):
            if not schema or not schema.get("self_special"):
                continue
            if not (set(schema["source_zones"]) & {"HAND", "GRAVE"}):
                continue
            unm = [u for g in schema["reqs"] for c in g
                   for u in ((c.get("filter") or {}).get("unmodeled") or ())]
            if unm and "GetSequence" not in unm:
                step = {"op": "activate", "card": cid,
                        "effect": schema["effect"],
                        "source_zone": "HAND", "costs": []}
                out.append({"name": f"unmodeled_{cid}_{schema['effect']}",
                            "step": step, "hand": [cid], "field": [36521307],
                            "unmodeled": unm})
                break
    return out


def _valid_probes(deck):
    out = []
    for cid, step in (
        (36521307, {"op": "activate", "card": 36521307, "effect": "e1",
                    "source_zone": "HAND",
                    "costs": [{"cid": 16360142, "zone": "DECK"}]}),
        (27182739, {"op": "activate", "card": 27182739, "effect": "e1",
                    "source_zone": "HAND", "costs": []}),
    ):
        out.append({"name": f"valid_{cid}", "step": step, "hand": [cid],
                    "field": [], "unmodeled": []})
    return out


def _check_probe(deck, probe, allow_unmodeled):
    step = dict(probe["step"])
    if allow_unmodeled:
        step["allow_unmodeled"] = True
    world = W.World(deck, hand=probe["hand"], field=probe["field"])
    nw, err = EX.run_step(world, step)
    return {"abstract_ok": nw is not None, "abstract_error": err}


def run_repair(deck):
    probes = _probe_specs(deck) + _valid_probes(deck)
    rows = []
    for p in probes:
        before = _check_probe(deck, p, True)
        after = _check_probe(deck, p, False)
        plan = {"steps": [p["step"]], "hand_req": {p["hand"][0]: 1}}
        eng = EE.replay_plan(deck, plan, hand=p["hand"], field=p["field"],
                             opp_hand=[89631139] * 5, max_prompts=12)
        engine_ok = bool(eng.get("ok"))
        rows.append({
            "name": p["name"], "unmodeled": p["unmodeled"],
            "engine_ok": engine_ok,
            "engine_mismatch": (eng.get("mismatch") or {}).get("reason"),
            "before_abstract_ok": before["abstract_ok"],
            "before_error": before["abstract_error"],
            "after_abstract_ok": after["abstract_ok"],
            "after_error": after["abstract_error"],
            "before_agrees": before["abstract_ok"] == engine_ok,
            "after_agrees": after["abstract_ok"] == engine_ok,
        })
    rejected = [r for r in rows if not r["engine_ok"]]
    repaired = [r for r in rows if not r["before_agrees"] and r["after_agrees"]]
    return {
        "schema": "r252_repair_v1",
        "candidates": len(rows),
        "engine_rejected": len(rejected),
        "rejected_names": [r["name"] for r in rejected],
        "rejection_reasons": sorted({r["engine_mismatch"] for r in rejected}),
        "new_constraint": (
            "requirement filters with unmodeled predicates other than GetSequence "
            "are not assumed satisfiable; candidate schemas are rejected unless "
            "the predicate is modeled"),
        "constraint_scope": "generic (all cards/schemas), no card blacklist",
        "repaired_candidates": len(repaired),
        "before_agreement_rate": round(
            sum(r["before_agrees"] for r in rows) / max(1, len(rows)), 4),
        "after_agreement_rate": round(
            sum(r["after_agrees"] for r in rows) / max(1, len(rows)), 4),
        "rows": rows,
    }


if __name__ == "__main__":
    import json

    from .runner_util import load_deck, save_json

    res = run_repair(load_deck())
    save_json("results_repair.json", res)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:1500])
