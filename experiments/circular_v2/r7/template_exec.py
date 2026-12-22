"""Execute one auto-extracted template through the real engine."""
from ..choice_filter import prompt_choices
from ..r6.continuation_util import _pref_choice
from .template_match import _decline_choice, _match_entry


def execute_template(tpl, session, ev, spec, extra_pool=None,
                     avoid_center=False):
    self_player = int(spec.get("self_player", 0))
    entries = list(tpl.get("entries") or ())
    reserved = {int(c) for e in entries for c in (e.get("codes") or ())
                if not e.get("wildcard")}
    ei = 0
    steps, declined, adaptations, failure = [], [], [], None
    guard = 0
    while ei < len(entries):
        guard += 1
        if guard > 400:
            failure = {"reason": "too_many_steps"}
            break
        if ev["kind"] != "prompt":
            failure = {"reason": "duel_ended_before_entry", "entry": ei}
            break
        p = ev["prompt"]
        raw, err = prompt_choices(p)
        if err:
            failure = {"reason": "unsupported_prompt", "detail": err}
            break
        if p.get("player") != self_player:
            ch = _pref_choice(raw) or raw[0]
            session.respond(ch)
            ev = session.advance()
            continue
        te = entries[ei]
        hit, note = _match_entry(te, p, raw, spec, reserved,
                                 avoid_center=avoid_center)
        if hit is not None:
            session.respond(hit)
            steps.append({"entry": ei, "pt": p.get("name"),
                          "chosen": hit["label"], "note": note,
                          "template_prefix": te["prefix"],
                          "expected_codes": te.get("codes")})
            if note:
                adaptations.append({"entry": ei, "note": note,
                                    "chosen": hit["label"]})
            if extra_pool is not None and te["prefix"] == "spsummon" and \
                    te.get("code") in extra_pool:
                extra_pool[te["code"]] -= 1
                if extra_pool[te["code"]] <= 0:
                    del extra_pool[te["code"]]
            ev = session.advance()
            ei += 1
            continue
        if len(raw) == 1:
            session.respond(raw[0])
            ev = session.advance()
            continue
        dec = _decline_choice(p, raw)
        if dec is not None:
            declined.append({"pt": p.get("name"), "chosen": dec["label"],
                             "waiting_for": [te["pt"], te["prefix"]]})
            session.respond(dec)
            ev = session.advance()
            continue
        failure = {"reason": "expected_selection_not_found",
                   "entry": ei, "prompt": p.get("name"),
                   "expected": {"pt": te["pt"], "prefix": te["prefix"],
                                "codes": te.get("codes"),
                                "place": te.get("place")},
                   "available": [c["label"] for c in raw][:12]}
        break
    return {"status": "ok" if failure is None else "failed",
            "entries_total": len(entries), "entries_applied": ei,
            "steps": steps, "declined": declined[:20],
            "declined_count": len(declined), "adaptations": adaptations,
            "failure": failure, "ev": ev}


def template_goal_check(state):
    field = {c for c, _, _ in state["mzone"]}
    sz = {c for c, _, p in state["szone"] if (p & 8) == 0}
    hand = set(state["hand"])
    return {
        "field_targets": sorted(field & {50954680, 84815190}),
        "szone_targets": sorted(sz & {64491754, 24092792}),
        "hand_targets": sorted(hand & {56651978}),
        "full_endboard": ({50954680, 84815190} <= field and
                          {64491754, 24092792} <= sz and
                          56651978 in hand),
    }
