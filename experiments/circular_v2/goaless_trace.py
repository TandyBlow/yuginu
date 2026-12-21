"""Per-step resource trajectory for a representative goal-less route."""
from script_model.engine.corpus import Corpus
from .native_duel import DuelSession, find_root
from .replay import entry_to_choice, prompt_hash
from .card_data import FILLERS
from .resource_model import CardMeta, realized_features
from .choice_filter import prompt_choices

TRACE_KEYS = ("hand_count", "field_monsters", "field_links", "szone_count",
              "grave_count", "removed_count", "extra_count", "overlay_material_count",
              "normal_summon_available", "lp", "restriction_count", "activation_count",
              "opponent_hand_lost", "opponent_field_lost", "negated_effects",
              "distinct_cards_accessed", "distinct_cards_moved", "draw_count",
              "search_count", "mill_count", "revive_count", "hand_summon_count",
              "extra_summon_count", "cost_move_count", "effect_move_count",
              "overlay_attach_count", "overlay_detach_count")


def _zones(snap):
    z = snap["zones"]["0"]
    out = {}
    order = ("hand", "mzone", "szone", "grave", "removed", "extra")
    for name in order:
        for c in z[name]:
            if c["code"] not in FILLERS:
                out[c["code"]] = name
        if name == "mzone":
            for c in z[name]:
                for o in c["overlays"]:
                    if o["code"] not in FILLERS:
                        out[o["code"]] = "overlay"
    for c in snap["deck_order"][0]:
        if c["code"] not in FILLERS:
            out[c["code"]] = "deck"
    return out


def _zone_moves(before, after):
    b, a = _zones(before), _zones(after)
    out = []
    for code, zone in a.items():
        bz = b.get(code)
        if bz != zone:
            out.append({"code": code, "from": bz, "to": zone})
    return out


def _event_kinds(session, start):
    return [e["kind"] for e in session.events[start:]]


def resource_trace(spec, prefix, root=None, corpus=None, mode="v2"):
    root = root or find_root()
    owns = corpus is None
    corpus = corpus or Corpus(root=root)
    meta = CardMeta(str(corpus.cdb))
    session = DuelSession(spec, mode=mode, corpus=corpus, root=root, extended=True)
    try:
        ev = session.advance()
        initial = session.snapshot2()
        before = initial
        init_feats = realized_features(initial, initial, [], meta)
        prev_feats = init_feats
        steps = []
        ev_mark = 0
        for idx, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                raise RuntimeError(f"route ended before step {idx}")
            p = ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(f"prompt mismatch at step {idx}")
            ev_mark = len(session.events)
            session.respond(entry_to_choice(ent))
            ev = session.advance()
            after = session.snapshot2()
            fa = realized_features(initial, after, list(session.events), meta)
            delta = {k: fa[k] - prev_feats[k] for k in TRACE_KEYS
                     if fa[k] != prev_feats[k]}
            steps.append({
                "step": idx + 1, "prompt": p["name"], "player": p.get("player"),
                "choice": ent.get("label"), "delta": delta,
                "zone_moves": _zone_moves(before, after),
                "events": _event_kinds(session, ev_mark),
            })
            before = after
            prev_feats = fa
        final_features = realized_features(initial, before, list(session.events), meta)
        out_prompt = ev["prompt"]["name"] if ev["kind"] == "prompt" else None
        legal = None
        if ev["kind"] == "prompt" and ev["prompt"].get("player") == 0:
            raw, err = prompt_choices(ev["prompt"])
            if err is None:
                legal = [c["label"] for c in raw]
        return {
            "steps": steps,
            "initial": {k: init_feats[k] for k in TRACE_KEYS},
            "final_features": {k: final_features[k] for k in TRACE_KEYS},
            "final_prompt": out_prompt,
            "final_engine_choices": legal,
            "events_count": len(session.events),
        }
    finally:
        session.close()
        meta.close()
        if owns:
            corpus.close()


def replay_to_snapshot2(spec, prefix, root=None, corpus=None, mode="v2"):
    root = root or find_root()
    owns = corpus is None
    corpus = corpus or Corpus(root=root)
    session = DuelSession(spec, mode=mode, corpus=corpus, root=root, extended=True)
    try:
        ev = session.advance()
        for idx, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                raise RuntimeError(f"route ended before step {idx}")
            p = ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(f"prompt mismatch at step {idx}")
            session.respond(entry_to_choice(ent))
            ev = session.advance()
        return {"snapshot": session.snapshot2(), "events": list(session.events),
                "prompt": ev.get("prompt")}
    finally:
        session.close()
        if owns:
            corpus.close()
