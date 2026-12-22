"""Classification and incremental helpers for R6 recovery rows."""
from ..r5.criteria import best_terminal
from .incremental import incremental_summary


def _inc(pre_snap, post_snap, pre_feats, post_feats):
    if pre_snap is None or post_snap is None:
        return None
    inc = incremental_summary(
        pre_snap, post_snap, (pre_feats or {}).get("activated") or (),
        (post_feats or {}).get("activated") or ())
    inc["new_activated_codes"] = [x[0] if x else None for x in inc["new_actions"]]
    return inc


def _best_terminal(rp):
    raw = rp.get("terminals_raw") or ()
    return best_terminal(raw, criterion="extension") if raw else None


def _best_incremental(rp, post_snap, post_feats):
    """Pick the replan terminal with the most post-interference activity."""
    raw = rp.get("terminals_raw") or ()
    best, best_key, best_inc = None, None, None
    for t in raw:
        snap = t.get("snapshot")
        if snap is None:
            continue
        inc = _inc(post_snap, snap, post_feats, t.get("features") or {})
        key = (inc.get("new_action_count", 0) + inc.get("new_resource_gain", 0),
               inc.get("new_action_count", 0), inc.get("new_resource_gain", 0),
               -(t.get("prefix_len") or 10**9))
        if best_key is None or key > best_key:
            best, best_key, best_inc = t, key, inc
    return best, best_inc


def old_r5_class(row):
    if (row.get("immediate_criteria_cumulative") or {}).get("extension"):
        return "immediate_old"
    fx = row.get("fixed") or {}
    if (fx.get("criteria_cumulative") or {}).get("extension"):
        return "fixed_old"
    rp = row.get("replan") or {}
    if (rp.get("criteria_cumulative") or {}).get("extension"):
        return "replan_old"
    st = rp.get("status")
    st = st.get("primary") if isinstance(st, dict) else st
    if st == "budget_exhausted":
        return "budget_old"
    return "other_old_" + str(st or row.get("kind") or "terminal")


def r6_class(row):
    fx = (row.get("fixed") or {}).get("incremental") or {}
    if fx.get("new_action_count", 0) > 0 or fx.get("new_resource_gain", 0) > 0:
        return "fixed_route_new"
    rp = (row.get("replan") or {}).get("incremental") or {}
    if rp.get("new_action_count", 0) > 0 or rp.get("new_resource_gain", 0) > 0:
        return "replan_new"
    return "no_new_after_interference"
