"""Per-entity use tags extracted from realized traces."""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import identity as ID

from . import predicates as PR


USE_TAGS = (
    "independent_starter", "indirect_starter", "provides_field",
    "provides_material", "provides_search", "provides_hand_cost",
    "provides_specific_cost", "provides_activation_condition",
    "provides_reveal", "provides_grave_resource", "provides_extra_normal",
    "protects_other_resources", "provides_terminal", "provides_support",
    "backup_starter", "followup", "unused_but_useful",
    "no_legal_use_found", "blocked_by_conflict", "restricts",
)

_STARTER_KINDS = {"self_summon", "summon", "tokens", "extra_normal_summon"}
_ACCESS_KINDS = {"search", "to_hand", "send_to_grave"}
_TERMINAL_KINDS = {"interaction", "destroy", "banish", "steal", "to_deck",
                   "discard_effect", "trap_same_turn"}
_SUPPORT_KINDS = {"utility", "position", "recover", "equip", "overlay"}


def _eff(step):
    return (step.get("act") or {}).get("eff") or {}


def _kinds(eff):
    return {s.get("kind") for s in (eff.get("supplies") or ())}


def _demand_cond_match(d, ident):
    f = d.get("filter") or {}
    if not any(f.get(k) for k in ()):
        return False
    return ID.match_filter(ident, f)


def _record_uses(rec, uids):
    """Map uid -> set of tags realized in one record trace."""
    out = {u: set() for u in uids}
    trace = rec.get("trace") or []
    states = [st.get("state") for st in trace]
    prev_states = [st.get("state_before") for st in trace]
    for i, st in enumerate(trace):
        act = st.get("action") or {}
        eff = _eff(st)
        kinds = _kinds(eff)
        src = act.get("uid")
        if src in out:
            t = act.get("type")
            if t == "normal_summon":
                out[src].add("provides_field")
            if t in ("activate", "trigger"):
                if i == 0 and (kinds & (_STARTER_KINDS | _ACCESS_KINDS)):
                    if kinds & _STARTER_KINDS:
                        out[src].add("independent_starter")
                    elif kinds & _ACCESS_KINDS:
                        out[src].add("indirect_starter")
                if i > 0 and (kinds & _STARTER_KINDS):
                    out[src].add("provides_field")
                if kinds & {"search", "to_hand"}:
                    out[src].add("provides_search")
                if kinds & {"send_to_grave", "summon"}:
                    out[src].add("provides_grave_resource")
                if kinds & {"tokens"}:
                    out[src].add("provides_field")
                if kinds & {"extra_normal_summon"}:
                    out[src].add("provides_extra_normal")
                if kinds & _TERMINAL_KINDS:
                    out[src].add("provides_terminal")
                if kinds & _SUPPORT_KINDS:
                    out[src].add("provides_support")
                if kinds & {"interaction"}:
                    out[src].add("protects_other_resources")
                if eff.get("locks"):
                    out[src].add("restricts")
        for u in list(act.get("materials") or ()) + list(act.get("tributes") or ()):
            if u in out:
                out[u].add("provides_material")
        for m in (st.get("diff") or {}).get("moved") or ():
            u = m.get("uid")
            if u not in out:
                continue
            if m.get("from") == "hand" and m.get("to") == "grave" and \
                    src != u:
                filt = {}
                for d in eff.get("demands") or ():
                    if d.get("kind") in ("consume_zone", "cost_any"):
                        filt = d.get("filter") or {}
                ident = ID.identity(m.get("cid"))
                if any(filt.get(k) for k in ("type_groups", "race_groups",
                                             "attr_groups", "setcodes",
                                             "setcards", "codes",
                                             "not_codes", "level_min",
                                             "level_max", "level_eq")):
                    if ID.match_filter(ident, filt):
                        out[u].add("provides_specific_cost")
                    else:
                        out[u].add("provides_hand_cost")
                else:
                    out[u].add("provides_hand_cost")
            if m.get("prov") in ("sent", "discarded") and m.get("to") == \
                    "grave" and m.get("from") == "deck":
                pass
        # non-consuming condition / reveal providers
        for d in eff.get("demands") or ():
            if d.get("kind") not in ("have_zone", "target_zone"):
                continue
            zones = d.get("zones") or ["hand"]
            filt = d.get("filter") or {}
            if not any(filt.get(k) for k in (
                    "type_groups", "race_groups", "attr_groups", "setcards",
                    "codes", "not_codes", "level_min", "level_max")):
                continue
            for u in out:
                if u == src:
                    continue
                pre = prev_states[i]
                if pre is None:
                    continue
                zone = _zone_of(pre, u)
                if zone in zones and ID.match_filter(
                        ID.identity(_cid_of(pre, u) or 0), filt):
                    desc = ID.identity(_cid_of(pre, u) or 0).get("desc") or ""
                    tag = "provides_reveal" if any(
                        w in desc for w in ("展示", "给人观看", "观看")) else \
                        "provides_activation_condition"
                    out[u].add(tag)
    for u in out:
        if states and states[-1] is not None and _in_hand(states[-1], u):
            if _hand_can_act(states[-1], u):
                out[u].add("followup")
    return out


def _zone_of(state, uid):
    for z in ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
              "removed"):
        for x in getattr(state, z):
            if x["uid"] == uid:
                return z
    return None


def _cid_of(state, uid):
    for z in ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
              "removed"):
        for x in getattr(state, z):
            if x["uid"] == uid:
                return x["cid"]
    return None


def _in_hand(state, uid):
    return any(x["uid"] == uid for x in state.hand)


def _hand_can_act(state, uid):
    for a in AC.enumerate_actions(state):
        if a.get("inst_uid") == uid or uid in (a.get("uids") or ()):
            return True
    return False
