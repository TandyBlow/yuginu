"""R25.11.1 P6: enumerate Aerial Eater grave targets and compatible triggers."""
import argparse
import json

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r25111 import paths as P

AERIAL = 28143384


def _eater_filter(pool):
    act = next((a for a in pool.actions(AERIAL) if a.get("eid") == "e1"),
               None)
    if not act:
        return None
    for m in act.get("moves") or ():
        if m.get("op") == "send_to_grave" and "DECK" in (m.get("from") or ()):
            return m.get("filter") or {}
    return None


def _grave_action(act):
    zs = [str(z).upper() for z in act.get("zones") or ()]
    evs = [str(e).upper() for e in act.get("events") or ()]
    txt = act.get("text") or ""
    if "GRAVE" not in zs:
        return False
    if act.get("tkind") == "grave" or "TO_GRAVE" in evs:
        return True
    return any(k in txt for k in ("被送去墓地", "送去墓地的场合",
                                  "送墓的场合", "被效果送去墓地"))


def _compatible(act):
    """Can this trigger fire on being sent from Deck to GY by effect?"""
    txt = act.get("text") or ""
    sc = act.get("send_cond") or {}
    if sc.get("by_opponent"):
        return False, "requires_opponent_send"
    fz = sc.get("from_zone")
    if fz not in (None, "DECK"):
        return False, "requires_from_" + str(fz)
    if sc.get("other_same_setcode"):
        return False, "requires_other_same_setcode"
    if ("被破坏" in txt or "战斗" in txt) and "送去墓地" in txt:
        return False, "requires_destroy_or_battle"
    if "丢弃" in txt and "送去墓地" in txt:
        return False, "requires_discard"
    if "作为" in txt and ("素材" in txt or "代价" in txt or "解放" in txt):
        return False, "requires_material_or_cost"
    return True, None


def run(args):
    P.utf8_stdio(); P.ensure()
    from experiments.circular_v2.r25111 import probe_lib as PL
    from experiments.circular_v2.r25102 import capabilities as CAP
    pool, _d, _f, _df = PL.pool()
    flt = _eater_filter(pool)
    if flt is None:
        raise SystemExit("Aerial Eater e1 move filter not found")
    cids = [int(c) for c in pool.query(flt, zone="DECK")]
    rows = []
    n_gr = n_compat = n_interf = 0
    for cid in cids:
        feats = pool.feat(cid)
        acts = []
        for act in pool.actions(cid):
            if not _grave_action(act):
                continue
            if not (act.get("moves") or act.get("fusion")):
                continue
            ok, why = _compatible(act)
            tags = sorted(CAP.classify_action(pool, cid, act))
            acts.append({
                "eid": act.get("eid"), "kind": act.get("kind"),
                "compatible_deck_effect_send": bool(ok), "why_not": why,
                "ops": [m.get("op") for m in act.get("moves") or ()],
                "tags": tags, "text": (act.get("text") or "")[:120],
                "hopt": act.get("hopt"), "hopt_n": act.get("hopt_n")})
        if not acts:
            continue
        n_gr += 1
        comp = [a for a in acts if a["compatible_deck_effect_send"]]
        if comp:
            n_compat += 1
            if any(a["tags"] for a in comp):
                n_interf += 1
        rows.append({"cid": cid, "name": feats["name"],
                     "level": feats["level"], "attr": feats["attr"],
                     "race": feats["race"], "setcodes": feats["setcodes"],
                     "in_extra": bool(feats.get("extra")),
                     "grave_actions": acts,
                     "n_compatible": len(comp)})
    rows.sort(key=lambda r: (-r["n_compatible"],
                             -sum(len(a["tags"]) for a in r["grave_actions"]),
                             r["cid"]))
    out = {"aerial_eater_filter": flt,
           "n_deck_fiends_matching": len(cids),
           "n_with_grave_trigger_action": n_gr,
           "n_compatible_on_deck_effect_send": n_compat,
           "n_compatible_with_classified_tags": n_interf,
           "targets": rows}
    P.write_json("cross_archetype_targets.json", out)
    print(json.dumps({k: out[k] for k in (
        "n_deck_fiends_matching", "n_with_grave_trigger_action",
        "n_compatible_on_deck_effect_send",
        "n_compatible_with_classified_tags")}, ensure_ascii=False))
    print("top:", [(r["name"], r["n_compatible"]) for r in rows[:15]])
    return out


def main(argv=None):
    argparse.ArgumentParser().parse_args(argv)
    run(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
