"""Deck links and search-terminal helpers for static role evidence."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import materials as MAT

from . import patches


def _sem(cid):
    patches.install()
    return patches._semantics(cid)


def _search_terminal(cs, deck):
    from .static_roles import TERMINAL_KINDS
    for e in cs.get("effects") or ():
        for s in e.get("supplies") or ():
            if s.get("kind") not in ("search", "to_hand", "set"):
                continue
            if not any(z in ("deck", "extra") for z in
                       (s.get("zones") or [])):
                continue
            for c in sorted(set(deck.get("main") or ()) |
                            set(deck.get("extra") or ())):
                if int(c) == cs.get("identity", {}).get("code"):
                    continue
                if not ID.match_filter(ID.identity(c),
                                       s.get("filter") or {}):
                    continue
                tcs = _sem(c)
                for te in tcs.get("effects") or ():
                    if any(ts.get("kind") in TERMINAL_KINDS
                           for ts in te.get("supplies") or ()):
                        return True
    return False


def _filt_specific(filt):
    if not filt:
        return False
    for k, v in filt.items():
        if k in ("negated", "raw"):
            continue
        if isinstance(v, (list, tuple, dict)) and len(v):
            return True
        if v is not None and not isinstance(v, (list, tuple, dict)):
            return True
    return False


def _deck_links(cid, deck, ident, cs):
    main = list(deck.get("main") or [])
    extra = list(deck.get("extra") or [])
    called_by = []
    for other in sorted(set(main)):
        if int(other) == cid:
            continue
        ocs = _sem(other)
        for e in ocs.get("effects") or ():
            for s in e.get("supplies") or ():
                k = s.get("kind")
                if k not in ("search", "send_to_grave", "summon", "to_hand",
                             "set", "revive"):
                    continue
                zones = s.get("zones") or []
                if not any(z in ("deck", "extra") for z in zones):
                    continue
                if _filt_specific(s.get("filter")) and ID.match_filter(
                        ident, s.get("filter") or {}):
                    called_by.append({"by": int(other), "kind": k,
                                      "zones": list(zones)})
                    break
    mat_for = []
    reveal = []
    for other in sorted(set(main) | set(extra)):
        if int(other) == cid:
            continue
        ocs = _sem(other)
        for e in ocs.get("effects") or ():
            for d in e.get("demands") or ():
                kinds = [d]
                if d.get("kind") == "cost_any":
                    kinds = list(d.get("alternatives") or ())
                for dd in kinds:
                    if dd.get("kind") not in ("have_zone", "consume_zone"):
                        continue
                    filt = dd.get("filter") or {}
                    if not _filt_specific(filt):
                        continue
                    zs = dd.get("zones") or []
                    if any(z in ("mzone", "emz") for z in zs) and \
                            not ident["flags"].get("monster"):
                        continue
                    if not ID.match_filter(ident, filt):
                        continue
                    if any(z in ("hand", "mzone", "grave", "removed", "deck")
                           for z in zs):
                        reveal.append({"by": int(other),
                                       "kind": dd.get("kind"),
                                       "zones": list(zs)})
                        break
    for ex_cid in sorted(set(extra)):
        spec = _sem(ex_cid).get("materials")
        if not spec:
            spec = MAT.parse_materials(ex_cid, ID.identity(ex_cid))
        for part in (spec or {}).get("parts") or ():
            if MAT.part_matches(ident, part):
                mat_for.append(ex_cid)
                break
    mat_of_extra = []
    spec_parts = False
    if ident["flags"].get("extra_deck"):
        spec = cs.get("materials") or MAT.parse_materials(cid, ident)
        spec_parts = bool((spec or {}).get("parts"))
        if spec_parts:
            for c in sorted(set(main) | set(extra)):
                if c == cid:
                    continue
                ci = ID.identity(c)
                if any(MAT.part_matches(ci, p) for p in spec["parts"]):
                    mat_of_extra.append(int(c))
                    if len(mat_of_extra) >= 12:
                        break
    return {
        "called_by": called_by[:20],
        "deck_target": bool(called_by),
        "reveal_partners": reveal[:20],
        "extra_material_for": mat_for[:20],
        "material_for_extra": bool(mat_for) or bool(
            ident["flags"].get("extra_deck") and spec_parts),
        "extra_material_candidates": mat_of_extra,
    }
