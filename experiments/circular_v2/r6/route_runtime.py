"""Execute semantic operations against a target opening in the real engine."""
from ..goaless_search import explore_goaless
from ..opponent import select as opp_select
from .continuation import Driver, _pref_choice
from .route_ops import match_op, pass_choice
from .route_setup import _classify_missing


def _record_optional(optional, step, prompt, raw, chosen, note):
    optional.append({"op_index": step, "prompt": prompt["name"],
                     "chosen": chosen["label"], "note": note,
                     "labels": [c["label"] for c in raw][:12]})


def migrate_one(target_name, target_spec, ops, cfg, root, corpus,
                max_steps=500):
    drv = Driver(target_spec, root, corpus, cfg=cfg)
    result = {"target": target_name, "success": False,
              "categories": [], "new_optional_prompts": [],
              "index_shifts": [], "ops_total": len(ops)}
    try:
        idx = 0
        steps = 0
        while idx < len(ops):
            steps += 1
            if steps > max_steps:
                result.update(category="semantic_mismatch", reason="max_steps")
                break
            if drv.ev["kind"] != "prompt":
                result.update(category="protocol_unsupported",
                              reason="duel_ended_before_ops_done", step=idx)
                break
            p = drv.ev["prompt"]
            raw, err = drv.raw()
            if err:
                result.update(category="protocol_unsupported",
                              error=err, step=idx, prompt=p["name"])
                break
            if p.get("player") != drv.self_player:
                ch = opp_select(p, raw, drv.session, target_spec)
                if ch is None:
                    ch = _pref_choice(raw) or (raw[0] if raw else None)
                if ch is None:
                    result.update(category="protocol_unsupported",
                                  reason="opponent_no_choice", step=idx)
                    break
                drv.respond(ch, "migrate_opp")
                continue
            op = ops[idx]
            ch, how = match_op(op, raw, p["name"])
            if ch is not None:
                if ch["label"] != op["label"]:
                    result["index_shifts"].append({
                        "op_index": idx, "expected": op["label"],
                        "chosen": ch["label"], "how": how})
                drv.respond(ch, "migrate")
                idx += 1
                continue
            pc = pass_choice(raw)
            only_pass = pc is not None and all(c["label"] == pc["label"]
                                                for c in raw)
            if pc is not None and p["name"] in (
                    "SELECT_CHAIN", "SELECT_EFFECTYN", "SELECT_YESNO",
                    "SELECT_UNSELECT_CARD") and (
                    only_pass or op["kind"] not in ("chain", "effectyn")):
                _record_optional(result["new_optional_prompts"], idx, p, raw,
                                 pc, "new_optional")
                drv.respond(pc, "new_optional")
                continue
            category = _classify_missing(op, p, raw, target_spec)
            result.update(category=category, step=idx, failed_op=op,
                          actual_prompt=p["name"],
                          available=[c["label"] for c in raw][:20])
            break
        else:
            result["success"] = True
        if result["success"]:
            result["category"] = "legal_migration_success"
            result["steps_executed"] = idx
            result["ops_executed"] = idx
            result["entries"] = list(drv.entries)
            result["prefix_len"] = len(drv.entries)
            snap = drv.session.snapshot2()
            result["final_prompt"] = (drv.ev.get("prompt") or {}).get("name") \
                if drv.ev["kind"] == "prompt" else drv.ev["kind"]
            result["final_state_summary"] = {
                "mzone": [(x["code"], x.get("sequence"))
                          for x in snap["zones"]["0"]["mzone"]],
                "szone": [x["code"] for x in snap["zones"]["0"]["szone"]],
                "grave": [x["code"] for x in snap["zones"]["0"]["grave"]],
            }
            result["core_errors"] = list(drv.session.core.errors)
        else:
            result["categories"] = [result["category"]]
            result["steps_executed"] = idx
        result["trace"] = [dict(x) for x in drv.trace]
        return result
    finally:
        drv.close()


def _incremental(spec, prefix, cfg, root, corpus, nodes=6, timeout=6.0):
    res = explore_goaless(
        spec, mode=cfg.pruning_mode, max_nodes=nodes, timeout=timeout,
        max_depth=cfg.max_depth, root=root, corpus=corpus,
        collect_snapshots=False, measure_memory=False,
        dedup_states=cfg.effective_dedup(),
        symmetry_prune=cfg.symmetry_prune(), start_prefix=prefix,
        script_source=cfg.script_source, strict_scripts=cfg.strict_scripts,
        allow_missing_scripts=cfg.allow_missing_scripts, collect_features=True)
    terms = res.get("terminals", ())
    return {"nodes": res["stats"].get("nodes_explored"),
            "terminals": len(terms),
            "elapsed_sec": res["stats"].get("elapsed_sec"),
            "budget": res["stats"].get("budget")}
