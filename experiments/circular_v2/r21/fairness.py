"""Public-information lockstep tests for the R21 online policy.

Two hidden worlds with identical visible state must produce identical policy
actions (same policy seed, library and budgets) until an observable
difference appears. Covers draws, searches, shuffles, random selection,
opponent windows, mid-combo decisions and attack declarations.
"""
import copy
import json
import time
from collections import Counter

from ..r16 import decks
from ..r16.policy import policy_decline
from ..r16.search_core import _do
from ..r16.turns import prefix_to_turn
from ..r17.arena import ArenaRunner
from ..r17.backend import activate_core, shared_corpus_instance
from ..r19 import fairness as F
from . import library as L
from . import paths
from . import policy as POL


def swap_unseen_deck(spec, i=6, j=7):
    s2 = copy.deepcopy(spec)
    if i < len(s2["deck"]) and j < len(s2["deck"]):
        s2["deck"][i], s2["deck"][j] = s2["deck"][j], s2["deck"][i]
    return s2


def swap_opp_hidden(spec, i=0, j=39):
    s2 = copy.deepcopy(spec)
    od = s2["opp_deck"]
    od[i], od[j] = od[j], od[i]
    return s2


def swap_extra_hidden(spec, i=0, j=-1):
    s2 = copy.deepcopy(spec)
    ex = s2["extra"]
    if len(ex) > 1:
        ex[i], ex[j] = ex[j], ex[i]
    return s2


def hidden_worlds(spec, kind="deck"):
    if kind == "deck":
        return spec, swap_unseen_deck(spec)
    if kind == "opp":
        return spec, swap_opp_hidden(spec)
    if kind == "extra":
        return spec, swap_extra_hidden(spec)
    if kind == "deck_opp":
        return swap_opp_hidden(spec), swap_unseen_deck(spec)
    raise ValueError(kind)


def norm_action_label(label):
    """Visible action identity; ignores hand/extra entity index."""
    if not label:
        return ""
    p = label.split(":")
    pref = p[0]
    if pref in ("select", "select_sum") and len(p) >= 4:
        return ":".join([pref, p[1], p[2]])
    if pref in ("spsummon", "summon", "mset", "sset", "reposition"):
        return ":".join(p[:3])
    if pref == "activate":
        desc = next((x for x in p if x.startswith("d")), "")
        return ":".join([pref, p[1] if len(p) > 1 else "", desc])
    if pref == "chain":
        desc = next((x for x in p if x.startswith("d")), "")
        return ":".join([pref, p[2] if len(p) > 2 else "", desc])
    return label


def canonical_obs(obs, viewer=1):
    """Canonical public observation: own hand/extra order is not visible state."""
    if not obs:
        return obs
    o = copy.deepcopy(obs)
    z = o.get("zones") or {}
    for p in ("0", "1"):
        zp = z.get(p)
        if not zp:
            continue
        hand = zp.get("hand") or []
        if p == str(viewer):
            hand = sorted(hand, key=lambda c: (int(c.get("code", 0)),
                                                c.get("position", 0)))
        else:
            hand = sorted(hand, key=lambda c: (c.get("position") or 0))
        extra = zp.get("extra") or []
        if p == str(viewer):
            extra = sorted(extra, key=lambda c: int(c.get("code", 0)))
        else:
            extra = sorted(extra, key=lambda c: c.get("sequence") or 0)
        for arr in (hand, extra):
            for i, c in enumerate(arr):
                if isinstance(c, dict):
                    c["sequence"] = i
        zp["hand"], zp["extra"] = hand, extra
    o["sm_digest"] = obs.get("sm_digest")
    return o


def public_digest(obs, viewer=1):
    return paths.sha_obj(canonical_obs(obs, viewer))


def _views_identity(sp, views):
    return (sp.get("name"),
            [(norm_action_label(v.get("label")),
              len(v.get("cards") or [])) for v in views])


def lockstep_run(spec_a, spec_b, prefix_a, prefix_b, library, viewer=1,
                 policy_seed=0, selection="coverage", corpus=None,
                 max_steps=120, policy_a=None, policy_b=None,
                 tactic_stats=None, tactic_mass_a=None, tactic_mass_b=None):
    """Run two worlds in lockstep; report first observable difference."""
    corpus = corpus or shared_corpus_instance()
    ra = ArenaRunner(spec_a, mode="v2", corpus=corpus, extended=True,
                     prefix=prefix_a, stop_gc=True)
    rb = ArenaRunner(spec_b, mode="v2", corpus=corpus, extended=True,
                     prefix=prefix_b, stop_gc=True)
    pa = policy_a or POL.PublicPolicy(
        library, selection=selection, tactic_stats=tactic_stats,
        tactic_mass=tactic_mass_a, policy_seed=policy_seed, viewer=viewer)
    pb = policy_b or POL.PublicPolicy(
        library, selection=selection, tactic_stats=tactic_stats,
        tactic_mass=tactic_mass_b, policy_seed=policy_seed, viewer=viewer)
    pa.set_deck(*_spec_counts(spec_a))
    pb.set_deck(*_spec_counts(spec_b))
    out = {"steps_compared": 0, "actions_compared": 0,
           "action_mismatches": [], "first_observable_diff": None,
           "final_status": None, "policy_a_matched": [],
           "policy_b_matched": [], "prompts_seen": []}
    hist_a, hist_b = [], []

    def act(r):
        activate_core(r.session.core)

    try:
        for step in range(max_steps):
            act(ra)
            win_a = ra.win_info()
            kind_a = ra.ev.get("kind")
            act(rb)
            win_b = rb.win_info()
            kind_b = rb.ev.get("kind")
            if win_a or win_b:
                out["final_status"] = "win"
                break
            if kind_a != "prompt" or kind_b != "prompt":
                out["final_status"] = "end"
                break
            act(ra)
            p_a = ra.prompt()
            act(rb)
            p_b = rb.prompt()
            act(ra)
            legal_a, _ = ra.legal(p_a)
            act(rb)
            legal_b, _ = rb.legal(p_b)
            if p_a.get("player") != viewer or p_b.get("player") != viewer:
                if p_a.get("player") != p_b.get("player"):
                    out["first_observable_diff"] = {
                        "step": step, "reason": "prompt_player"}
                    break
                for r_, p_, legal_, hist_ in ((ra, p_a, legal_a, hist_a),
                                              (rb, p_b, legal_b, hist_b)):
                    act(r_)
                    ch = policy_decline(r_, p_, legal_) or legal_[0]
                    entry, retry = _do(r_, ch, p_)
                    if retry:
                        break
                    hist_.append({"pt": p_.get("name"),
                                  "label": ch.get("label"),
                                  "player": p_.get("player")})
                out["steps_compared"] += 1
                continue
            act(ra)
            obs_a = F.public_observation_strict(ra.snapshot2(), viewer)
            act(rb)
            obs_b = F.public_observation_strict(rb.snapshot2(), viewer)
            da = public_digest(obs_a, viewer)
            db = public_digest(obs_b, viewer)
            sp_a, views_a, orig_a = F.sanitize_prompt_legal(p_a, legal_a, viewer)
            sp_b, views_b, orig_b = F.sanitize_prompt_legal(p_b, legal_b, viewer)
            ia = _views_identity(sp_a, views_a)
            ib = _views_identity(sp_b, views_b)
            same_obs = da == db
            same_views = ia == ib
            out["prompts_seen"].append(p_a.get("name"))
            if not same_obs or not same_views:
                out["first_observable_diff"] = {
                    "step": step, "prompt": p_a.get("name"),
                    "public_digest_equal": same_obs,
                    "masked_views_equal": same_views}
                break
            ra_choice = pa.choose(obs_a, sp_a, views_a, orig_a, hist_a)
            rb_choice = pb.choose(obs_b, sp_b, views_b, orig_b, hist_b)
            la = norm_action_label(
                views_a[ra_choice["view_index"]].get("label"))
            lb = norm_action_label(
                views_b[rb_choice["view_index"]].get("label"))
            out["steps_compared"] += 1
            out["actions_compared"] += 1
            if la != lb:
                out["action_mismatches"].append({
                    "step": step, "prompt": p_a.get("name"),
                    "a": la, "b": lb, "kind_a": ra_choice.get("kind"),
                    "kind_b": rb_choice.get("kind")})
                break
            ch_a = legal_a[orig_a[ra_choice["view_index"]]]
            ch_b = legal_b[orig_b[rb_choice["view_index"]]]
            act(ra)
            ea, retry_a = _do(ra, ch_a, p_a)
            act(rb)
            eb, retry_b = _do(rb, ch_b, p_b)
            if retry_a or retry_b:
                out["final_status"] = "retry"
                break
            hist_a.append({"pt": p_a.get("name"), "label": ch_a.get("label"),
                           "masked": la, "player": viewer})
            hist_b.append({"pt": p_b.get("name"), "label": ch_b.get("label"),
                           "masked": lb, "player": viewer})
        else:
            out["final_status"] = "max_steps"
    finally:
        out["policy_a_matched"] = list(pa.memory.get("matched_ids") or [])
        out["policy_b_matched"] = list(pb.memory.get("matched_ids") or [])
        out["policy_a_switches"] = pa.memory.get("switches", 0)
        out["policy_b_switches"] = pb.memory.get("switches", 0)
        out["matched_equal"] = (out["policy_a_matched"] ==
                                out["policy_b_matched"])
        ra.close()
        rb.close()
    out["leak_free"] = (len(out["action_mismatches"]) == 0 and
                        out.get("matched_equal", True))
    return out


def _spec_counts(spec):
    return (Counter(int(x) for x in spec.get("deck") or []),
            Counter(int(x) for x in spec.get("extra") or []))


def _route_prompt_prefixes(spec, route, viewer=1, corpus=None):
    """Return prefixes (as route label entries) before first own prompts."""
    corpus = corpus or shared_corpus_instance()
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=(), stop_gc=True)
    picks = {}
    pref = []
    try:
        for idx, ent in enumerate(route):
            if r.win_info() or r.ev.get("kind") != "prompt":
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                break
            if p.get("player") == viewer:
                name = p.get("name")
                if name and name not in picks:
                    picks[name] = list(pref)
            ch = F._match_choice(legal, ent.get("label"))
            if ch is None:
                break
            entry, retry = _do(r, ch, p)
            if retry:
                break
            pref.append(entry)
    finally:
        r.close()
    return picks


def replay_prefix_labels(spec, entries, viewer=1, corpus=None):
    """Replay a public label prefix on another world, refreshing prompt hashes."""
    corpus = corpus or shared_corpus_instance()
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=(), stop_gc=True)
    out = []
    try:
        for ent in entries:
            if r.win_info() or r.ev.get("kind") != "prompt":
                return None
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                return None
            ch = F._match_choice(legal, ent.get("label"))
            if ch is None:
                return None
            entry, retry = _do(r, ch, p)
            if retry:
                return None
            out.append(entry)
        return out
    finally:
        r.close()


def run_lockstep_matrix(workers=1, library_path=None):
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    lib = L.load_library(library_path) if library_path else L.load_library()
    stats = L.empirical_stats_from_audit()
    deck = str(paths.ROOT / "experiments/circular_v2/r19_results/decks/"
               "yaosheng_r19_free.ydk")
    opp = str(paths.ROOT / "experiments/circular_v2/r5_decks/原神.ydk")
    dc, ec = L.deck_counts(deck)
    mass = L.tactic_masses(lib, dc, ec)
    cases = []
    for seed in (5010, 5011, 5019, 5027):
        spec, meta = decks.build_initial_state(deck, opp, seed=seed,
                                               self_player=1)
        root = prefix_to_turn(spec, player=1, corpus=corpus).get(
            "prefix") or []
        for kind in ("deck", "opp", "extra"):
            sa, sb = hidden_worlds(spec, kind)
            rb = prefix_to_turn(sb, player=1, corpus=corpus).get(
                "prefix") or []
            res = lockstep_run(sa, sb, root, rb, lib, policy_seed=7,
                               selection="coverage", corpus=corpus,
                               max_steps=160, tactic_stats=stats,
                               tactic_mass_a=mass, tactic_mass_b=mass)
            res.update({"case": f"full_turn_seed{seed}_{kind}", "seed": seed,
                        "swap": kind, "mode": "full_turn"})
            cases.append(res)
    for ref_seed in (5010,):
        spec, meta = decks.build_initial_state(deck, opp, seed=ref_seed,
                                               self_player=1)
        root = prefix_to_turn(spec, player=1, corpus=corpus).get(
            "prefix") or []
        libm = L.match_tactics([int(x) for x in meta[
            "expected_self_opening"]] + [int(meta["expected_next_draw_self"])],
            dc, ec, lib)
        if not libm:
            continue
        pol = POL.PublicPolicy(libm, selection="coverage", tactic_mass=mass)
        pol.set_deck(dc, ec)
        run = POL.run_public_policy(spec, prefix=root, viewer=1,
                                    library=libm, selection="coverage",
                                    tactic_mass=mass, corpus=corpus,
                                    policy=pol)
        route = run.get("route") or []
        picks = _route_prompt_prefixes(spec, route, viewer=1, corpus=corpus)
        for pname, pref_labels in picks.items():
            for kind in ("deck", "opp"):
                sa, sb = hidden_worlds(spec, kind)
                pref_a = replay_prefix_labels(sa, pref_labels, viewer=1,
                                              corpus=corpus)
                pref_b = replay_prefix_labels(sb, pref_labels, viewer=1,
                                              corpus=corpus)
                if pref_a is None or pref_b is None:
                    continue
                res = lockstep_run(sa, sb, pref_a, pref_b, lib,
                                   policy_seed=11, selection="coverage",
                                   corpus=corpus, max_steps=60,
                                   tactic_stats=stats, tactic_mass_a=mass,
                                   tactic_mass_b=mass)
                res.update({"case": f"mid_{pname}_{kind}",
                            "prefix_len": len(pref_a), "prompt": pname,
                            "swap": kind, "mode": "mid_route"})
                cases.append(res)
    n = len(cases)
    prompt_cov = sorted({c.get("prompt") for c in cases
                         if c.get("prompt")})
    prompts_seen = sorted({p for c in cases for p in c.get("prompts_seen", [])})
    summary = {
        "cases": n,
        "leak_free_cases": sum(1 for c in cases if c["leak_free"]),
        "action_mismatches": sum(len(c.get("action_mismatches") or [])
                                 for c in cases),
        "total_actions_compared": sum(c.get("actions_compared", 0)
                                      for c in cases),
        "total_steps_compared": sum(c.get("steps_compared", 0)
                                    for c in cases),
        "cases_with_observable_diff": sum(
            1 for c in cases if c.get("first_observable_diff")),
        "prompt_coverage": prompt_cov,
        "prompts_seen": prompts_seen,
        "seed": 7,
        "policy_version": POL.POLICY_VERSION,
        "note": ("two live ArenaRunners are activated per core before every "
                 "operation; observations/legal views are canonicalised over "
                 "non-observable hand/extra order"),
    }
    out = {"summary": summary, "cases": cases,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "fairness_lockstep_r21.json", out)
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--library", default=None)
    a = p.parse_args(argv)
    out = run_lockstep_matrix(library_path=a.library)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
