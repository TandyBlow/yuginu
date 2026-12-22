"""Public-information opponent policies (no access to our hidden hand/deck)."""
from ..r4.interference_api import visible_state

HIDDEN_KEYS = ("hand", "deck_order")


def public_features(snap, viewer=1, subject=0):
    vis = visible_state(snap, viewer)
    if vis is None:
        return None
    zs = vis["zones"][str(subject)]
    field = len(zs["mzone"]) + len(zs["szone"])
    disabled = sum(1 for c in zs["mzone"] + zs["szone"] if c["disabled"])
    return {
        "subject_field": field,
        "subject_mzone": len(zs["mzone"]),
        "subject_szone": len(zs["szone"]),
        "subject_hand_count": vis["opponent_hand_count"],
        "subject_grave": len(zs["grave"]),
        "subject_disabled": disabled,
        "subject_lp": vis["lp"][subject],
        "turn": vis["turn_count"], "phase": vis["phase"],
        "hidden": vis["zones"][str(subject)]["hand"],
    }


def public_score(snap, viewer=1, subject=0):
    f = public_features(snap, viewer, subject)
    if f is None:
        return (10**9,)
    return (f["subject_field"], f["subject_hand_count"], f["subject_szone"],
            f["subject_lp"], -f["subject_disabled"], -f["subject_grave"])


def choose_public(all_outcomes, viewer=1, subject=0):
    """all_outcomes: list of (label, outcome). Opponent minimizes our public score."""
    best = None
    for label, out in all_outcomes:
        if not out or not out.get("ok"):
            continue
        snap = out.get("snapshot")
        if snap is None:
            continue
        score = public_score(snap, viewer, subject)
        cand = (score, label, out)
        if best is None or (cand[0], str(cand[1])) < (best[0], str(best[1])):
            best = cand
    if best is None:
        return None
    return {"label": best[1], "score": list(best[0]), "outcome": best[2],
            "public_features": public_features(best[2]["snapshot"], viewer, subject)}


def window_trigger(window, trigger, subject=0):
    if trigger == "first_window":
        return True
    if trigger == "first_own_chain":
        return any(ctrl == subject for _, ctrl in window.get("chain", ()))
    if trigger == "own_summon_or_chain":
        if any(ctrl == subject for _, ctrl in window.get("chain", ())):
            return True
        return window.get("turn_player") == subject and window.get("step", 0) > 0
    return False


def online_public_policy(windows, evaluate_window, trigger="first_own_chain",
                         viewer=1, subject=0):
    """Walk windows in route order; act at the first window passing the public trigger."""
    for w in sorted(windows, key=lambda x: x["step"]):
        if not window_trigger(w, trigger, subject):
            continue
        pairs = []
        for label in w["active_choices"]:
            for out in evaluate_window(w, label):
                pairs.append((label, out))
        pick = choose_public(pairs, viewer, subject)
        if pick is not None:
            return {"acted": True, "trigger": trigger, "window_step": w["step"],
                    "window_prompt": w["prompt"], "choice": pick["label"],
                    "score": pick["score"], "outcome": pick["outcome"],
                    "public_features": pick["public_features"],
                    "windows_considered": len(windows)}
    return {"acted": False, "trigger": trigger, "windows_considered": len(windows)}


def public_policy_info(windows, trigger="first_own_chain", subject=0):
    """Return the public decision state without executing interference."""
    for w in sorted(windows, key=lambda x: x["step"]):
        if window_trigger(w, trigger, subject):
            return {"found": True, "trigger": trigger, "window_step": w["step"],
                    "window_prompt": w["prompt"], "chain": w.get("chain"),
                    "public_hand_visible": False}
    return {"found": False, "trigger": trigger}
