"""Semantic route replay helpers matching by hash then action label."""
from ..replay import make_entry, prompt_hash, entry_to_choice
from .duel import make_runner
from .state_hash import summary2
from .lethal_input import _flip_spec


def semantic_replay(spec, route, player):
    """Match route entries by prompt hash first, then by action label."""
    spec = _flip_spec(spec, player)
    r = make_runner(spec, extended=True)
    matched, failures = [], []
    try:
        for idx, ent in enumerate(route):
            if r.win_info():
                break
            if not r.at_prompt():
                failures.append({"index": idx, "reason": "no_prompt"})
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            exact = (ent.get("pt") == p["name"]
                     and ent.get("ph") == prompt_hash(p))
            choice = None
            if exact:
                choice = entry_to_choice(ent)
            else:
                labels = [c for c in legal if c["label"] == ent["label"]]
                if labels:
                    choice = labels[0]
            if choice is None:
                failures.append({"index": idx, "prompt": p["name"],
                                 "label": ent["label"],
                                 "reason": "label_missing"})
                break
            matched.append({"index": idx, "label": choice["label"],
                            "exact_prompt": exact})
            r.respond(choice)
        win = r.win_info()
        return {
            "ok": bool(win and win["winner"] == player),
            "matched": len(matched), "route_len": len(route),
            "semantic_matches": sum(1 for m in matched
                                    if not m["exact_prompt"]),
            "divergence": failures[0] if failures else None,
            "final": summary2(r.snapshot2()) if r.at_prompt() or win else None,
            "win": win,
        }
    finally:
        r.close()


def prefix_until_label(spec, route, player):
    spec = _flip_spec(spec, player)
    r = make_runner(spec, extended=True)
    kept = []
    failed_at = None
    try:
        for idx, ent in enumerate(route):
            if not r.at_prompt() or r.win_info():
                break
            p = r.prompt()
            legal, _ = r.legal(p)
            choice = None
            if (ent.get("pt") == p["name"]
                    and ent.get("ph") == prompt_hash(p)):
                choice = entry_to_choice(ent)
            else:
                choices = [c for c in legal if c["label"] == ent["label"]]
                if choices:
                    choice = choices[0]
            if choice is None:
                failed_at = {"index": idx, "prompt": p["name"],
                             "label": ent["label"]}
                break
            r.respond(choice)
            canonical = make_entry(choice, p)
            canonical["player"] = p.get("player")
            kept.append(canonical)
        return kept, failed_at
    finally:
        r.close()
