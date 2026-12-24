"""Candidate enumeration and rollout scoring for automatic deck edits."""
import itertools

from . import decks, deck_ops, paired_eval

MAX_SINGLE = 12
MAX_JOINT = 2
UNKNOWN = ("WIN_SELF", "WIN_OPP", "DRAW", "TURN_LIMIT", "ENDED")


def candidate_pool(base_path, opp_path):
    base = decks.parse_ydk(base_path)
    counts = {}
    for c in base["main"]:
        counts[c] = counts.get(c, 0) + 1
    pool = set(base["main"])
    for other in (opp_path, deck_ops.find_key("yaosheng_r11_candidate.ydk")):
        pool.update(decks.parse_ydk(other)["main"])
    removals = sorted(counts)
    additions = sorted(c for c in pool if counts.get(c, 0) < 3)
    return removals, additions, counts


def enumerate_candidates(base_path, opp_path, out_dir):
    removals, additions, counts = candidate_pool(base_path, opp_path)
    all_single = [(r, a) for a in additions for r in removals]
    step = max(1, len(all_single) // MAX_SINGLE)
    selected = all_single[::step][:MAX_SINGLE]
    candidates = []
    for i, (r, a) in enumerate(selected):
        candidates.append({"name": f"single_{i:02d}", "removals": [r],
                           "additions": [a], "kind": "single"})
    joint = []
    for (r1, a1), (r2, a2) in itertools.combinations(selected[:4], 2):
        if a1 == a2 or (r1 == r2 and counts.get(r1, 0) < 2):
            continue
        joint.append({"name": f"joint_{len(joint):02d}",
                      "removals": [r1, r2], "additions": [a1, a2],
                      "kind": "joint"})
        if len(joint) >= MAX_JOINT:
            break
    candidates.extend(joint)
    out = []
    for c in candidates:
        path, _base_main, mod_main = deck_ops.modify_main(
            base_path, c["removals"], c["additions"], out_dir, c["name"])
        out.append(dict(c, path=path, diff=deck_ops.diff_cards(base_path, path)))
    meta = {
        "removal_pool": [{"code": c, "name": decks.card_name(c),
                          "copies": counts[c]} for c in removals],
        "addition_pool": [{"code": c, "name": decks.card_name(c),
                           "copies": counts.get(c, 0)} for c in additions],
        "single_space": len(additions) * len(removals),
        "single_evaluated": len(selected),
        "single_skipped_by_budget": len(all_single) - len(selected),
        "joint_evaluated": len(joint),
    }
    return out, meta


def rollout_deck(path, opp_path, seed, max_turns=3):
    spec, _meta = decks.build_initial_state(
        path, opp_path, seed=seed, self_player=1)
    r = paired_eval.compact_rollout(spec, max_turns=max_turns, max_prompts=600)
    lp = r.get("final_lp") or [0, 0]
    return {
        "status": r["status"], "winner": r.get("winner"),
        "win_reason": r.get("win_reason"), "turns": r.get("turns"),
        "final_lp": lp, "self_lp_margin": lp[1] - lp[0],
        "replay_ok": r.get("replay_ok"), "elapsed_sec": r.get("elapsed_sec"),
        "opening_draws": r.get("opening_draws"),
    }


def score_rows(rows):
    wins = sum(1 for r in rows if r["status"] == "WIN_SELF")
    losses = sum(1 for r in rows if r["status"] == "WIN_OPP")
    margin = sum(r["self_lp_margin"] for r in rows)
    unknown = sum(1 for r in rows if r["status"] not in UNKNOWN)
    return {"wins": wins, "losses": losses, "lp_margin_sum": margin,
            "unknown": unknown, "score": [wins, margin]}
