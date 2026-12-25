"""Shared record builder for R25.7 real-engine cases."""
from experiments.circular_v2.r257 import engine_lab as EL, events as EV, paths as P

FILL = 89631139
CASES = P.OUT / "cases"

BRIEF = ("chain_activate", "chain_solved", "chain_negated", "chain_disabled",
         "chain_end", "move", "summoning", "summoned", "spsummoning",
         "spsummoned", "draw", "pay_lp", "damage", "recover", "lpupdate",
         "attack", "battle", "win", "set", "pos_change", "attack_disabled",
         "field_disabled")


def make_deck(main, extra=()):
    m = list(main)
    while len(m) < 40:
        m.append(FILL)
    return {"main": m[:40], "extra": list(extra), "side": []}


def _zone_brief(zp):
    out = {}
    for k in ("hand", "mzone", "szone", "grave", "banished", "extra",
              "extra_faceup"):
        v = zp.get(k) or []
        if v and isinstance(v[0], dict):
            out[k] = [{"code": e.get("code"), "position": e.get("position"),
                       "overlays": e.get("overlays") or []} for e in v]
        else:
            out[k] = list(v)
    return out


def summarize(snap):
    if not snap:
        return None
    return {"lp": snap.get("lp"), "deck_counts": snap.get("deck_counts"),
            "turn": snap.get("turn"), "phase": snap.get("phase"),
            "turn_player": snap.get("turn_player"),
            "zones": {p: _zone_brief((snap.get("zones") or {}).get(p) or {})
                      for p in ("0", "1")},
            "atkdef": snap.get("atkdef"), "chain": snap.get("chain")}


def _counts(zones):
    return {p: {k: len(v) for k, v in zones[p].items()} for p in zones}


def state_delta(init, final):
    a, b = summarize(init), summarize(final)
    if not a or not b:
        return None
    ca, cb = _counts(a["zones"]), _counts(b["zones"])
    return {"lp": [b["lp"][i] - a["lp"][i] for i in (0, 1)],
            "zone_count_delta": {p: {k: cb[p][k] - ca[p][k]
                                     for k in cb[p] if cb[p][k] != ca[p][k]}
                                 for p in ("0", "1")}}


def brief_events(events):
    out = []
    for e in events or ():
        if e.get("kind") not in BRIEF:
            continue
        item = {"kind": e.get("kind")}
        for k in ("code", "controller", "desc_code", "player", "count",
                  "amount", "from", "to", "reason"):
            if k in e and e.get(k) is not None:
                item[k] = e[k]
        out.append(item)
    return out


def build_record(name, title, question, res, inputs, prediction,
                 unexpressible=(), classification=()):
    ev = res.get("events") or []
    return {
        "name": name, "title": title, "question": question, "inputs": inputs,
        "initial_state": summarize(res.get("initial_state")),
        "final_state": summarize(res.get("state")),
        "state_delta": state_delta(res.get("initial_state"), res.get("state")),
        "script": inputs.get("script"),
        "trace": res.get("trace"),
        "events_brief": brief_events(ev),
        "event_counts": EV.summarize(EV.normalize(ev))["counts"],
        "negations": EV.classify_negations(ev),
        "math_prediction": prediction, "checks": {},
        "engine_verification": False,
        "unexpressible_parts": list(unexpressible),
        "classification": list(classification),
        "ok": res.get("ok"), "error": res.get("error"),
        "unused_script": res.get("unused_script"),
        "core_errors": res.get("core_errors"),
    }


def run_spec(name, title, question, deck, hand, script, check_fn, prediction,
             unexpressible=(), classification=(), **kw):
    script = script or []
    res = EL.run_scenario(deck, hand, script=script, label=name, **kw)
    inputs = {"hand": list(hand), "opp_hand": list(kw.get("opp_hand") or ()),
              "opp_mzone": [dict(e) for e in kw.get("opp_mzone") or ()],
              "opp_szone": [dict(e) for e in kw.get("opp_szone") or ()],
              "mzone": [dict(e) for e in kw.get("mzone") or ()],
              "szone": [dict(e) for e in kw.get("szone") or ()],
              "grave": list(kw.get("grave") or ()),
              "opp_grave": list(kw.get("opp_grave") or ()),
              "lp": kw.get("lp"), "opp_lp": kw.get("opp_lp"), "script": script}
    rec = build_record(name, title, question, res, inputs, prediction,
                       unexpressible, classification)
    checks = dict(check_fn(res, rec) or {}) if check_fn else {}
    rec["checks"] = checks
    rec["engine_verification"] = bool(checks) and all(checks.values())
    P.write_json(CASES / (name + ".json"), rec)
    return res, rec


def labels0(res):
    for t in res.get("trace") or ():
        if t.get("prompt") == "SELECT_IDLECMD":
            return t.get("labels") or []
    return []


def kinds(labels):
    out = {}
    for lab in labels:
        k = str(lab).split(":")[0]
        out[k] = out.get(k, 0) + 1
    return out


def damage_total(res):
    return sum(int(e.get("amount") or 0) for e in res.get("events") or ()
               if e.get("kind") == "damage")


def win_players(res):
    return sorted({e.get("player") for e in res.get("events") or ()
                   if e.get("kind") == "win"})
