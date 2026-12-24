"""Measurable dimension vectors for virtual starters A-D (no weighted sum)."""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import matching as M

from . import contexts_v2 as CTX
from . import explore_v2 as EX
from . import patches
from . import role_v2 as R
from . import static_roles as SR
from . import starter_env as SE

DIMS = (
    "hand_count_needed", "hand_cost_kind", "normal_summon_cost",
    "extra_normal_cost", "deterministic_followup_steps",
    "searchable_targets", "targets_with_different_uses",
    "usable_field_value", "main_deck_targets_consumed",
    "extra_deck_resources_consumed", "target_remains_in_deck",
    "hopt_key_present", "actions_disabled_by_locks",
    "reuse_on_duplicate", "usable_after_another_starter",
    "retained_expansion_after_interruption",
)


def _demands(sem):
    out = []
    for e in sem.get("effects") or ():
        for d in e.get("demands") or ():
            out.append(d)
    return out


def _hand_cost_kind(sem):
    kinds = []
    for d in _demands(sem):
        alts = [d] if d.get("kind") != "cost_any" else \
            list(d.get("alternatives") or ())
        for dd in alts:
            if dd.get("kind") == "consume_zone" and \
                    "hand" in (dd.get("zones") or []):
                kinds.append("specific" if SR._filt_specific(
                    dd.get("filter") or {}) else "generic")
            elif dd.get("kind") == "consume_self":
                kinds.append("self")
    return sorted(set(kinds)) or ["none"]


def _search_stats(cid, deck, sem):
    st = CTX._base(deck, [cid])
    n = 0
    targets = set()
    for e in sem.get("effects") or ():
        for s in e.get("supplies") or ():
            if s.get("kind") not in ("search", "to_hand", "summon"):
                continue
            zones = s.get("zones") or []
            if not any(z in ("deck", "extra") for z in zones):
                continue
            filt = s.get("filter") or {}
            if not SR._filt_specific(filt):
                continue
            n += M.count_candidates(st, zones, s.get("owner") or "self",
                                    filt)
            for c in sorted(set(deck.get("main") or ()) |
                            set(deck.get("extra") or ())):
                if int(c) != cid and ID.match_filter(ID.identity(c), filt):
                    targets.add(int(c))
    uses = set()
    for c in targets:
        info = SR.static_info(c, deck)
        uses.add((info["has_search"], info["has_self_ss"],
                  info["has_send"], info["has_terminal"],
                  info["normal_summonable"], info["has_deck_ss"],
                  info["grave_usable"]))
    return n, len(uses), len(targets)


def _lock_effect(cid, sem, deck):
    locks = []
    for e in sem.get("effects") or ():
        locks.extend(e.get("locks") or ())
    if not locks:
        return 0
    st = CTX._base(deck, [cid, SE.SVIDS["NONARC_SS"], SE.SVIDS["NONARC"]])
    n0 = len(AC.enumerate_actions(st))
    st2 = CTX._base(deck, [cid, SE.SVIDS["NONARC_SS"], SE.SVIDS["NONARC"]])
    st2.locks.extend(dict(x) for x in locks)
    n1 = len(AC.enumerate_actions(st2))
    return max(0, n0 - n1)


def _dup_use(cid, deck):
    hand = [cid, cid]
    if SE.SVIDS["HANDCOST"] in (deck.get("main") or ()):
        hand.append(SE.SVIDS["HANDCOST"])
    st = CTX._base(deck, hand)
    res = EX.explore(st, depth=2, budget=100)
    for r in res.get("records") or ():
        tr = r.get("trace") or []
        if sum(1 for s in tr if s.get("cid") == cid) >= 2:
            return True
        for s in tr:
            if s.get("cid") != cid and cid in (
                    (s.get("added") or {}).get("grave_added") or ()):
                return True
        for s in tr:
            if s.get("cid") == cid and cid in (
                    (s.get("added") or {}).get("grave_added") or ()):
                return True
    return False


def vector(cid, deck, env, analysis=None):
    patches.install()
    sem = patches._semantics(cid)
    a = analysis or R.analyze_card(cid, deck, depth=3, budget=150)
    ctx = a.get("contexts") or {}
    s0 = ctx.get("S0_lone") or {}
    tr = s0.get("trace") or []
    types = [s.get("type") for s in tr]
    kinds = [s.get("type") for s in tr
             if s.get("cid") == cid]
    hand_n = 1 if (s0.get("effective") or s0.get("improves")) else (
        2 if (ctx.get("S1_filler") or {}).get("improves") else None)
    s_n, uses, ntargets = _search_stats(cid, deck, sem)
    cap = s0.get("capability") or {}
    consumed = set()
    for s in tr:
        for key in ("hand_added", "field_added", "grave_added"):
            for x in (s.get("added") or {}).get(key) or ():
                if x != cid:
                    consumed.add(x)
    sp = ctx.get("S_post_starter") or {}
    vec = {
        "hand_count_needed": hand_n,
        "hand_cost_kind": _hand_cost_kind(sem),
        "normal_summon_cost": ("normal_summon" in types or
                               "tribute_summon" in types),
        "extra_normal_cost": "extra_normal" in str(types),
        "deterministic_followup_steps": max(0, len(tr) - 1),
        "searchable_targets": s_n,
        "targets_with_different_uses": uses,
        "usable_field_value": len(cap.get("field_power") or ()),
        "main_deck_targets_consumed": len(consumed),
        "extra_deck_resources_consumed": sum(1 for x in types
                                             if x == "extra_summon"),
        "target_remains_in_deck": bool(ntargets > len(consumed)),
        "hopt_key_present": bool((a.get("static") or {}).get(
            "hopt_keys")),
        "actions_disabled_by_locks": _lock_effect(cid, sem, deck),
        "reuse_on_duplicate": _dup_use(cid, deck),
        "usable_after_another_starter": bool(sp.get("improves")),
        "retained_expansion_after_interruption": None,
    }
    return {"dimensions": vec,
            "missing": {"retained_expansion_after_interruption":
                        "interruption/negation not modeled"},
            "roles": a.get("roles")}
