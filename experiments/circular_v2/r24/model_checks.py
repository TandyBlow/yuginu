"""Zone constants, hand validation and card conservation."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import state as ST


ZONES = ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
         "removed")
OPP_ZONES = ("mzone", "szone", "grave", "removed", "hand")
CAPACITY = {"mzone": 5, "emz": 1, "szone": 5, "fzone": 1, "pzone": 1}


def validate_hand(deck, hand):
    """Every hand entity must come from the main deck multiset."""
    counts = {}
    for c in hand:
        counts[int(c)] = counts.get(int(c), 0) + 1
    main = {}
    for c in deck.get("main") or ():
        main[int(c)] = main.get(int(c), 0) + 1
    missing = {c: n - main.get(c, 0) for c, n in counts.items()
               if n > main.get(c, 0)}
    return {"ok": not missing, "hand": [int(x) for x in hand],
            "missing_from_deck": missing,
            "hand_outside_deck": sum(missing.values())}


def _take_from_deck(st, cid):
    if st.deck.get(int(cid), 0) > 0:
        st.deck[int(cid)] -= 1
        if st.deck[int(cid)] <= 0:
            del st.deck[int(cid)]
        return True
    return False


def _setup_field(st, cid):
    ident = ID.identity(cid)
    inst = st.new_inst(cid, prov="setup", faceup=True)
    if ident["flags"].get("link") and len(st.emz) < 1:
        st.emz.append(inst)
    else:
        st.mzone.append(inst)
    return inst


def _is_real(inst):
    return (not inst.get("token")) and int(inst.get("cid") or 0) > 0


def count_cards(state):
    n = sum(max(0, int(v)) for v in state.deck.values())
    n += sum(max(0, int(v)) for v in state.extra.values())
    for z in ZONES:
        n += sum(1 for x in getattr(state, z) if _is_real(x))
    for z in OPP_ZONES:
        n += sum(1 for x in (state.opp.get(z) or ()) if _is_real(x))
    opp_deck = state.opp.get("deck") or {}
    n += sum(max(0, int(v)) for v in opp_deck.values())
    return n


def conservation(state, expected=None):
    """Card-conservation, capacity and duplicate-uid checks."""
    exp = state.flags.get("initial_total") if expected is None else expected
    total = count_cards(state)
    violations = []
    if exp is not None and total != exp:
        violations.append("total_changed:%s->%s" % (exp, total))
    for z, capn in CAPACITY.items():
        if len(getattr(state, z)) > capn:
            violations.append("capacity:%s=%d" % (z, len(getattr(state, z))))
    for z, n in state.deck.items():
        if n < 0:
            violations.append("negative_deck:%s=%s" % (z, n))
    for z, n in state.extra.items():
        if n < 0:
            violations.append("negative_extra:%s=%s" % (z, n))
    seen = {}
    dups = []
    for z in ZONES:
        for x in getattr(state, z):
            if x["uid"] in seen:
                dups.append(x["uid"])
            seen[x["uid"]] = z
    for z in OPP_ZONES:
        for x in state.opp.get(z) or ():
            if x["uid"] in seen:
                dups.append(x["uid"])
            seen[x["uid"]] = "opp_" + z
    if dups:
        violations.append("duplicate_uids:%r" % (sorted(set(dups))[:8],))
    return {"ok": not violations, "total": total, "expected": exp,
            "delta": None if exp is None else total - exp,
            "violations": violations}


def zone_of(state, uid):
    for z in ZONES:
        for x in getattr(state, z):
            if x["uid"] == uid:
                return z
    for z in OPP_ZONES:
        for x in state.opp.get(z) or ():
            if x["uid"] == uid:
                return "opp_" + z
    return None
