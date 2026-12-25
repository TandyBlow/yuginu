"""Action label mapping for the corrected engine replay."""


def expected_labels(action):
    t = action.get("type")
    cid = action.get("cid")
    if t in ("normal_summon", "tribute_summon"):
        return ["summon:c%s" % cid]
    if t == "extra_summon":
        return ["spsummon:c%s" % cid]
    if t == "activate":
        return ["activate:c%s" % cid, "chain:0:c%s" % cid,
                "chain:1:c%s" % cid, "place:c%s" % cid]
    if t == "trigger":
        return ["yes:c%s" % cid, "activate:c%s" % cid,
                "chain:0:c%s" % cid, "chain:1:c%s" % cid]
    if t == "set_trap":
        return ["sset:c%s" % cid, "mset:c%s" % cid]
    if t == "activate_place":
        return ["place:c%s" % cid, "activate:c%s" % cid]
    if t == "skip_pending":
        return ["no_chain"]
    return []


def match_label(label, expected):
    return any(label == e or label.startswith(e) for e in expected)


def classify_label(label):
    head = (label or "").split(":", 1)[0]
    mapping = {"summon": "normal_summon", "spsummon": "extra_summon",
               "activate": "activate", "chain": "activate",
               "place": "activate_place", "yes": "trigger",
               "sset": "set_trap", "mset": "set_trap",
               "no_chain": "skip_pending"}
    return mapping.get(head, head)


def label_cid(label):
    for part in (label or "").split(":")[1:3]:
        if part.startswith("c") and part[1:].isdigit():
            return int(part[1:])
    return None


def plan_candidates(plan, labels, used):
    """Return list of (plan_index, label_index, label) for offered plan actions."""
    out = []
    for i, a in enumerate(plan):
        if i in used:
            continue
        exp = expected_labels(a)
        for j, lab in enumerate(labels):
            if match_label(lab, exp):
                out.append((i, j, lab))
    return out


_HEADS = {"summon", "spsummon", "activate", "chain", "place", "yes",
          "sset", "mset", "no_chain"}


def wrong_type_candidates(plan, labels, used):
    """Same-cid labels with a different action type for unmatched plan items."""
    out = []
    for i, a in enumerate(plan):
        if i in used:
            continue
        cid = a.get("cid")
        if not cid:
            continue
        exp = expected_labels(a)
        for j, lab in enumerate(labels):
            head = (lab or "").split(":", 1)[0]
            if head not in _HEADS:
                continue
            if label_cid(lab) == cid and not match_label(lab, exp):
                out.append((i, j, lab, classify_label(lab)))
    return out
