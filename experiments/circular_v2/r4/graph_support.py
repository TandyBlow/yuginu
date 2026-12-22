"""Feature atoms and edge helpers for graph search heuristics."""


def state_atoms(snap, events, self_player=0):
    if snap is None:
        return frozenset()
    opp = 1 - self_player
    z, zo = snap["zones"][str(self_player)], snap["zones"][str(opp)]
    atoms = [("turn", snap["turn_count"], snap["phase"], snap["turn_player"]),
             ("lp", tuple(snap["lp"])),
             ("norm", snap["normal_summon_activity"][self_player]),
             ("opp_hand_n", len(zo["hand"]))]
    for name in ("hand", "mzone", "szone", "grave", "removed", "extra"):
        for c in z[name]:
            atoms.append((name, c["code"], c.get("position"), c["sequence"]))
            if name == "mzone":
                atoms.extend(("ov", o["code"]) for o in c["overlays"])
    for name in ("mzone", "szone", "grave", "removed"):
        for c in zo[name]:
            atoms.append(("opp_" + name, c["code"], c.get("position"), c["sequence"]))
    for e in events:
        if e["kind"] == "chain_activate":
            atoms.append(("act", e["controller"], e["code"],
                          e["desc_code"], e["desc_index"]))
    return frozenset(atoms)


def action_atom(prompt, choice):
    cards = tuple(sorted((r["code"], r["player"], r["location"])
                         for r in choice.get("cards", ())))
    return (prompt.get("name"), choice["label"].split(":", 1)[0], cards)


def add_edge(edges, parent, child):
    if parent is not None and child is not None:
        edges.setdefault(parent, set()).add(child)
