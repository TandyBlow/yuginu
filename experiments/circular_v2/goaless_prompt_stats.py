"""Prompt statistics and blocked-result helpers for goal-less engine."""


def _blocked(work, p, snap, reason, events, stops):
    return {"status": "blocked", "prefix": work, "prompt": p, "snapshot": snap,
            "reason": reason, "events": events, "stops": stops}


def _prompt_stats(session):
    st = getattr(session, "prompt_stats", None)
    if st is None:
        st = {"prompts": 0, "raw_choices": 0, "legal_choices": 0,
              "auto_prompts": 0, "decision_prompts": 0,
              "by_prompt": {}, "decision_by_prompt": {}}
        session.prompt_stats = st
    return st


def _note_prompt(stats, prompt, raw_n=0, legal_n=0, auto=False):
    name = prompt.get("name", str(prompt.get("type")))
    stats["prompts"] += 1
    stats["by_prompt"][name] = stats["by_prompt"].get(name, 0) + 1
    stats["raw_choices"] += raw_n
    stats["legal_choices"] += legal_n
    if auto:
        stats["auto_prompts"] += 1
    else:
        stats["decision_prompts"] += 1
        stats["decision_by_prompt"][name] = stats["decision_by_prompt"].get(name, 0) + 1
