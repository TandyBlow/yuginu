"""Chinese-readable traces for real-deck routes."""
from pathlib import Path
import sqlite3

from ..native_duel import DuelSession
from ..replay import entry_to_choice, prompt_hash
from ..choice_filter import prompt_choices
from ..goaless_options import resolve_spec
from ..resource_model import CardMeta, realized_features
from .windows import strip_snap
from .route_text_desc import describe_label, _loc_name, _moves, _event_text, _zone_map

DELTA_KEYS = ("activation_count", "hand_count", "field_monsters", "szone_count",
              "grave_count", "removed_count", "overlay_material_count",
              "draw_count", "search_count", "extra_summon_count", "revive_count",
              "lp", "normal_summon_available", "opponent_activation_count")


class NameBook:
    def __init__(self, cdb):
        self.db = sqlite3.connect(f"file:{cdb}?mode=ro", uri=True)
        self.cache = {}

    def name(self, code):
        if code not in self.cache:
            row = self.db.execute("select name from texts where id=?",
                                  (code,)).fetchone()
            self.cache[code] = row[0] if row else str(code)
        return self.cache[code]

    def close(self):
        self.db.close()


class _DictNames:
    def __init__(self, names):
        self.names = names

    def name(self, code):
        return self.names.get(code, str(code))


def trace_route(spec, prefix, root, corpus=None, mode="lua", names=None):
    owns = names is None
    if names is None:
        names = NameBook(str(Path(root) / "cards.cdb"))
    elif isinstance(names, dict):
        names = _DictNames(names)
    meta = CardMeta(str(Path(root) / "cards.cdb"))
    ws = resolve_spec(spec, "optimized", {"unselect": True, "position": False,
                                          "place": False})
    session = DuelSession(ws, mode=mode, corpus=corpus, root=root, extended=True,
                          script_source="lua", strict_scripts=False)
    try:
        ev = session.advance()
        before = session.snapshot2()
        before_map = _zone_map(before)
        initial = before
        prev_feats = realized_features(initial, before, [], meta)
        ev_mark, steps = 0, []
        for idx, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                break
            p = ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(f"trace mismatch at {idx}")
            ev_mark = len(session.events)
            session.respond(entry_to_choice(ent))
            ev = session.advance()
            after = session.snapshot2()
            after_map = _zone_map(after)
            feats = realized_features(initial, after, list(session.events), meta)
            delta = {k: feats[k] - prev_feats[k] for k in DELTA_KEYS
                     if feats[k] != prev_feats[k]}
            events = [t for t in (_event_text(e, names)
                                  for e in session.events[ev_mark:]) if t]
            steps.append({
                "step": idx + 1, "prompt": p["name"], "player": p.get("player"),
                "label": ent.get("label"),
                "text": describe_label(ent.get("label"), names),
                "events": events,
                "moves": _moves(before_map, after_map, names),
                "delta": delta,
            })
            before, before_map, prev_feats = after, after_map, feats
        final_feats = realized_features(initial, before, list(session.events), meta)
        final_choices = []
        if ev["kind"] == "prompt" and ev["prompt"].get("player") == 0:
            raw, err = prompt_choices(ev["prompt"])
            if raw and not err:
                final_choices = [c["label"] for c in raw]
        return {"steps": steps, "events_count": len(session.events),
                "final_features": {k: final_feats[k] for k in DELTA_KEYS},
                "final_prompt": (ev.get("prompt") or {}).get("name"),
                "final_player": (ev.get("prompt") or {}).get("player"),
                "final_choices": final_choices,
                "initial_snapshot": strip_snap(initial)}
    finally:
        session.close()
        meta.close()
        if owns:
            names.close()


def render_lines(trace, names=None, max_steps=None):
    lines = []
    for s in trace["steps"][:max_steps]:
        who = "我方" if s.get("player") == 0 else "对方"
        lines.append(f"{s['step']:>3}. [{who}] {s['prompt']} → {s['text']}")
        if s["events"]:
            lines.append("     事件: " + "；".join(s["events"][:6]))
        if s["moves"]:
            mv = [f"{m['name']} {_loc_name(m['from'])}→{_loc_name(m['to'])}"
                  for m in s["moves"][:6] if m["from"] or m["to"]]
            if mv:
                lines.append("     区域: " + "；".join(mv))
        if s["delta"]:
            lines.append("     资源: " + ", ".join(
                f"{k}{'+' if v >= 0 else ''}{v}" for k, v in s["delta"].items()))
    return lines
