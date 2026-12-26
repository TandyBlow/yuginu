"""Move dispatch and public exports (split structure)."""
from .forward_move_common import (_add_event, _concrete_hand_choices,
                                  candidate_targets, token_cid, useful_score)
from .forward_move_ops import _apply_move
from .forward_fusion import fusion_apply
from .forward_move_special import special_moves

__all__ = ["token_cid", "useful_score", "candidate_targets", "_add_event",
           "_concrete_hand_choices", "_apply_move", "fusion_apply",
           "apply_moves", "special_moves"]


def apply_moves(st, pool, cid, act, src_zone, step, opts, cost_refs):
    step = dict(step)
    step["source_zone"] = src_zone
    if cost_refs:
        step["costs"] = [{"cid": r.get("cid"), "zone": r.get("zone"),
                          "slot": r.get("slot")} for r in cost_refs
                         if not r.get("self")]
    if act.get("fusion"):
        return fusion_apply(st, step, pool, cid, act, opts)
    moves = act.get("moves") or []
    if act.get("or_moves"):
        groups = act["or_moves"]
        alts = []
        for grp in groups:
            g = set(grp)
            base = [m for i, m in enumerate(moves) if i not in g]
            for i in grp:
                alts.append((base + [moves[i]], moves[i].get("op")))
        if not alts:
            alts = [(moves, None)]
    else:
        alts = [(moves, None)]
    results = []
    for mvlist, orop in alts:
        cur = [(st, step)]
        for mv in mvlist:
            nxt = []
            for s, sp in cur:
                for ns, nsp in _apply_move(s, sp, mv, pool, cid, act, opts):
                    nxt.append((ns, nsp))
                    if len(nxt) >= 16:
                        break
                if len(nxt) >= 16:
                    break
            cur = nxt
            if not cur:
                break
        for s, sp in cur:
            if orop:
                sp = dict(sp)
                sp["or_op"] = orop
            results.append((s, sp))
    return results[:16]
