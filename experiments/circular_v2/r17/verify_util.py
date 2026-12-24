"""Differential-walk helpers comparing original and arena engines."""
from ..r16.policy import policy_greedy
from .backend import create_engine


class PolicyAdapter:
    def __init__(self, state):
        self.s = state
        self.self_player = int(state.spec.get("self_player", 0))
        self.session = state.runner.session

    @property
    def ev(self):
        return self.s.runner.ev

    @property
    def actions(self):
        return self.s.runner.actions

    @property
    def state(self):
        return self.s.runner.state

    def at_prompt(self):
        return self.s.runner.at_prompt()

    def prompt(self):
        return self.s.runner.prompt()

    def win_info(self):
        return self.s.runner.win_info()

    def legal(self, p=None):
        return self.s.runner.legal(p or self.prompt())


def state_view(state):
    return {
        "prompt": state.prompt_info(),
        "legal": [c.get("label") for c in state.legal_actions()],
        "win": state.win_info(),
        "turn": state.turn_state(),
        "digest": state.cross_digest(),
    }


def compare_views(a, b):
    for key in a:
        if a[key] != b[key]:
            return {"key": key, "left": a[key], "right": b[key]}
    return None


def diff_walk(corpus, name, spec, prefix=(), policy=None, opp_policy=None,
              stop_fn=None, max_prompts=120, mode="v2", extended=True):
    eo = create_engine(backend="original", mode=mode, extended=extended,
                       corpus=corpus)
    ea = create_engine(backend="arena", mode=mode, extended=extended,
                       corpus=corpus)
    so = eo.start(spec, prefix=prefix)
    sa = ea.start(spec, prefix=prefix)
    rec = {"name": name, "mode": mode, "steps": 0, "ok": True,
           "mismatch": None}
    try:
        initial = {"views": compare_views(state_view(so), state_view(sa))}
        evo = list(so.runner.session.events)
        eva = list(sa.runner.session.events)
        if evo != eva:
            initial["events"] = {"left": evo[:20], "right": eva[:20],
                                 "left_n": len(evo), "right_n": len(eva)}
        co = list(so.runner.session.chain_active)
        ca = list(sa.runner.session.chain_active)
        if co != ca:
            initial["chain_active"] = {"left": co, "right": ca}
        if any(v is not None for v in initial.values()):
            rec["ok"] = False
            rec["mismatch"] = {"stage": "initial", **initial}
            return rec
        for step in range(max_prompts):
            if so.win_info() or sa.win_info():
                break
            if not so.runner.at_prompt() or not sa.runner.at_prompt():
                break
            adapter = PolicyAdapter(so)
            if stop_fn is not None and stop_fn(adapter, adapter.actions):
                break
            lo = so.legal_actions()
            la = sa.legal_actions()
            lbl_o = [c.get("label") for c in lo]
            lbl_a = [c.get("label") for c in la]
            if lbl_o != lbl_a:
                rec["ok"] = False
                rec["mismatch"] = {"stage": "legal", "step": step,
                                   "left": lbl_o, "right": lbl_a}
                break
            p = so.runner.prompt()
            pol = policy or policy_greedy
            if opp_policy is not None and p.get("player") != adapter.self_player:
                pol = opp_policy
            choice = pol(adapter, p, lo)
            if choice is None and lo:
                choice = lo[0]
            if choice is None:
                rec["mismatch"] = {"stage": "no_choice", "step": step}
                rec["ok"] = False
                break
            label = choice["label"]
            ro = so.apply(label)
            ra = sa.apply(label)
            rec["steps"] = step + 1
            for key in ("status", "win", "prompt", "turn_state", "last_retry",
                        "events", "message_types"):
                if ro.get(key) != ra.get(key):
                    rec["ok"] = False
                    rec["mismatch"] = {"stage": "apply", "step": step,
                                       "label": label, "key": key,
                                       "left": ro.get(key),
                                       "right": ra.get(key)}
                    break
            if not rec["ok"]:
                break
            vo = state_view(so)
            va = state_view(sa)
            diff = compare_views(vo, va)
            if diff is not None:
                rec["ok"] = False
                rec["mismatch"] = {"stage": "post", "step": step,
                                   "label": label, **diff}
                break
        rec["final"] = {"prompt": so.prompt_info(), "win": so.win_info(),
                        "digest": so.cross_digest()}
    except Exception as exc:
        rec["ok"] = False
        rec["mismatch"] = {"stage": "exception",
                           "error": f"{type(exc).__name__}: {exc}"}
    finally:
        so.close()
        sa.close()
        eo.close()
        ea.close()
    return rec
