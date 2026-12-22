"""Replay a stored prefix and report CA at every prompt."""
from ..native_duel import DuelSession
from ..replay import entry_to_choice, prompt_hash
from .card_advantage import visible_ca, ca_delta, is_stable, time_rank, rank_label
from ..events import action_history


def trace_prefix(spec, prefix, mode="v2", root=None, corpus=None):
    session = DuelSession(spec, mode=mode, root=root, corpus=corpus, extended=True)
    try:
        ev = session.advance()
        initial = session.snapshot2()
        rows = []
        for i, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                raise RuntimeError(f"prefix ended before step {i}")
            p = ev["prompt"]
            if ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                raise RuntimeError(f"prompt mismatch at step {i}")
            snap = session.snapshot2()
            rows.append({
                "step": i, "prompt": p["name"], "choice": ent.get("label"),
                "stable": is_stable(p, session.chain_active),
                "chain_active": list(session.chain_active),
                "rank": time_rank(snap), "rank_name": rank_label(time_rank(snap)),
                "ca": visible_ca(snap), "delta": ca_delta(initial, snap),
            })
            session.respond(entry_to_choice(ent))
            ev = session.advance()
        final = session.snapshot2()
        fp = ev.get("prompt") if ev["kind"] == "prompt" else None
        rows.append({
            "step": len(prefix), "prompt": fp["name"] if fp else ev["kind"],
            "choice": None, "stable": is_stable(fp, session.chain_active) if fp else True,
            "chain_active": list(session.chain_active),
            "rank": time_rank(final), "rank_name": rank_label(time_rank(final)),
            "ca": visible_ca(final), "delta": ca_delta(initial, final),
        })
        return {
            "initial_ca": visible_ca(initial), "final_ca": visible_ca(final),
            "final_delta": ca_delta(initial, final), "steps": rows,
            "final_prompt": fp["name"] if fp else ev["kind"],
            "final_snapshot": final,
        }
    finally:
        session.close()


def stable_peak_vs_unstable(trace):
    stable = [r["ca"]["value"] for r in trace["steps"] if r["stable"]]
    unsettled = [r["ca"]["value"] for r in trace["steps"] if not r["stable"]]
    return {
        "stable_max": max(stable) if stable else None,
        "unstable_max": max(unsettled) if unsettled else None,
        "stable_steps": sum(1 for r in trace["steps"] if r["stable"]),
        "unstable_steps": sum(1 for r in trace["steps"] if not r["stable"]),
    }
