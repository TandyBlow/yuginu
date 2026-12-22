"""Build R5 transfer cases and extract semantic route operations."""
from ..r4.search import run_search
from ..r5 import defaults, exp_interference, openings, specs
from .continuation import Driver
from .route_ops import op_from_step


def build_transfer_setup(deck_name, root, corpus):
    decks = specs.load_all(root)
    deck = decks[deck_name]
    opp = decks["耀圣.ydk"]
    sample = openings.sample_openings(deck["main"], 2, seed=424242)
    sp_list = [specs.hand_spec(deck, r["hand"], seed=31000 + i,
                               opp_deck=opp, opp_seed=41000 + i)
               for i, r in enumerate(sample)]
    base = run_search(sp_list[0], defaults.make_cfg(node_budget=60,
                                                    time_budget=15.0),
                      root=root, corpus=corpus)["result"]
    src_terms = exp_interference.select_routes(base["terminals"], 2)
    src_prefixes = [t["prefix"] for t in src_terms]
    extra = openings.sample_openings(deck["main"], 4, seed=55555)
    targets = [(f"t{j}", specs.hand_spec(deck, r["hand"], seed=52000 + j,
                                         opp_deck=opp, opp_seed=62000 + j))
               for j, r in enumerate(extra)]
    same_targets = [(f"s{j}", specs.hand_spec(deck, sp_list[0]["hand"],
                                              seed=53000 + j, opp_deck=opp,
                                              opp_seed=63000 + j))
                    for j in range(4)]
    return {"deck_name": deck_name, "cfg": defaults.make_cfg(
        node_budget=8, time_budget=6.0), "source_spec": sp_list[0],
        "source_prefixes": src_prefixes, "targets": targets,
        "same_targets": same_targets}


def extract_ops(spec, prefix, cfg, root, corpus):
    drv = Driver(spec, root, corpus, cfg=cfg)
    try:
        rr = drv.replay_prefix(prefix)
        if not rr.get("ok"):
            return None, {"ok": False, "replay": rr}
        ops = []
        for idx, tr in enumerate(drv.trace):
            if tr["player"] != drv.self_player:
                continue
            op = op_from_step(tr["prompt"], tr["label"], tr["player"], idx)
            if op is not None:
                ops.append(op)
        return ops, {"ok": True, "annotated_steps": len(drv.trace),
                     "ops": len(ops)}
    finally:
        drv.close()


def _zone_codes(spec):
    out = {"hand": set(spec.get("hand", ())),
           "deck": set(spec.get("deck", ())),
           "extra": set(spec.get("extra", ()))}
    for key in ("mzone", "szone", "grave", "fzone"):
        out[key] = {e["code"] if isinstance(e, dict) else e
                    for e in spec.get(key, ())}
    return out


def _classify_missing(op, prompt, raw, spec):
    codes = op.get("codes") or []
    zc = _zone_codes(spec)
    if op["kind"] == "select" and op.get("meta"):
        locs = {m.get("loc") for m in op["meta"]}
        if "1" in locs and codes:
            if any(c in zc["hand"] for c in codes):
                return "target_already_in_hand"
            if not any(c in zc["deck"] for c in codes):
                return "deck_missing_object"
    if op["kind"] == "idle" and codes:
        c = codes[0]
        if c in zc["hand"] or c in zc["mzone"] or c in zc["szone"]:
            return "precondition_unmet"
        if c in zc["deck"] or c in zc["extra"] or c in zc["grave"]:
            return "precondition_unmet"
        return "deck_missing_object"
    if op["kind"] == "chain" and codes:
        c = codes[0]
        if not any(c in zc[k] for k in ("hand", "deck", "extra", "mzone",
                                        "szone", "grave")):
            return "deck_missing_object"
        return "precondition_unmet"
    if prompt["name"] == op["pt"]:
        return "semantic_mismatch"
    return "precondition_unmet"
