"""Template precondition checks and entry matching helpers."""
from ..choice_filter import prompt_choices
from ..r6.continuation_util import _pref_choice
from .template_replay import parse_label, state_has


def check_preconditions(tpl, state, spec, extra_pool=None):
    pre = tpl.get("preconditions") or {}
    reasons = []
    extra = list(state.get("extra", ()))
    if not extra:
        extra = list(extra_pool or spec.get("extra", ()))
    for req in pre.get("required_presence", ()):
        code, loc = int(req["code"]), req["loc"]
        if loc == "extra":
            if code not in extra:
                reasons.append(f"missing_extra:{code}")
        elif not state_has(state, loc, code):
            reasons.append(f"missing_{loc}:{code}")
    for _seq in pre.get("center_zones_free", ()):
        if any(s == 2 for _, s, _ in state["szone"]) or \
                any(s == 2 for _, s, _ in state["mzone"]):
            reasons.append("center_occupied")
            break
    for code in pre.get("required_extra", ()):
        if int(code) not in extra:
            reasons.append(f"missing_extra:{code}")
    if pre.get("require_normal_free") and state["normal"] > 0:
        reasons.append("normal_summon_used")
    if pre.get("require_szone_slot") and len(state["szone"]) >= 5:
        reasons.append("szone_full")
    return reasons


def _choice_codes(choice):
    return {int(r["code"]) for r in choice.get("cards", ())}


def _match_entry(te, prompt, raw, spec, reserved, avoid_center=False):
    if prompt.get("name") != te["pt"]:
        return None, None
    pref = te["prefix"]
    forbidden = {int(x) for x in spec.get("forbidden", ())}

    def label_info(c):
        return parse_label(c["label"])

    if pref in ("activate", "chain", "yes", "spsummon", "summon"):
        for c in raw:
            inf = label_info(c)
            if inf["prefix"] != pref:
                continue
            if te.get("code") is not None and inf.get("code") != te["code"]:
                continue
            if pref in ("activate", "chain") and te.get("desc_idx") is not None:
                if inf.get("desc_idx") != te["desc_idx"]:
                    continue
            return c, None
        return None, None
    if pref in ("select", "select_sum"):
        want = set(int(x) for x in te.get("codes") or ())
        if te.get("wildcard"):
            cands = [c for c in raw if c.get("cards")]
            pref_forbid = [c for c in cands
                           if _choice_codes(c) and
                           _choice_codes(c) <= forbidden]
            if pref_forbid:
                return pref_forbid[0], "wildcard_filler"
            safe = [c for c in cands if not (_choice_codes(c) & reserved)]
            if safe:
                return safe[0], "wildcard_reserved_avoid"
            if cands:
                return cands[0], "wildcard_first"
            return None, None
        exact = [c for c in raw if _choice_codes(c) == want]
        if exact:
            return exact[0], None
        subset = [c for c in raw if want and want <= _choice_codes(c)]
        if subset:
            return subset[0], "selection_superset"
        return None, None
    if pref == "place":
        want = te.get("place")
        if not want:
            return None, None
        for c in raw:
            inf = label_info(c)
            if inf.get("place") == tuple(want):
                return c, None
        loc = want[1]
        same = [c for c in raw
                if (label_info(c).get("place") or (-1,))[1] == loc]
        if same:
            if avoid_center and want[2] != 2:
                noncenter = [c for c in same
                             if (label_info(c).get("place") or (-1, 0, 0))[2] != 2]
                if noncenter:
                    return noncenter[0], "place_zone_adapted_avoid_center"
            return same[0], "place_zone_adapted"
        return None, None
    if pref == "position":
        for c in raw:
            if label_info(c).get("position") == te.get("position"):
                return c, None
        return None, None
    if pref == "tribute":
        want = set(int(x) for x in te.get("tribute") or ())
        for c in raw:
            codes = set(label_info(c).get("tribute") or ())
            if want <= codes:
                return c, None
        return None, None
    return None, None


def _decline_choice(prompt, raw):
    name = prompt.get("name")
    wants = {"SELECT_CHAIN": "no_chain", "SELECT_YESNO": "no:",
             "SELECT_EFFECTYN": "no:", "SELECT_IDLECMD": "to_ep"}
    key = wants.get(name)
    if not key:
        return None
    for c in raw:
        lab = c["label"]
        if (key == "no_chain" and lab == "no_chain") or \
                (key == "no:" and lab.startswith("no:")) or \
                (key == "to_ep" and lab == "to_ep"):
            return c
    return None


def _settle_between(session, ev, spec, next_tpl=None):
    self_player = int(spec.get("self_player", 0))
    first = (next_tpl or {}).get("entries") or []
    next_fp = first[0] if first else None
    for _ in range(200):
        if ev["kind"] != "prompt":
            return ev
        p = ev["prompt"]
        raw, err = prompt_choices(p)
        if err or not raw:
            return ev
        if p.get("player") != self_player:
            session.respond(_pref_choice(raw) or raw[0])
            ev = session.advance()
            continue
        if next_fp is not None:
            hit, _ = _match_entry(next_fp, p, raw, spec, set())
            if hit is not None:
                return ev
        if len(raw) == 1:
            session.respond(raw[0])
            ev = session.advance()
            continue
        dec = _decline_choice(p, raw)
        if dec is not None:
            session.respond(dec)
            ev = session.advance()
            continue
        return ev
    return ev
