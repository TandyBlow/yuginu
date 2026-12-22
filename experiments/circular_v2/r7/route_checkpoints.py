"""Build search-facing route decision checkpoints by replaying the route."""
from ..choice_filter import p0_legal_choices
from ..goaless_options import resolve_spec
from ..r4.orders import make_order_fn
from ..state_key import (digest_key, state_key, board_key, rng_count,
                         tail_ctx)
from .core import ELF_CAND, load_replay, lucina_spec, root_path
from .route_engine import RecordDriver
from .route_replay import _execute_step
from .route_steps import RouteStepError, StepExecutor


def _compact_snapshot(snap, self_player):
    z = snap["zones"]
    sp = str(self_player)
    return {
        "field": [(x["code"], x["sequence"], x["position"])
                  for x in z[sp]["mzone"]],
        "szone": [(x["code"], x["sequence"], x["position"])
                  for x in z[sp]["szone"]],
        "hand": [x["code"] for x in z[sp]["hand"]],
        "grave": [x["code"] for x in z[sp]["grave"]],
        "normal": list(snap["normal_summon_activity"]),
        "chain": [c["code"] for c in snap["chain"]],
    }


def _prune_reason(prompt, choice, raw, legal, meta, work_spec):
    if meta.get("blocked"):
        return "blocked:" + str(meta["blocked"].get("reason"))
    labels = [c["label"] for c in legal]
    if choice["label"] in labels:
        return None
    label = choice["label"]
    pref = label.split(":", 1)[0]
    if pref == "shuffle_hand":
        return "shuffle_pruned"
    if pref.startswith("attack") or label in ("to_bp", "to_m2"):
        return "battle_pruned"
    if prompt["type"] == 19 and pref == "position":
        return "symmetry_position"
    if prompt["type"] in (18, 24) and pref == "place":
        return "symmetry_place"
    forbidden = work_spec.get("forbidden", set())
    if any(r.get("player") == int(work_spec.get("self_player", 0))
           and r.get("code") in forbidden for r in choice.get("cards", ())):
        return "filler_filtered"
    if work_spec.get("blocked_actions"):
        return "action_blocked"
    return "filtered_other"


def collect_route_checkpoints(spec=None, cfg=None, root=None, corpus=None,
                              deck_name=ELF_CAND, order_fn=None, replay=None):
    from .core import route_cfg
    root = root or root_path()
    cfg = cfg or route_cfg()
    spec = spec or lucina_spec(deck_name, root)
    replay = replay or load_replay()
    own = corpus is None
    if corpus is None:
        from ..r6.card_overlay import make_overlay_corpus
        corpus = make_overlay_corpus(root=root)
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    order_fn = order_fn or make_order_fn(cfg.action_order, cfg.seed)
    self_player = int(spec.get("self_player", 0))
    checkpoints = []
    driver_ref = {"drv": None}

    def hook(drv, p, raw, choice, snap2, events, chain_active):
        raw = raw or []
        if p.get("player") != self_player:
            return
        if len(raw) <= 1:
            return
        legal, meta = p0_legal_choices(p, work_spec)
        if legal is None:
            legal = []
        ordered = order_fn(list(legal)) if legal else []
        ordered_labels = [c["label"] for c in ordered]
        labels = [c["label"] for c in legal]
        raw_labels = [c["label"] for c in raw]
        present_raw = choice["label"] in raw_labels
        present_filtered = choice["label"] in labels
        rank = (ordered_labels.index(choice["label"]) + 1
                if choice["label"] in ordered_labels else None)
        cp = {
            "id": len(checkpoints),
            "engine_record_index": len(drv.records),
            "semantic_step": drv.semantic_step,
            "semantic_kind": drv.semantic_kind,
            "prompt": p["name"], "prompt_type": p["type"],
            "raw_count": len(raw), "filtered_count": len(legal),
            "raw_labels": raw_labels,
            "filtered_labels": labels,
            "ordered_labels": ordered_labels,
            "chosen_label": choice["label"],
            "present_raw": present_raw,
            "present_filtered": present_filtered,
            "rank_ordered": rank,
            "pruned_reason": _prune_reason(p, choice, raw, legal, meta,
                                           work_spec),
            "prefix_len_before": len(drv.entries),
            "state_hash": None,
            "board_hash": None,
            "snapshot": _compact_snapshot(snap2, self_player),
            "levels": drv.levels(),
        }
        if len(ordered) > 1:
            rng = rng_count(events)
            cp["state_hash"] = digest_key(state_key(
                snap2, p, ordered, events, chain_active, rng,
                cfg.pruning_mode, tail=tail_ctx(drv.entries)))
            cp["board_hash"] = digest_key(board_key(
                snap2, events, chain_active, rng, cfg.pruning_mode))
        checkpoints.append(cp)

    drv = RecordDriver(work_spec, root, corpus, cfg=cfg,
                       script_source=cfg.script_source, prompt_hook=hook)
    driver_ref["drv"] = drv
    ex = StepExecutor(drv)
    failures = []
    try:
        for idx, step in enumerate(replay["steps"]):
            ex.step_index = idx
            try:
                _execute_step(ex, step, load_cards_safe(root))
                if drv.ev["kind"] == "prompt":
                    drv.settle_auto()
            except RouteStepError as exc:
                failures.append({"step": idx, "category": exc.category,
                                 "message": str(exc)})
                break
        return {
            "schema": "r7_route_checkpoints_v1",
            "config": cfg.as_dict(),
            "pruning_mode": cfg.pruning_mode,
            "action_order": cfg.action_order, "seed": cfg.seed,
            "checkpoints": checkpoints,
            "failures": failures,
            "prompt_records": len(drv.records),
            "decision_checkpoints": sum(
                1 for c in checkpoints if c["state_hash"] is not None),
        }
    finally:
        drv.close()
        if own:
            corpus.close()


_CARDS_CACHE = {}


def load_cards_safe(root):
    from .core import load_cards
    key = str(root)
    if key not in _CARDS_CACHE:
        _CARDS_CACHE[key] = load_cards(root)
    return _CARDS_CACHE[key]


if __name__ == "__main__":
    import json
    out = collect_route_checkpoints()
    print(json.dumps({'checkpoints': len(out['checkpoints']),
                      'decision_checkpoints': out['decision_checkpoints'],
                      'failures': out['failures']}, ensure_ascii=False))
    for cp in out["checkpoints"]:
        print(cp["id"], cp["semantic_step"], cp["semantic_kind"],
              cp["prompt"], "raw", cp["raw_count"], "filtered",
              cp["filtered_count"], "rank", cp["rank_ordered"],
              "pruned", cp["pruned_reason"], "hash",
              (cp["state_hash"] or "-")[:8], "chosen", cp["chosen_label"])
