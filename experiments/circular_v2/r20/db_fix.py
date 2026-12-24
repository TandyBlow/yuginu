"""Fix R19 tactic extraction defects: initial-draw double count and role double count."""
import copy
import hashlib
import json
from collections import Counter

from ..r19 import fairness as F
from ..r19 import optimizer as OPT
from ..r19 import paths as P19
from ..r19 import tactic_extract as TE
from ..r19 import tactic_trace as TT
from ..r19 import validate_r18_core as C
from ..r17.backend import shared_corpus_instance
from . import paths


def own_hand_multiset(trace, viewer=1, hand_size=6):
    """Root hand plus the first turn draw only; initial deal is not re-added."""
    root = trace.get("root_snap") or {}
    hand = Counter()
    for c in (root.get("zones", {}).get(str(viewer), {}).get("hand") or []):
        if c.get("code"):
            hand[int(c["code"])] += 1
    root_n = sum(hand.values())
    if root_n >= hand_size:
        return hand
    first_own = trace.get("first_own_idx") or 0
    root_codes = set(hand)
    for step, e in trace.get("events") or []:
        if e.get("kind") != "draw" or e.get("player") != viewer:
            continue
        if step < first_own:
            continue
        codes = [int(x) for x in (e.get("codes") or [])]
        # initial five-card deal is already present in root_snap
        if step == 0 and int(e.get("count", 0)) >= 5 and set(codes) <= root_codes:
            continue
        for c in codes:
            hand[c] += 1
        break
    return hand


def removal_experiment(spec, route, trace, viewer=1, corpus=None,
                       max_trials=20):
    """Counterfactual hand removal with corrected opening-hand multiset."""
    init = own_hand_multiset(trace, viewer)
    trials = {}
    min_spec_plan = {}
    filler_for = {}
    ran = [0]
    for code, h in sorted(init.items()):
        positions = TE._hand_positions(spec, code)
        if len(positions) < h:
            trials[str(code)] = {"error": "positions_not_found",
                                 "hand_count": h, "positions": positions}
            continue
        filler = TE._pick_filler(spec, code)
        filler_for[code] = filler
        res = []
        for k in range(1, h + 1):
            if ran[0] >= max_trials:
                break
            ran[0] += 1
            s2 = TE._replace_hand(spec, {code: positions[:k]}, {code: filler})
            rr = F.semantic_replay(s2, route, viewer, corpus=corpus,
                                   flexible_hand=True)
            res.append({"removed": k, "ok": bool(rr.get("ok")),
                        "reason": rr.get("reason"),
                        "diverged_at": rr.get("diverged_at")})
        ok_ks = [x["removed"] for x in res if x["ok"]]
        removable = max(ok_ks) if ok_ks else 0
        required = h - removable
        trials[str(code)] = {
            "code": code, "name": TE.decks.card_name(code),
            "hand_count": h, "filler": filler,
            "removal_trials": res, "max_removable": removable,
            "required_count": required}
        if removable > 0:
            min_spec_plan[code] = positions[:removable]
    if min_spec_plan:
        fill_map = {c: filler_for.get(c, TE.FALLBACK_FILLERS[0])
                    for c in min_spec_plan}
        s_min = TE._replace_hand(spec, min_spec_plan, fill_map)
        rr = F.semantic_replay(s_min, route, viewer, corpus=corpus,
                               flexible_hand=True)
        verify = {"ok": bool(rr.get("ok")), "reason": rr.get("reason")}
    else:
        verify = {"ok": None, "reason": "no_removal_succeeded"}
    hand_min = {int(c): int(v["required_count"])
                for c, v in trials.items()
                if "required_count" in v and v["required_count"] > 0}
    return {"hand_min": hand_min, "trials": trials,
            "minimal_replay": verify}


def fix_roles(clause, resources):
    """A hand card that is already hand_min must not be required again as a generic cost."""
    hm = {int(k): int(v) for k, v in (clause.get("hand_min") or {}).items()}
    old_roles = list(clause.get("hand_roles") or [])
    gcs = list(resources.get("generic_costs") or [])
    new_roles = []
    for i, gc in enumerate(gcs):
        role = old_roles[i] if i < len(old_roles) else {
            "need": int(gc.get("need", 1)),
            "eligible": sorted(int(x) for x in
                               ((gc.get("predicate") or {}).get(
                                   "eligible_observed") or []))}
        need = int(role.get("need", gc.get("need", 1)))
        chosen = [int(c) for c in (gc.get("chosen_codes") or [])]
        covered = min(need, sum(1 for c in chosen if hm.get(c, 0) > 0))
        left = need - covered
        if left > 0:
            new_roles.append(dict(role, need=left))
    if len(old_roles) > len(gcs):
        new_roles.extend(old_roles[len(gcs):])
    return new_roles


def tactic_signature(t):
    cl = (t.get("clauses") or [t])[0]
    blob = {
        "hand_min": sorted((int(k), int(v))
                           for k, v in (cl.get("hand_min") or {}).items()),
        "roles": [(g.get("need"), g.get("any"),
                   sorted(int(x) for x in (g.get("eligible") or [])))
                  for g in (cl.get("hand_roles") or [])],
        "deck_min": sorted((int(k), int(v))
                           for k, v in (cl.get("deck_min") or {}).items()),
        "extra_min": sorted((int(k), int(v))
                            for k, v in (cl.get("extra_min") or {}).items()),
    }
    raw = json.dumps(blob, sort_keys=True).encode()
    return hashlib.sha1(raw).hexdigest()[:16]


def build_fixed_db(tactics=None, corpus=None, recompute_affected=True):
    corpus = corpus or shared_corpus_instance()
    if tactics is None:
        tactics = P19.read_json(P19.OUT / "tactics_db_refined.json")["tactics"]
    out, diffs = [], []
    cases = {c["case_id"]: c for c in C.load_cases()}
    for t in copy.deepcopy(tactics):
        if not t.get("ok"):
            out.append(t)
            continue
        before_hm = dict(t.get("hand_min") or {})
        before_roles = copy.deepcopy(t.get("hand_roles") or [])
        trials = (t.get("hand_requirement_experiment") or {}).get("trials") or {}
        hsum = sum(v.get("hand_count", 0) for v in trials.values())
        errs = sum(1 for v in trials.values() if "error" in v)
        affected = (t.get("plan", {}).get("root_prefix_len") == 0 or
                    (trials and (hsum != 6 or errs)))
        if affected and recompute_affected:
            case = cases.get(t.get("case_id"))
            route = (t.get("plan") or {}).get("route") or []
            if case and route:
                spec, _meta, _prefix = C.prepare(case, corpus)
                trace = TT.trace_route(spec, route, viewer=1, corpus=corpus)
                if trace.get("ok"):
                    hr = removal_experiment(spec, route, trace, 1, corpus)
                    t["hand_requirement_experiment"] = hr
                    t["hand_min"] = dict(hr["hand_min"])
                    cl = (t.get("clauses") or [t])[0]
                    cl["hand_min"] = dict(hr["hand_min"])
                    t["provenance"] = TE.provenance_from(
                        t.get("resources") or {}, hr, trace)
        cl = (t.get("clauses") or [t])[0]
        roles = fix_roles(cl, t.get("resources") or {})
        cl["hand_roles"] = roles
        t["hand_roles"] = copy.deepcopy(roles)
        t["constraint_signature_v2"] = tactic_signature(t)
        after_hm = dict(t.get("hand_min") or {})
        if (after_hm != before_hm or roles != before_roles or affected):
            diffs.append({
                "tactic_id": t.get("tactic_id"), "case_id": t.get("case_id"),
                "root_prefix_len": t.get("plan", {}).get("root_prefix_len"),
                "trials_hand_sum": hsum, "trial_errors": errs,
                "hand_min_before": {str(k): v for k, v in before_hm.items()},
                "hand_min_after": {str(k): v for k, v in after_hm.items()},
                "roles_before": before_roles, "roles_after": roles,
                "signature_v2": t["constraint_signature_v2"]})
        out.append(t)
    return out, diffs


def write_fixed_db():
    tactics, diffs = build_fixed_db()
    obj = {"version": "r20_db_fixed_v1", "n": len(tactics),
           "source": "r19_results/tactics_db_refined.json + corrected extraction",
           "tactics": tactics}
    obj["db_sha256"] = paths.sha_obj({"tactics": tactics})
    paths.write_json(paths.OUT / "tactics_db_fixed.json", obj)
    paths.write_json(paths.OUT / "db_fix_diff.json", {
        "n_changed": len(diffs), "diffs": diffs,
        "db_sha256": obj["db_sha256"]})
    return {"n_changed": len(diffs), "db_sha256": obj["db_sha256"],
            "changed": [d["tactic_id"] for d in diffs]}
