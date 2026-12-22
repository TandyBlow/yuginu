"""Route-level prompt/response census for decision-depth analysis."""
from ..choice_filter import p0_legal_choices, prompt_choices
from ..native_duel import DuelSession, find_root
from ..replay import entry_to_choice, prompt_hash

PROMPT_CLASSES = {
    10: "activation_or_battle", 11: "activation_or_summon", 16: "chain",
    12: "confirm", 13: "confirm", 14: "option", 15: "select_cards",
    18: "place", 19: "position", 20: "tribute", 24: "place",
    26: "select_unselect", 22: "counter", 23: "sum", 25: "sort",
    132: "rps", 140: "announce", 141: "announce", 142: "announce",
    143: "announce", 144: "announce",
}


def prompt_class(prompt):
    return PROMPT_CLASSES.get(prompt.get("type"), "other")


def census_prefix(spec, prefix, cfg, root=None, corpus=None, settle=True):
    root = root or find_root()
    session = DuelSession(spec, mode=cfg.pruning_mode, corpus=corpus, root=root,
                          extended=True, script_source=cfg.script_source,
                          strict_scripts=cfg.strict_scripts)
    self_player = int(spec.get("self_player", 0))
    out = {
        "messages": 0, "prompts": 0, "responses": 0,
        "raw_choices": 0, "legal_choices": 0,
        "auto_prompts": 0, "decision_prompts": 0,
        "by_prompt": {}, "decision_by_prompt": {},
        "by_class": {}, "decision_by_class": {},
        "activations": 0, "summons": 0, "spsummon_events": 0,
    }

    def note(prompt, raw_n, legal_n):
        name = prompt["name"]
        cls = prompt_class(prompt)
        out["prompts"] += 1
        out["raw_choices"] += raw_n
        out["legal_choices"] += legal_n
        out["by_prompt"][name] = out["by_prompt"].get(name, 0) + 1
        out["by_class"][cls] = out["by_class"].get(cls, 0) + 1
        if legal_n == 1:
            out["auto_prompts"] += 1
        else:
            out["decision_prompts"] += 1
            out["decision_by_prompt"][name] = out["decision_by_prompt"].get(name, 0) + 1
            out["decision_by_class"][cls] = out["decision_by_class"].get(cls, 0) + 1

    try:
        ev = session.advance()
        out["messages"] = len(session.messages)
        last_events = len(session.events)
        for idx, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                raise RuntimeError(f"route ended before step {idx}")
            p = ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(f"prompt mismatch at step {idx}")
            if p.get("player") == self_player:
                raw, err = prompt_choices(p)
                if err:
                    raise RuntimeError(f"unsupported prompt: {err}")
                legal, meta = p0_legal_choices(p, spec)
                note(p, meta.get("raw_choices", len(raw)), len(legal))
                if not legal:
                    raise RuntimeError("no legal response for recorded prefix")
            else:
                raw, err = prompt_choices(p)
                if err:
                    raise RuntimeError(f"unsupported prompt: {err}")
                note(p, len(raw), len(raw))
            session.respond(entry_to_choice(ent))
            ev = session.advance()
            out["responses"] = len(session.responses)
            for e in session.events[last_events:]:
                if e["kind"] == "chain_activate":
                    out["activations"] += 1
                elif e["kind"] in ("summoning", "spsummoning"):
                    out["summons"] += 1
                    if e["kind"] == "spsummoning":
                        out["spsummon_events"] += 1
            last_events = len(session.events)
        out["messages"] = len(session.messages)
        out["responses"] = len(session.responses)
        if settle and ev["kind"] == "prompt":
            p = ev["prompt"]
            if p.get("player") == self_player:
                raw, _ = prompt_choices(p)
                legal, meta = p0_legal_choices(p, spec)
                note(p, meta.get("raw_choices", len(raw) if raw else 0), len(legal))
            else:
                raw, _ = prompt_choices(p)
                if raw is not None:
                    note(p, len(raw), len(raw))
        return out
    finally:
        session.close()
