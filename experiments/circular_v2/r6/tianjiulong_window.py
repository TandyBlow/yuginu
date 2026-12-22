"""Activate 天救龙 at a chosen window and replan after its resolution."""
from ..goaless_search import explore_goaless
from .continuation import _pref_choice
from .core import r6_cfg
from .fulfillment_common import state_summary
from .tianjiulong_extra import TJ
from .tianjiulong_replay import _choose_reveal, _label_code, replay_to_window


def activate_at_window(baseline, stop_idx, k, root, corpus, replan_nodes=50):
    spec, prefix = baseline["spec"], baseline["prefix"]
    drv, _, info = replay_to_window(prefix, spec, stop_idx, root, corpus)
    rec = {"window_step": stop_idx, "reveal_count": k,
           "replay": info}
    try:
        if not info.get("ok"):
            return rec
        raw, _ = drv.raw()
        pre = drv.session.snapshot2()
        rec["pre_state"] = state_summary(pre)
        rec["pre_prompt"] = drv.ev["prompt"]["name"]
        rec["active_choices_at_window"] = [c["label"] for c in raw]
        tj_choice = next(c for c in raw if f"c{TJ}" in c["label"])
        drv.respond(tj_choice, "activate_tj")
        selected, reveal_prompts = [], []
        send_avail, send_chosen = [], None
        destroy_avail, destroy_chosen = [], None
        for _ in range(140):
            if drv.ev["kind"] != "prompt":
                break
            p = drv.ev["prompt"]
            raw, err = drv.raw()
            if err:
                rec["error"] = err
                break
            labs = [c["label"] for c in raw]
            if p.get("player") == drv.opponent and p["name"] == "SELECT_UNSELECT_CARD":
                reveal_prompts.append(labs[:6])
                ch, code = _choose_reveal(raw, selected, k)
                drv.respond(ch, "tj_reveal")
                continue
            if p.get("player") == drv.opponent and p["name"] == "SELECT_CARD":
                codes = [_label_code(x) for x in labs]
                if any("@" in x and ":64:" in x for x in labs):
                    send_avail, send_chosen = codes, codes[0]
                else:
                    destroy_avail, destroy_chosen = codes, codes[0]
                drv.respond(raw[0], "tj_select")
                continue
            if p.get("player") == drv.self_player and p["name"] == "SELECT_IDLECMD":
                if not drv.session.chain_active:
                    break
            if p.get("player") == drv.self_player:
                if p["name"] == "SELECT_CHAIN":
                    drv.respond(_pref_choice(raw) or raw[0], "decline_chain")
                    continue
                drv.respond(raw[0], "resolve")
                continue
            drv.respond(_pref_choice(raw) or raw[0], "opp_settle")
        post = drv.session.snapshot2()
        rec.update({
            "reveal_prompts_seen": len(reveal_prompts),
            "revealed_codes": selected,
            "send_extra_available": send_avail,
            "send_extra_chosen": send_chosen,
            "destroy_targets_available": destroy_avail,
            "destroy_target_chosen": destroy_chosen,
            "post_state": state_summary(post),
            "restrictions_after": post.get("restrictions"),
            "entries_len": len(drv.entries),
            "core_errors": list(drv.session.core.errors),
        })
        rec["checks"] = {
            "tj_specials_itself": any(
                e["code"] == TJ for e in post["zones"]["1"]["mzone"]),
            "send_extra_if_reveal_ge_3": (k < 3) or (send_chosen is not None),
            "destroy_if_reveal_eq_5": (k != 5) or (destroy_chosen is not None),
        }
        entries = list(drv.entries)
        drv.close()
        cfg = r6_cfg(node_budget=replan_nodes, time_budget=15.0)
        res = explore_goaless(
            spec, mode=cfg.pruning_mode, max_nodes=replan_nodes,
            timeout=15.0, max_depth=cfg.max_depth, root=root, corpus=corpus,
            collect_snapshots=True, measure_memory=False,
            dedup_states=cfg.effective_dedup(),
            symmetry_prune=cfg.symmetry_prune(), start_prefix=entries,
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
        rec["replan"] = {
            "nodes": res.get("stats", {}).get("nodes_explored"),
            "terminals": len(terms),
            "budget": res.get("stats", {}).get("budget"),
            "elapsed_sec": res.get("stats", {}).get("elapsed_sec"),
            "best_state": best_state,
            "best_termination": (best or {}).get("termination"),
            "best_prefix_len": (best or {}).get("prefix_len"),
            "best_prefix_sha256": (best or {}).get("prefix_sha256"),
        }
        return rec
    finally:
        try:
            drv.close()
        except Exception:
            pass
