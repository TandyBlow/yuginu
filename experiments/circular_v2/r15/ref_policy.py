"""Deterministic public-information greedy policy for R15 MiniDuel."""
from .ref_cards import REF_CARDS, atk_of

DAMAGE = {"burn2": 2000, "hopt_burn": 1200, "reactor": 2500, "target": 2500,
          "double_burn": 2000}


def priority(label, view):
    if view["phase"] == "respond":
        return 100.0 if label == "negate" else 0.0
    if label == "activate:altwin":
        return 120.0
    if label == "activate:burn2":
        return 110.0 if view["opp_lp"] <= 2000 else 60.0
    if label == "activate:search_start":
        return 10.0
    if label.startswith("attack:direct:"):
        a = atk_of(label.split(":")[-1])
        return 115.0 if a >= view["opp_lp"] else 70.0 + a / 10000.0
    if label.startswith("attack:"):
        body = label.split("attack:", 1)[1]
        if ">" not in body:
            return 0.0
        a_name, d_name = body.split(">", 1)
        a, d = atk_of(a_name), atk_of(d_name)
        if a > d:
            return 66.0 + (a - d) / 10000.0 + a / 1000000.0
        if a == d:
            return 48.0 + a / 1000000.0
        return 5.0
    if label == "ss_big":
        return 85.0
    if label.startswith("normal:"):
        card = label.split(":", 1)[1]
        if card == "res":
            return 50.0
        if REF_CARDS.get(card, {}).get("atk", 0) > 0:
            return 40.0 + atk_of(card) / 10000.0
        return 0.0
    if label.startswith("activate:search_big"):
        return 75.0
    if label == "activate:search_res":
        return 46.0
    if label == "activate:draw2":
        return 42.0
    if label == "activate:ss_res":
        return 55.0
    if label.startswith("activate:destroy"):
        return 44.0
    if label == "activate:mill":
        return 20.0
    if label == "gy_res":
        return 65.0
    if label == "end_turn":
        return 0.0
    # --- R15 extension card priorities ---
    if label == "activate:syn_a":
        return 125.0
    if label == "activate:syn_c":
        return 117.0 if view["opp_lp"] <= 1200 else 61.0
    if label == "activate:target":
        return 118.0 if view["opp_lp"] <= 2500 else 100.0
    for key in ("hopt_burn", "reactor", "double_burn"):
        if label == "activate:%s" % key:
            dmg = DAMAGE[key]
            return 116.0 if view["opp_lp"] <= dmg else 60.0
    if label == "activate:core_search":
        return 75.0
    if label == "activate:pair_a":
        return 80.0
    if label == "activate:lock_draw":
        return 39.0
    if label == "activate:future_ss":
        return 70.0
    if label == "activate:revive_big":
        return 78.0
    if label == "activate:core_ss":
        return 55.0
    if label.startswith("activate:banish") or \
            label.startswith("activate:bounce"):
        tgt = label.split("target=")[-1]
        return 44.0 + atk_of(tgt) / 10000.0
    return 10.0


def greedy_choice(actions, view):
    best_i, best_key = None, None
    for i, (label, _outcomes) in enumerate(actions):
        key = (priority(label, view), label)
        if best_key is None or key > best_key:
            best_key, best_i = key, i
    return best_i
