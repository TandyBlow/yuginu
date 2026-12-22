"""Shared scripted-duel plumbing for real-engine interference cases."""
from .scripted import run_scripted


class Script:
    def __init__(self, handler, state=None):
        self.handler = handler
        self.state = state if state is not None else {"acted": False}

    def __call__(self, p, raw, session, step, snap):
        before = self.state.get("acted")
        ch = self.handler(p, raw, session, step, snap, self.state)
        if self.state.get("acted") and not before:
            self.state["act_step"] = step
        return ch


def run_target(spec, script, max_steps=50, stop_fn=None):
    if stop_fn is None:
        stop_fn = lambda rec, s, snap: (
            rec.get("stable") and rec.get("prompt") == "SELECT_IDLECMD"
            and "act_step" in script.state and rec["step"] > script.state["act_step"])
    res = run_scripted(spec, script, mode="lua", max_steps=max_steps,
                       stop_fn=stop_fn)
    stable = [s for s in res["steps"] if s.get("stable")]
    target = stable[-1] if stable else None
    return {
        "initial_ca": res["initial_ca"]["value"],
        "target_ca": target["ca"]["value"] if target else res["final_ca"]["value"],
        "target_ca_detail": target["ca"] if target else res["final_ca"],
        "final_ca": res["final_ca"]["value"],
        "target_step": target["step"] if target else None,
        "steps": len(res["steps"]),
        "target_lp": target.get("lp") if target else None,
        "lp": list(res["final_snapshot"].get("lp", ())),
    }
