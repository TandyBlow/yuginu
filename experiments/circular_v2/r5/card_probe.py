"""Engine smoke checks and per-card script probes for R5 decks."""
from ..choice_filter import prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from .specs import opening_spec

ACTION_PREFIXES = ("activate", "spsummon", "summon", "mset", "sset")


def code_str(label):
    for part in label.split(":"):
        if part.startswith("c") and part[1:].isdigit():
            return int(part[1:])
    return None


def engine_smoke(deck, root, seed=7):
    spec = opening_spec(deck, seed, opp_deck=None, name="audit_smoke")
    ws = resolve_spec(spec, "optimized", {"unselect": True, "position": False,
                                          "place": False})
    session = DuelSession(ws, mode="optimized", root=root, extended=True,
                          script_source="lua", strict_scripts=False)
    try:
        ev = session.advance()
        prompt = ev.get("prompt") if ev["kind"] == "prompt" else None
        raw, err = prompt_choices(prompt) if prompt else (None, None)
        non_inline = [r["path"] for r in session.script_records
                      if r["source"] != "inline"]
        return {
            "status": ev["kind"], "prompt": (prompt or {}).get("name"),
            "raw_choices": len(raw) if raw is not None else None,
            "error": err, "scripts_loaded": len(non_inline),
            "loaded_paths": non_inline[:40],
            "missing_inline": [r["path"] for r in session.script_records
                               if r["source"] == "lua_missing"],
            "core_errors": list(session.core.errors),
            "fallback_scripts": sorted(session.fallback_scripts),
        }
    finally:
        session.close()


def probe_card(code, deck_main, root, steps=5):
    deck = [c for c in deck_main]
    if code in deck:
        deck.remove(code)
    spec = {
        "name": f"probe_{code}", "seed": 7, "hand": [code], "deck": deck,
        "extra": [], "opp_hand": [], "opp_mzone": [], "opp_szone": [],
        "opp_deck": [], "opp_policy": {"mode": "passive"}, "forbidden": set(),
        "turn_limit": 1, "self_player": 0, "first_player": 0, "rules": {},
    }
    ws = resolve_spec(spec, "optimized", {"unselect": True, "position": False,
                                          "place": False})
    session = None
    try:
        session = DuelSession(ws, mode="optimized", root=root, extended=True,
                              script_source="lua", strict_scripts=False)
        ev = session.advance()
        p = ev.get("prompt") if ev["kind"] == "prompt" else None
        raw, err = prompt_choices(p) if p else (None, None)
        if err:
            return {"code": code, "status": "unsupported_prompt", "error": err}
        labels = [c["label"] for c in raw] if raw else []
        action = next((c for c in raw if code_str(c["label"]) == code and
                       c["label"].split(":", 1)[0] in ACTION_PREFIXES), None)
        if action is None:
            return {"code": code, "status": "no_self_action_at_root",
                    "root_choices": labels[:12]}
        session.respond(action)
        ev = session.advance()
        for _ in range(steps):
            if ev["kind"] != "prompt":
                break
            p = ev["prompt"]
            raw, err = prompt_choices(p)
            if err or not raw:
                break
            if p.get("player") != 0:
                choice = next((c for c in raw
                               if c["label"].startswith(("no_chain", "no:", "cancel"))),
                              raw[0])
            else:
                choice = raw[0]
            session.respond(choice)
            ev = session.advance()
        loaded = any(r["path"] == f"script/c{code}.lua"
                     for r in session.script_records)
        return {"code": code, "status": "ok", "activated_label": action["label"],
                "steps": steps, "script_loaded": loaded,
                "core_errors": list(session.core.errors)}
    except Exception as exc:
        return {"code": code, "status": "exception",
                "error": f"{type(exc).__name__}: {exc}"}
    finally:
        if session is not None:
            session.close()


def probe_cards(codes, main_a, main_b, root):
    out = {}
    for code in sorted(codes):
        deck_main = main_a if code in main_a else main_b
        out[str(code)] = probe_card(code, deck_main, root)
    return out
