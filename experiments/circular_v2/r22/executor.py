"""Execute composed ops on the real engine with decline/auto handling."""
import time
from .executor_util import (DECLINE_LABELS, _decline_choice, _finish_battle_step, _flatten_ops, _labels, _match_choice, _optimistic_battle_cap)

from ..r16.policy import policy_decline
from ..r16.search_core import _do
from ..r16 import verify_route as VR
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from .. import attack_rules as AR
from . import state_view as SV



def execute_plan(spec, root, plan_or_ops, viewer=1, finish=False, goal=None,
                 corpus=None, max_steps=700, time_limit=4.0,
                 return_route=True, finish_target="lethal",
                 attack_profile=None):
    t0 = time.perf_counter()
    corpus = corpus or shared_corpus_instance()
    pending = _flatten_ops(plan_or_ops)
    total_ops = len(pending)
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    executed = []
    skipped_ops = []
    failure = None
    status = "start"
    attacked = 0
    win = False
    try:
        while True:
            if len(executed) >= max_steps:
                failure = {"type": "step_limit"}; status = "step_limit"; break
            if time.perf_counter() - t0 > time_limit:
                failure = {"type": "time_limit"}; status = "time_limit"; break
            if r.win_info():
                win = True; status = "win"; break
            if r.ev.get("kind") != "prompt":
                status = "no_prompt"; break
            p = r.prompt()
            legal, mm = r.legal(p)
            if mm.get("blocked") or not legal:
                failure = {"type": "no_legal", "prompt": p.get("name")}
                status = "no_legal"; break
            player = p.get("player")
            if player != viewer:
                try:
                    ch = policy_decline(r, p, legal)
                except Exception:
                    ch = None
                if ch is None:
                    ch = _decline_choice(p, legal) or legal[0]
                e, rt = _do(r, ch, p)
                executed.append(e)
                if rt:
                    failure = {"type": "retry",
                               "prompt": p.get("name")}
                    status = "retry"; break
                continue
            if len(legal) == 1:
                e, rt = _do(r, legal[0], p)
                executed.append(e)
                if rt:
                    failure = {"type": "retry",
                               "prompt": p.get("name")}
                    status = "retry"; break
                continue
            if pending:
                op = pending[0]
                ci = _match_choice(op, p, legal)
                if ci is not None:
                    e, rt = _do(r, legal[ci], p)
                    executed.append(e)
                    if rt:
                        failure = {"type": "retry",
                                   "prompt": p.get("name"),
                                   "op": op.get("label")}
                        status = "retry"; break
                    pending.pop(0)
                    continue
                if ci is None and len(pending) > 1 and \
                        pending[0].get("type") in ("select", "select_sum"):
                    matched_later = False
                    for j in range(1, min(len(pending), 3)):
                        cj = _match_choice(pending[j], p, legal)
                        if cj is not None and \
                                pending[j].get("prompt") == p.get("name"):
                            skipped_ops.extend(pending[:j])
                            pending = pending[j:]
                            matched_later = True
                            break
                    if matched_later:
                        continue
                if (op.get("prompt") and p.get("name") and
                        op.get("prompt") != p.get("name")):
                    ch = _decline_choice(p, legal)
                    if ch is not None:
                        e, rt = _do(r, ch, p)
                        executed.append(e)
                        if rt:
                            failure = {"type": "retry",
                                       "prompt": p.get("name")}
                            status = "retry"; break
                        continue
                typ = "op_not_available" if op.get("prompt") == p.get(
                    "name") else "prompt_mismatch"
                failure = {
                    "type": typ, "prompt": p.get("name"),
                    "op_prompt": op.get("prompt"),
                    "op_label": op.get("label"),
                    "op_type": op.get("type"),
                    "op_code": op.get("code"),
                    "pending_index": total_ops - len(pending),
                    "plan_step": op.get("_plan_step"),
                    "legal_labels": _labels(legal),
                    "turn": r.state.get("turn_count"),
                    "phase": r.state.get("phase"),
                }
                status = typ
                break
            # no pending ops
            if finish and finish_target == "lethal":
                act, ch = _finish_battle_step(r, p, legal, viewer, attacked,
                                              attack_profile)
                if act in ("apply", "attack"):
                    if act == "attack":
                        attacked += 1
                        if attacked > 30:
                            failure = {"type": "attack_limit"}
                            status = "attack_limit"; break
                    e, rt = _do(r, ch, p)
                    executed.append(e)
                    if rt:
                        failure = {"type": "retry",
                                   "prompt": p.get("name")}
                        status = "retry"; break
                    continue
                if act == "win":
                    win = True; status = "win"; break
                if act == "goal_unmet":
                    snap = r.snapshot2()
                    failure = {
                        "type": "goal_not_met",
                        "prompt": p.get("name"),
                        "opp_lp": (snap.get("lp") or [0, 0])[1 - viewer],
                        "attack_summary": AR.attack_summary(snap, viewer),
                    }
                    status = "goal_not_met"; break
                failure = {"type": "stuck", "prompt": p.get("name"),
                           "legal_labels": _labels(legal)}
                status = "stuck"; break
            status = "ops_done"; break
        finalized = False
        try:
            snap = r.snapshot2()
            finalized = bool(r.win_info()) if hasattr(r, "win_info") else win
        except Exception:
            snap = None
        if win or finalized:
            win = True
        route = list(root) + executed
        verified = None
        if win and snap is not None:
            try:
                vr = VR.verify_route(spec, route, viewer, corpus=corpus)
                verified = bool(vr) if isinstance(vr, bool) else (
                    vr.get("ok") if isinstance(vr, dict) else None)
            except Exception as e:
                verified = None
        final_cs = SV.compact_state(snap, viewer) if snap else None
        return {
            "ok": bool(status in ("win", "ops_done") and
                       (not finish or win)),
            "status": status, "win": bool(win), "verified": verified,
            "ops_total": total_ops,
            "ops_done": total_ops - len(pending) - len(skipped_ops),
            "ops_skipped": len(skipped_ops),
            "skipped_ops": skipped_ops if skipped_ops else None,
            "engine_steps": len(executed),
            "elapsed": round(time.perf_counter() - t0, 4),
            "failure": failure,
            "route": route if return_route else None,
            "final_state": {
                "lp": final_cs.get("lp") if final_cs else None,
                "turn": final_cs.get("turn") if final_cs else None,
                "phase": final_cs.get("phase") if final_cs else None,
                "hand_codes": SV.zone_codes(final_cs, "hand")
                if final_cs else [],
                "mzone_codes": SV.zone_codes(final_cs, "mzone")
                if final_cs else [],
                "grave_codes": SV.zone_codes(final_cs, "grave")
                if final_cs else [],
                "restrictions": final_cs.get("restrictions")
                if final_cs else None,
            },
        }
    finally:
        r.close()
