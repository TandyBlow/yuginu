"""Decide plan candidates for a prompt; re-export op matcher."""
from .plan_match_op import match_op  # noqa: F401

VIEWER = 1


def find_pass(views, labels=("no_chain", "no:", "to_bp", "finish",
                             "cancel", "place:none", "select:none")):
    for vi, v in enumerate(views):
        lab = v.get("label", "")
        if lab in labels or any(lab.startswith(x) for x in labels):
            return vi
    return None


def skip_ops_for_prompt(pending_ids, ops, prompt):
    ids = list(pending_ids)
    if prompt != "SELECT_CHAIN":
        while ids and ops[ids[0]]["type"] == "no_chain":
            ids.pop(0)
    return ids


def choose_candidates(ops, pending_ids, prompt, views, tier):
    """Return {"kind": op|auto|reorder|skip|none, ...} for the prompt."""
    ids = skip_ops_for_prompt(pending_ids, ops, prompt)
    if not ids:
        return {"kind": "none", "pending": ids, "reason": "plan_finished"}
    nxt = ops[ids[0]]
    if tier in ("T2", "T3") and prompt in ("SELECT_IDLECMD", "SELECT_CHAIN"):
        own = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
        if not own:
            for j in range(1, min(len(ids), 6)):
                cand = match_op(ops[ids[j]], prompt, views, tier,
                                [ops[i] for i in ids])
                if cand:
                    return {"kind": "reorder", "op_id": ids[j],
                            "choices": cand, "pending": ids, "next_id": ids[0]}
    if prompt == "SELECT_CHAIN":
        if nxt["type"] == "chain":
            m = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
            if m:
                return {"kind": "op", "op_id": nxt["op_id"], "choices": m,
                        "pending": ids}
        if nxt["type"] == "no_chain":
            m = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
            if m:
                return {"kind": "op", "op_id": nxt["op_id"], "choices": m,
                        "pending": ids}
        p = find_pass(views, ("no_chain",))
        if p is not None:
            return {"kind": "auto", "choice": p, "consume": None,
                    "pending": ids, "reason": "optional_chain_declined"}
        if nxt["type"] == "chain":
            m = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
            if m:
                return {"kind": "op", "op_id": nxt["op_id"], "choices": m,
                        "pending": ids}
        return {"kind": "none", "pending": ids, "reason": "forced_chain_unmatched",
                "wanted": nxt}
    if prompt == "SELECT_IDLECMD":
        if nxt["prompt"] == "SELECT_IDLECMD":
            m = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
            if m:
                return {"kind": "op", "op_id": nxt["op_id"], "choices": m,
                        "pending": ids}
        if nxt["prompt"] == "SELECT_BATTLECMD":
            p = find_pass(views, ("to_bp",))
            if p is not None:
                return {"kind": "auto", "choice": p, "consume": None,
                        "pending": ids, "reason": "phase_to_bp"}
    if prompt in ("SELECT_EFFECTYN", "SELECT_YESNO"):
        if nxt["prompt"] == prompt:
            m = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
            if m:
                return {"kind": "op", "op_id": nxt["op_id"], "choices": m,
                        "pending": ids}
        if tier in ("T1", "T2", "T3"):
            p = find_pass(views, ("no:",))
            if p is not None:
                return {"kind": "auto", "choice": p, "consume": None,
                        "pending": ids, "reason": "optional_effect_declined"}
    if prompt == "SELECT_POSITION":
        if nxt["prompt"] == prompt:
            m = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
            if m:
                return {"kind": "op", "op_id": nxt["op_id"], "choices": m,
                        "pending": ids}
        if tier in ("T1", "T2", "T3") and views:
            return {"kind": "auto", "choice": 0, "consume": None,
                    "pending": ids, "reason": "default_position"}
    if prompt == "SELECT_PLACE":
        if nxt["prompt"] == prompt:
            m = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
            if m:
                return {"kind": "op", "op_id": nxt["op_id"], "choices": m,
                        "pending": ids}
        if tier in ("T2", "T3") and views:
            return {"kind": "auto", "choice": 0, "consume": None,
                    "pending": ids, "reason": "default_place"}
    if nxt["prompt"] == prompt:
        m = match_op(nxt, prompt, views, tier, [ops[i] for i in ids])
        if m:
            return {"kind": "op", "op_id": nxt["op_id"], "choices": m,
                    "pending": ids}
    if prompt == "SELECT_UNSELECT_CARD" and tier in ("T1", "T2", "T3"):
        p = find_pass(views, ("finish",))
        if p is not None:
            return {"kind": "auto", "choice": p, "consume": None,
                    "pending": ids, "reason": "finish_unselect"}
    return {"kind": "none", "pending": ids, "reason": "no_match",
            "wanted": nxt}


def remove_op(pending_ids, op_id):
    return [x for x in pending_ids if x != op_id]
