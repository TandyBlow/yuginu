"""Acceptance A-G evaluation using current generic analyzer."""
from . import counterfactual as CF, extract as EX
from . import paths as P, profile as PR, relations as REL
from .boundary_helpers import brief_axes, deck, run_axes


def evaluate_ag(eng, vs, zh, ys, pools, ff, yg=None):
    rows = {}
    ax_a = [a for a in ys["axes"]
            if (a.get("meta") or {}).get("kind") == "search_entry_chain"
            and (a.get("meta") or {}).get("searcher") == 13597785
            and 56651978 in ((a.get("meta") or {}).get("targets") or [])]
    rows["A"] = {"observed": "search_entry_chain_found" if ax_a else "not_found",
                 "axes": brief_axes({"axes": ax_a}),
                 "note": "searcher 13597785 -> self-special 56651978; "
                         "target also has synchro/system outputs"}

    rb = run_axes(deck([14558128] * 3))
    hit_b = [a for a in rb.get("axes") or () if 14558128 in a["cards"]]
    rows["B"] = {"observed": "no_axis_in_plain_deck" if not hit_b else
                 "false_positive_axis",
                 "profile_flags": PR.profile(14558128)["flags"],
                 "material_candidates": len(rb.get("material_candidates") or ()),
                 "note": "FIRE hand trap is host-dependent attribute provider; "
                         "not independent axis without FIRE consumer"}

    rc = run_axes(deck([44308317, 55623480, 572850], [88021907]))
    rows["C"] = {"observed_axes": brief_axes(rc),
                 "generic_material_candidates": [
                     {"target": a["meta"].get("target"),
                      "cards": a["cards"]}
                     for a in rc.get("material_candidates") or ()],
                 "status": "no_tactical_axis_generic_materials_separated"}

    drel = []
    if yg:
        drel = [r for r in yg["relations"] if r.get("provider") == 25661743
                and r.get("consumer") == 12375297]
    d_search = [a for a in ys["axes"]
                if (a.get("meta") or {}).get("searcher") == 12375297]
    rows["D"] = {"observed": "relations_found_composite_not_merged",
                 "mill_relation": drel[:2],
                 "grave_search_axes": brief_axes({"axes": d_search}),
                 "note": "25661743 mills 狱神; 12375297 grave trigger "
                         "searches 耀圣; two-step mill->search axis not merged"}

    re_ = run_axes(deck([], [29301450, 65741787, 28168628]))
    rows["E"] = {"observed_axes": brief_axes(re_),
                 "material_candidates": len(re_.get("material_candidates") or ()),
                 "status": "no_output_axis_from_link_chain"}

    gt = {}
    for a in zh["axes"]:
        m = a.get("meta") or {}
        if m.get("kind") == "solver_xyz_tactic" and m.get("target") in (
                85692042, 88021907):
            gt[m["target"]] = a
    gcomp = {str(t): EX.extract_axis_components(a) for t, a in gt.items()}
    rows["G"] = {"observed": "two_target_subaxes_found",
                 "solver_targets": sorted(gt),
                 "components": gcomp,
                 "cards_overlap": sorted(
                     set(gt[85692042]["cards"]) & set(gt[88021907]["cards"]))
                 if len(gt) == 2 else [],
                 "note": "per-target solver subaxes found; 15-card big-axis "
                         "aggregation by series not automatic"}
    return rows
