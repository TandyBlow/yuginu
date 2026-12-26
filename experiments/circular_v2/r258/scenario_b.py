"""Scenario B: we go first and expand; count usable remaining handtraps."""
import random
import time
from collections import Counter

from experiments.circular_v2.r258 import engine as E, handtrap as HT
from experiments.circular_v2.r258 import opp_samples as OS, paths as P, routes as RT
from experiments.circular_v2.r258 import state_ext as SE
from experiments.circular_v2.r18 import info as INFO, ordering as O
from experiments.circular_v2.r5 import specs as SP


def _our_hand_and_rest(main, seed):
    arr = list(main)
    random.Random(int(seed)).shuffle(arr)
    hand = arr[:5]
    used = Counter(hand)
    rest = []
    for c in main:
        if used.get(int(c), 0) > 0:
            used[int(c)] -= 1
        else:
            rest.append(int(c))
    return hand, rest


OPP_CATS = {"draw", "resource_exchange", "hand_activation_effect_negate",
            "hand_activation_negate_activation", "destroy", "banish",
            "gy_disruption", "continuous_lock", "traps_from_hand"}


def _watch_cids(main_counts):
    out = []
    for cid in sorted(main_counts):
        cap = HT.capability(int(cid))
        cats = set(cap.get("categories") or ())
        if cap.get("handtrap_like") and (
                cap.get("interference_effect") or (cats & OPP_CATS)):
            out.append(int(cid))
    return out


def run_one(env, sample, our_hand, our_rest, our_extra, watch, max_steps=400):
    yd = OS.load_env(env)
    spec = SP.make_spec(list(our_hand), list(our_rest), list(our_extra),
                        opp_deck=yd, seed=int(sample["seed"]),
                        opp_hand=list(sample["hand"]),
                        opp_seed=int(sample["seed"]) + 333,
                        first_player=0, name="r258_scenario_b")
    r = E.open_arena(spec)
    steps, actions0, windows = 0, [], []
    entered_opp = False
    truncated = False
    try:
        while r.at_prompt() and steps < max_steps:
            snap = r.snapshot2()
            p = r.prompt()
            legal, _ = E.choices(r)
            pl = p.get("player")
            tp = snap.get("turn_player")
            if tp == 0:
                if entered_opp:
                    break
                ch = None
                ordered = O.order_choices(p, legal,
                                          INFO.public_observation(snap, pl), pl)
                ch = ordered[0] if ordered else (legal[0] if legal else None)
                if ch is not None:
                    actions0.append({"label": ch.get("label"),
                                     "prompt": p.get("name")})
            else:
                if not entered_opp:
                    entered_opp = True
                    turn0_snap = snap
                if pl == 0:
                    hits = [c for c in legal
                            if any(f"c{int(cid)}" in str(c.get("label"))
                                   for cid in watch)]
                    if hits:
                        windows.append({
                            "step": steps, "prompt": p.get("name"),
                            "legal_labels": [c.get("label") for c in legal],
                            "watch_labels": [c.get("label") for c in hits],
                            "watch_cids": sorted({cid for cid in watch
                                                  for c in hits
                                                  if f"c{int(cid)}" in
                                                  str(c.get("label"))}),
                            "phase": snap.get("phase"),
                            "our_hand": [e.get("code") for e in
                                         (snap["zones"]["0"].get("hand") or ())],
                            "our_grave": [e.get("code") for e in
                                          (snap["zones"]["0"].get("grave") or ())],
                            "opp_mzone": [e.get("code") for e in
                                          (snap["zones"]["1"].get("mzone") or ())],
                            "chain": snap.get("chain"),
                            "normal_summon_activity":
                                snap.get("normal_summon_activity"),
                        })
                    ch = RT.pass_choice(legal)
                else:
                    ordered = O.order_choices(
                        p, legal, INFO.public_observation(snap, pl), pl)
                    ch = ordered[0] if ordered else (legal[0] if legal else None)
            if ch is None:
                break
            E.respond(r, ch)
            steps += 1
        else:
            truncated = r.at_prompt()
        final_snap = r.snapshot2()
        final_state = SE.from_snapshot(final_snap)
    finally:
        r.close()
    offered = sorted({cid for w in windows for cid in w["watch_cids"]})
    remaining = sorted(set(our_hand) & set(
        e.get("code") for e in (final_snap["zones"]["0"].get("hand") or ())))
    return {
        "seed": sample["seed"], "our_hand": list(our_hand),
        "opponent_hand": list(sample["hand"]),
        "steps": steps, "truncated": truncated,
        "turn0_actions": actions0,
        "window_count": len(windows),
        "offered_cids": offered,
        "our_handtrap_cards_initial": sorted(set(our_hand) & set(watch)),
        "our_handtrap_cards_remaining": sorted(set(remaining) & set(watch)),
        "normal_summon_activity": final_state["constraints"][
            "normal_summon_activity"],
        "our_field_after": [e["code"] for e in
                            final_state["players"]["0"]["mzone"]],
        "our_hand_count_after": len(final_state["players"]["0"]["hand"]),
        "our_grave_count_after": len(final_state["players"]["0"]["grave"]),
        "opponent_field_after": [e["code"] for e in
                                 final_state["players"]["1"]["mzone"]],
        "windows": windows,
    }


def run_scenario_b(env, deck_main, deck_extra, n=5, seed0=93000):
    t0 = time.perf_counter()
    samples = OS.natural_samples(env, n=n, seed0=seed0)
    mc = Counter(deck_main)
    watch = _watch_cids(mc)
    rows = []
    for i, s in enumerate(samples):
        hand, rest = _our_hand_and_rest(deck_main, seed0 + 100 + i)
        rows.append(run_one(env, s, hand, rest, deck_extra, watch))
    return {"schema": "r258_scenario_b_v1", "env": env, "n": len(rows),
            "seed0": seed0, "watch_cids": watch, "rows": rows,
            "elapsed_s": round(time.perf_counter() - t0, 2)}
