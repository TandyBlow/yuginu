"""Deterministic policy for player 1 in controlled scenarios."""


def _find(choices, needle):
    for c in choices:
        if needle in c["label"]:
            return c
    return None


def select(prompt, choices, session, spec):
    pol = spec.get("opp_policy", {})
    mode = pol.get("mode", "passive")
    name = prompt["name"]
    if name == "SELECT_CHAIN":
        if mode == "negate" and not getattr(session, "opp_used", False):
            need = pol.get("need_chain")
            if need in session.chain_active:
                c = _find(choices, f"c{pol['chain_code']}:")
                if c is not None:
                    session.opp_used = True
                    return c
        no = _find(choices, "no_chain")
        if no is not None:
            return no
        return choices[0] if choices else None
    if name in ("SELECT_EFFECTYN", "SELECT_YESNO"):
        no = _find(choices, "no:")
        return no if no is not None else (choices[0] if choices else None)
    if name == "SELECT_IDLECMD":
        for key in ("to_ep", "to_bp"):
            c = _find(choices, key)
            if c is not None:
                return c
        return choices[0] if choices else None
    if name == "SELECT_CARD":
        if (mode == "negate"
                and prompt.get("player") != int(spec.get("self_player", 0))
                and pol.get("target_code")):
            c = _find(choices, f"c{pol['target_code']}@")
            if c is not None:
                return c
        cancel = _find(choices, "cancel")
        if cancel is not None:
            return cancel
        return choices[0] if choices else None
    if name in ("SELECT_PLACE", "SELECT_DISFIELD"):
        none = _find(choices, "place:none")
        return none if none is not None else (choices[0] if choices else None)
    if name == "SELECT_UNSELECT_CARD":
        for key in ("finish", "cancel"):
            c = _find(choices, key)
            if c is not None:
                return c
        return choices[0] if choices else None
    if name in ("SELECT_OPTION", "SELECT_POSITION"):
        return choices[0] if choices else None
    if name == "SELECT_TRIBUTE":
        cancel = _find(choices, "cancel")
        return cancel if cancel is not None else (choices[0] if choices else None)
    if len(choices) == 1:
        return choices[0]
    for key in ("cancel", "no:", "to_ep", "place:none"):
        c = _find(choices, key)
        if c is not None:
            return c
    return choices[0] if choices else None
