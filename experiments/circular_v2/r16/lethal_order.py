"""Sound choice ordering for single-turn lethal search (ordering only)."""
from .policy import is_pass_choice, PASS_LABELS


def _attack_rank(choice):
    label = choice["label"]
    if label.startswith("attack:"):
        return 0 if choice.get("direct") else 1
    if label.startswith("activate:"):
        return 2
    if label == "to_m2":
        return 4
    if label == "to_ep":
        return 5
    return 3


def _idle_rank(choice, snap, attacker, visible_cap):
    label = choice["label"]
    opp_lp = snap["lp"][1 - attacker] if snap else 99999
    if label == "to_bp":
        if visible_cap is not None and visible_cap >= opp_lp:
            return 0
        return 5
    if label.startswith("activate:"):
        return 1
    if label.startswith(("spsummon:", "summon:")):
        return 2
    if label.startswith(("sset:", "mset:")):
        return 3
    if label.startswith("reposition:"):
        return 4
    if label == "to_ep":
        return 6
    if label.startswith("shuffle_hand"):
        return 7
    return 2


def attack_cap(snap, attacker):
    if not snap or not snap.get("atkdef"):
        return None
    rows = snap["atkdef"].get(str(attacker), [])
    total = 0
    for r in rows:
        pos = r.get("position", 0)
        if pos & 0x1 and not (pos & 0x8):
            total += max(0, r.get("atk", 0))
    return total


def _card_rank(choice, attacker):
    cards = choice.get("cards") or []
    if not cards:
        return 1
    opp = all(c.get("player") == 1 - attacker for c in cards)
    return 0 if opp else 1


def order_choices(prompt, legal, snap, attacker, context=None):
    name = prompt.get("name", "")
    context = context or {}
    if context.get("naive"):
        return list(legal)
    cap = context.get("visible_cap")
    if cap is None and snap is not None:
        cap = attack_cap(snap, attacker)
    ranked = []
    for idx, c in enumerate(legal):
        label = c["label"]
        if name == "SELECT_BATTLECMD":
            r = _attack_rank(c)
        elif name == "SELECT_IDLECMD":
            r = _idle_rank(c, snap, attacker, cap)
        elif name == "SELECT_CHAIN":
            r = 0 if label.startswith("chain:") else 1
        elif name in ("SELECT_YESNO", "SELECT_EFFECTYN"):
            r = 0 if label.startswith("yes") else 1
        elif name == "SELECT_CARD":
            r = 0 if _card_rank(c, attacker) == 0 else (2 if "cancel" in label else 1)
            if label.startswith("select:none"):
                r = 3
        elif name == "SELECT_POSITION":
            r = 0 if label == "position:1" else 1
        else:
            r = 2 if is_pass_choice(c) else 0
        ranked.append((r, idx, c))
    ranked.sort(key=lambda x: (x[0], x[1]))
    return [c for _, _, c in ranked]


def order_attacker_choices(prompt, legal, snap, attacker):
    """Ordering for universal defender nodes: try active blocks first."""
    name = prompt.get("name", "")
    ranked = []
    for idx, c in enumerate(legal):
        if name in ("SELECT_CHAIN", "SELECT_IDLECMD", "SELECT_BATTLECMD"):
            r = 0 if not is_pass_choice(c) else 1
        elif name in ("SELECT_YESNO", "SELECT_EFFECTYN"):
            r = 0 if c["label"].startswith("yes") else 1
        else:
            r = 0 if not is_pass_choice(c) else 1
        ranked.append((r, idx, c))
    ranked.sort(key=lambda x: (x[0], x[1]))
    return [c for _, _, c in ranked]
