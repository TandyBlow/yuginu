"""5-card hand probability metrics for real decks (exact + sampling)."""
import math

from experiments.circular_v2.r231 import patches, static_roles as SR

from . import capability_set as CS
from . import paths
from .probability_base import (alpha_beta_model, comb, multiset_iter,
                               p_hand, sample_hands, sampler_check,
                               verify_small, wilson_ci)
from .virtual_scenarios import USER_HAND_SPECS

DECKS = ("zhanji", "yaosheng", "hero", "icebarrier_built", "fiendsmith",
         "labrynth", "floowandereeze_built", "dogmatika", "vs")


def hand_interaction(cid):
    try:
        cs = patches._semantics(int(cid))
    except Exception:
        return False
    kinds = CS.PR.INTERACTION_KINDS
    for e in cs.get("effects") or ():
        sup = {s.get("kind") for s in e.get("supplies") or ()}
        if "hand" in (e.get("zones") or []) and (sup & kinds):
            return True
        if e.get("trigger_like") and (sup & kinds):
            return True
    return False


STARTER_KINDS = {"self_summon", "summon", "search", "to_hand", "tokens",
                 "extra_normal_summon"}
FIELD_REQ_KINDS = {"have_zone", "target_zone"}
FIELD_REQ_CONDS = {"field_nonempty", "field_has_arch"}


def static_roles_for_deck(deck, solver=None, depth=2, budget=60):
    main = list(deck.get("main") or [])
    cids = sorted(set(main))
    starters, cond, ns_starters, extenders, handtraps, grave = [], [], [],         [], [], []
    hopt = {}
    for cid in cids:
        try:
            cs = patches._semantics(cid)
        except Exception:
            continue
        effs = cs.get("effects") or ()
        info = SR.static_info(cid)
        is_starter = is_cond = is_ns = is_ext = False
        for e in effs:
            kinds = {x.get("kind") for x in e.get("supplies") or ()}
            if not (kinds & STARTER_KINDS):
                continue
            zones = e.get("zones") or []
            if e.get("trigger_like"):
                if "SUMMON_SUCCESS" in (e.get("trigger_events") or ()) and                         "hand" not in zones:
                    is_ns = True
                    is_starter = True
                continue
            if "hand" not in zones:
                continue
            needs_field = any(d.get("kind") in FIELD_REQ_KINDS and
                              "mzone" in (d.get("zones") or ())
                              for d in e.get("demands") or ()) or any(
                c.get("kind") in FIELD_REQ_CONDS
                for c in e.get("conditions") or ())
            needs_hand = any(d.get("kind") == "have_zone" and
                             "hand" in (d.get("zones") or ())
                             for d in e.get("demands") or ())
            if needs_field or needs_hand:
                is_cond = True
                is_ext = True
            else:
                is_starter = True
            if "self_summon" in kinds:
                is_ext = True
        if is_starter:
            starters.append(cid)
        elif is_cond:
            cond.append(cid)
        if is_ns:
            ns_starters.append(cid)
        if is_ext:
            extenders.append(cid)
        if hand_interaction(cid):
            handtraps.append(cid)
        if any("grave" in (e.get("zones") or []) and
               (e.get("active") or e.get("trigger_like")) for e in effs):
            grave.append(cid)
        for hk in info.get("hopt_keys") or ():
            hopt.setdefault(hk, set()).add(cid)
    hopt_groups = [sorted(v) for v in hopt.values()]
    both = sorted(set(starters) & set(extenders))
    return {"cids": cids, "starter": starters, "conditional_starters": cond,
            "ns_starters": ns_starters, "extender": extenders,
            "handtrap": handtraps, "grave_usable": grave,
            "hopt_groups": hopt_groups, "starter_and_extender": both}


def exact_metrics(main, roles):
    counts = {}
    for c in main:
        counts[int(c)] = counts.get(int(c), 0) + 1
    N = len(main)
    S, E, HT, G = (set(roles["starter"]), set(roles["extender"]),
                   set(roles["handtrap"]), set(roles["grave_usable"]))
    SU = S | set(roles.get("conditional_starters") or ())
    NS = set(roles.get("ns_starters") or ())
    hg = [set(g) for g in roles["hopt_groups"] if len(g) >= 1]
    acc = {"any_starter_lower": 0, "any_starter_upper": 0,
           "two_starters": 0, "ns_contention_proxy": 0,
           "hopt_conflict": 0, "starter_and_extender": 0,
           "any_handtrap": 0, "grind_any": 0}
    ht_dist = [0] * 6
    st_dist = [0] * 6
    total = comb(N, 5)
    for h in multiset_iter(counts, 5):
        w = 1
        for c, k in h.items():
            w *= comb(counts[c], k)
        cids = [c for c, k in h.items() for _ in range(k)]
        n_st = sum(1 for c in cids if c in S)
        n_ht = sum(1 for c in cids if c in HT)
        n_e = sum(1 for c in cids if c in E)
        acc["any_starter_lower"] += w * (n_st >= 1)
        acc["any_starter_upper"] += w * any(c in SU for c in cids)
        acc["two_starters"] += w * (n_st >= 2)
        acc["ns_contention_proxy"] += w * (sum(1 for c in cids
                                               if c in NS) >= 2)
        hc = False
        for g in hg:
            if sum(1 for c in cids if c in g) >= 2:
                hc = True
        acc["hopt_conflict"] += w * hc
        acc["starter_and_extender"] += w * (n_st >= 1 and n_e >= 1)
        acc["any_handtrap"] += w * (n_ht >= 1)
        acc["grind_any"] += w * any(c in G for c in cids)
        ht_dist[n_ht] += w
        st_dist[n_st] += w
    out = {k: round(v / total, 6) for k, v in acc.items()}
    out["handtrap_count_dist"] = [round(x / total, 6) for x in ht_dist]
    out["starter_count_dist"] = [round(x / total, 6) for x in st_dist]
    out["total_multisets"] = sum(1 for _ in multiset_iter(counts, 5))
    out["sum_handtrap_dist"] = round(sum(ht_dist) / total, 9)
    return out


def run():
    from experiments.circular_v2.r231 import decks as DK
    from . import solver as SV
    out = {"schema": "r24_probability_v1", "small_deck_verify": verify_small(),
           "exact": {}, "sampler_checks": {},
           "virtual_user_hands": list(USER_HAND_SPECS),
           "deck_alpha_beta": alpha_beta_model()}
    sv = SV.Solver(choice_cap=1)
    for name in DECKS:
        try:
            deck = DK.load_deck(name)
        except Exception as exc:
            out["exact"][name] = {"error": repr(exc)}
            continue
        roles = static_roles_for_deck(deck)
        ex = exact_metrics(deck["main"], roles)
        out["exact"][name] = {
            "roles": {k: (sorted(v) if isinstance(v, set) else v)
                      for k, v in roles.items() if k != "cids"},
            "metrics": ex}
        out["sampler_checks"][name] = sampler_check(deck["main"], roles)
    paths.write_json(paths.OUT / "hand_probability_r24.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print("verify", d["small_deck_verify"])
    for k, v in d["exact"].items():
        m = v.get("metrics") or {}
        r = v.get("roles") or {}
        print(k, "starter", len(r.get("starter", [])), "cond",
              len(r.get("conditional_starters", [])), "ext",
              len(r.get("extender", [])), "ht",
              len(r.get("handtrap", [])),
              "p_st", m.get("any_starter_lower"),
              m.get("any_starter_upper"), "p_2st",
              m.get("two_starters"), "p_hopt", m.get("hopt_conflict"),
              "p_ht", m.get("any_handtrap"))
    print("alpha/beta", d["deck_alpha_beta"])
