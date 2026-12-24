"""V2- and heuristic-based choice ordering (ordering only, no hard pruning)."""
from ..r16.policy import is_pass_choice
from . import heuristic as H
from . import v2_features as VF
from .ordering_idle import (_cards_of, _enables_extra, _idle_rank,
                            _label_effect_names, _link_cost)


def _place_rank(choice, player):
    label = choice["label"]
    if not label.startswith("place:"):
        return 50.0
    cell = label.split(":", 1)[1].split(",")[0]
    try:
        pl, loc, seq = (int(x) for x in cell.split("/"))
    except Exception:
        return 50.0
    if pl != player:
        return 30.0 + seq * 0.01
    if loc == 8:
        return float(seq)
    order = {2: 0, 5: 1, 6: 1, 1: 2, 3: 2, 0: 3, 4: 3}
    return float(order.get(seq, 10))


def _card_rank(choice, prompt, ctx, player, obs=None):
    codes = _cards_of(choice)
    if not codes:
        return 0.0 if "cancel" not in choice["label"] else -1000.0
    if "select:none" in choice["label"] or "cancel" in choice["label"]:
        return -1000.0
    locs = set()
    for c in prompt.get("cards", []):
        locs.add(c.get("info", {}).get("location"))
    # cost selection spans zones or is a discard from hand
    is_cost = len(locs) > 1 or locs == {2}
    if is_cost:
        prompt_codes = [c.get("code") for c in prompt.get("cards", [])
                        if c.get("code")]
        all_monsters = bool(prompt_codes) and all(
            VF.meta(x)["kind"] == "monster" for x in prompt_codes)
        # Sending the center monster that can recur frees a key zone.
        center_rec = all_monsters and any(
            (c.get("location") if c.get("location") is not None
             else (c.get("info") or {}).get("location")) == 4 and
            (c.get("sequence") if c.get("sequence") is not None
             else (c.get("info") or {}).get("sequence")) == 2 and
            (VF.features(c["code"])["special_summon"] or
             VF.features(c["code"])["revive"])
            for c in (choice.get("cards") or []) if c.get("code"))
        val = sum(H.choice_utility(c, ctx) for c in codes) / max(1, len(codes))
        return (5000.0 if center_rec else 0.0) - val
    if 16 in locs and not (locs & {1}):
        utils = []
        for c in codes:
            u = H.grave_utility(c, ctx)
            u += 800.0 * _enables_extra(obs, player, ctx, VF.meta(c), True)
            utils.append(u)
    elif locs == {1}:
        utils = []
        for c in codes:
            u = H.target_utility(c, ctx)
            u += 1500.0 * _enables_extra(obs, player, ctx, VF.meta(c), True)
            utils.append(u)
    else:
        utils = [H.choice_utility(c, ctx) for c in codes]
    return sum(utils) / max(1, len(utils))


USEFUL_EFFECT = {
    "special_summon", "search", "to_hand", "draw", "place_field",
    "recover", "destroy", "banish", "negate_effect", "negate_activation",
}


def _chain_rank(choice, prompt, obs, player, ctx):
    if choice["label"] == "no_chain":
        return 0.0
    label = choice["label"]
    code = 0
    for part in label.split(":"):
        if part.startswith("c") and part[1:].isdigit():
            code = int(part[1:])
    f = VF.features(code) if code else {}
    loc, desc = None, None
    for e in prompt.get("chains", []):
        if e.get("code") == code:
            loc = e.get("info", {}).get("location")
            desc = e.get("desc")
            break
    # Hand traps that only negate our own chain are worse than declining.
    if f.get("chain_negate") and loc == 2:
        return 50.0
    desc_idx = None
    if isinstance(desc, int) and code:
        di = desc - code * 16
        if 0 <= di < 16:
            desc_idx = di
    eff = VF.effect_info(code, desc_idx) if desc_idx is not None else None
    names = VF.effect_provision_names(eff)
    if names & USEFUL_EFFECT:
        return -50.0 - H.choice_utility(code, ctx) * 0.001
    if eff is not None:
        return 30.0
    useful = (f.get("search") or f.get("draw") or f.get("revive") or
              f.get("special_summon") or f.get("place_field"))
    if useful:
        return -40.0 - H.choice_utility(code, ctx) * 0.001
    return 20.0


def _yesno_rank(prompt, label):
    desc = prompt.get("desc")
    if isinstance(desc, int):
        code, di = desc // 16, desc % 16
        names = VF.effect_provision_names(VF.effect_info(code, di))
        decline = ((not names and VF.features(code).get("level_change")) or
                   names == {"level_change"})
        if decline:
            return 10.0 if label.startswith("yes") else 0.0
    return -10.0 if label.startswith("yes") else 0.0


def order_with_reasons(prompt, legal, obs, player, ctx=None):
    name = prompt.get("name", "")
    cap = H.field_atk(obs, player)[0] if obs else 0
    out = []
    for idx, c in enumerate(legal):
        label = c["label"]
        if name == "SELECT_BATTLECMD":
            if label.startswith("attack:"):
                codes = _cards_of(c)
                atk = VF.meta(codes[0])["atk"] if codes else 0
                r = (-100.0 if c.get("direct") else -50.0) - atk * 0.01
            elif label.startswith("activate:"):
                r = 0.0
            elif label == "to_m2":
                r = 40.0
            else:
                r = 90.0
        elif name == "SELECT_IDLECMD":
            r = _idle_rank(c, obs, player, ctx, cap)
        elif name == "SELECT_CHAIN":
            r = _chain_rank(c, prompt, obs, player, ctx)
        elif name == "SELECT_YESNO":
            r = _yesno_rank(prompt, label)
        elif name == "SELECT_EFFECTYN":
            r = -10.0 if label.startswith("yes") else 0.0
        elif name == "SELECT_CARD":
            r = -_card_rank(c, prompt, ctx, player, obs)
        elif name in ("SELECT_TRIBUTE", "SELECT_RELEASE"):
            codes = _cards_of(c)
            r = sum(H.choice_utility(x, ctx) for x in codes)
        elif name == "SELECT_SUM":
            codes = _cards_of(c)
            r = -sum(H.material_utility(x, ctx) for x in codes)
        elif name == "SELECT_PLACE":
            r = _place_rank(c, player)
        elif name == "SELECT_POSITION":
            r = -10.0 if label == "position:1" else -5.0
        elif name == "SELECT_UNSELECT_CARD":
            if label == "finish":
                r = -100.0
            elif label.startswith("unselect_pick:"):
                codes = _cards_of(c)
                r = sum(H.choice_utility(x, ctx) for x in codes) * 0.01
                metas = [VF.meta(x) for x in codes]
                have_link = any(
                    VF.meta(c.get("code", 0)).get("link")
                    for c in prompt.get("unselect", []))
                if any(m.get("link") and m.get("level", 1) == 1 for m in metas):
                    r += 50.0
                if any(m.get("link") and m.get("level", 1) >= 2 for m in metas):
                    r += 40.0 if have_link else -30.0
                if any(m.get("synchro") or m.get("xyz") or m.get("fusion")
                       for m in metas):
                    r -= 40.0
            else:
                r = 100.0
        elif name == "SELECT_ATTACK_TARGET":
            r = 0.0
        else:
            r = 5.0 if is_pass_choice(c) else 0.0
        out.append((r, idx, c))
    out.sort(key=lambda x: (x[0], x[1]))
    return [c for _, _, c in out]


def order_choices(prompt, legal, obs, player, ctx=None):
    return order_with_reasons(prompt, legal, obs, player, ctx)
