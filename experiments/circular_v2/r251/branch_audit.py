"""Audit R25's 93.93% branch-marker claim on the V2 AST corpus.

Classifies each branch-bearing effect instead of treating any If/Cond as
unsupported: parsed / present-unparsed / legality-irrelevant /
resource-affecting / target-filter-affecting / resolution-affecting.
"""
import json
import sqlite3
import time

from experiments.circular_v2.r12 import v2_ast as A

from . import cards as C
from . import paths as P

_RESOURCE = {"SendtoGrave", "SendtoHand", "SendtoDeck", "SendtoExtraP", "Remove",
             "Release", "Banish", "Discard", "Draw", "SpecialSummon",
             "SpecialSummonStep", "Summon", "SetCard", "AddCounter",
             "RemoveCounter", "PayLP", "RecoverLP", "Destroy", "ChangePosition",
             "Equip", "ToDeck", "MoveToField", "CreateToken"}
_TARGET = {"SelectTarget", "SelectMatchingCard", "IsExistingTarget",
           "IsExistingMatchingCard", "GetMatchingGroup", "GetMatchingGroupCount",
           "GetFieldGroup", "GetFieldGroupCount", "Select", "SelectSubGroup",
           "CheckSubGroup", "SelectWithSumLimit"}
_RESOLUTION = {"NegateActivation", "NegateEffect", "NegateRelatedChain",
               "DisableEffect", "RegisterEffect", "SetValue", "SetCountLimit",
               "ChangeCode", "ChangeLevel", "AdjustAll", "SwapControl"}


def _walk_nodes(x, out):
    stack = [x]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            out.append(n)
            stack.extend(v for k, v in n.items() if k not in ("span",))
        elif isinstance(n, list):
            stack.extend(n)
    return out


def _call_names(sub):
    names = set()
    for n in _walk_nodes(sub, []):
        if n.get("node") == "Call":
            cal = n.get("callee") or {}
            d = A.dotted(cal) or ""
            if d:
                names.add(d.split(".")[-1])
    return names


def _fn_docs(doc, card_id, ref, seen, depth=0):
    if not ref or depth > 2:
        return []
    r = ref[3:] if str(ref).startswith("fn/") else str(ref)
    funcs = doc.get("functions") or {}
    fn = funcs.get(r) or funcs.get("c%d.%s" % (card_id, r.split(".")[-1]))
    if not isinstance(fn, dict) or id(fn) in seen:
        return []
    seen.add(id(fn))
    out = [fn]
    for c in A.iter_calls(fn.get("body")):
        d = str(c.get("dotted") or c.get("name") or "")
        if d.startswith("c%d." % int(card_id)) or d.startswith("s."):
            out.extend(_fn_docs(doc, card_id, "fn/" + d, seen, depth + 1))
    return out


def _effect_branchy(doc, card_id, eff):
    seen = set()
    bodies = []
    for ref in (eff.get("handlers") or {}).values():
        bodies.extend(_fn_docs(doc, card_id, ref, seen))
    branches = []
    for fn in bodies:
        if fn.get("body") is None:
            continue
        for n in _walk_nodes(fn.get("body"), []):
            if str(n.get("node", "")).startswith(("If", "Cond")):
                branches.append(n)
    return branches


def classify_effects(doc, card_id, parsed_keys, index_effs=None):
    out = []
    cid = int(card_id)
    for eff in doc.get("effects") or []:
        eid = eff.get("node_id") or eff.get("effect_id") or eff.get("origin") or ""
        branches = _effect_branchy(doc, cid, eff)
        if not branches:
            continue
        calls = set()
        for b in branches:
            calls |= _call_names(b)
        parsed = (cid, str(eid)) in parsed_keys
        tags = []
        if calls & _TARGET:
            tags.append("target_filter_affecting")
        if calls & _RESOURCE:
            tags.append("resource_affecting")
        if calls & _RESOLUTION:
            tags.append("resolution_affecting")
        if not tags:
            tags.append("legality_irrelevant")
        if parsed:
            cls = "parsed"
        elif "legality_irrelevant" not in tags:
            cls = "present_unparsed"
        else:
            cls = "legality_irrelevant"
        out.append({"effect_id": eid, "kind": eff.get("kind"),
                    "branch_count": len(branches), "tags": sorted(tags),
                    "class": cls,
                    "calls": sorted(calls & (_RESOURCE | _TARGET | _RESOLUTION))[:10]})
    return out


def run(sample_limit=None):
    t0 = time.time()
    db = P.V2.parent.parent / "script_model" / "_out" / "v2.sqlite3"
    con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    rows = con.execute("select path, json from v2_script").fetchall()
    con.close()
    icon = C.index()
    parsed_keys = set()
    boiler_req = ("self_location", "event", "phase", "trap_ready")
    sem_req = ("exists_card", "numeric_check", "cost", "location_count",
               "event_reason", "chain_check", "player_affected", "chain_info",
               "lp_check", "check_location", "environment", "chain_length",
               "turn_player", "check_event", "reason_active_types",
               "reason_flags", "reason_setcards", "turn_count")
    for cid, eid in icon.execute(
            "select card_id, effect_id from requirement where kind in (%s)"
            % ",".join("?" * len(sem_req)), sem_req):
        parsed_keys.add((int(cid), str(eid)))
    for cid, eid in icon.execute(
            "select card_id, effect_id from provision where kind in "
            "('op','capability','restriction','passive_effect','property')"):
        parsed_keys.add((int(cid), str(eid)))
    cards_total, cards_branchy, eff_total, eff_branchy = 0, 0, 0, 0
    classes = {}
    by_tag = {}
    examples = {}
    effs_out = []
    for path, raw in rows:
        try:
            doc = json.loads(raw)
        except Exception:
            continue
        cid = doc.get("card_id")
        if not cid:
            continue
        cards_total += 1
        effs = doc.get("effects") or []
        eff_total += len(effs)
        recs = classify_effects(doc, cid, parsed_keys)
        if recs:
            cards_branchy += 1
        eff_branchy += len(recs)
        for r in recs:
            classes[r["class"]] = classes.get(r["class"], 0) + 1
            for tg in r["tags"]:
                by_tag[tg] = by_tag.get(tg, 0) + 1
                examples.setdefault(tg, [])
                if len(examples[tg]) < 4:
                    examples[tg].append({"card": int(cid),
                                         "name": C.name(int(cid)),
                                         "effect": r["effect_id"],
                                         "calls": r["calls"]})
            if r["class"] == "present_unparsed" and len(effs_out) < 30:
                effs_out.append({"card": int(cid), "name": C.name(int(cid)),
                                 "effect": r["effect_id"], "tags": r["tags"],
                                 "calls": r["calls"]})
    res = {
        "schema": "r251_v2_branch_audit_v1",
        "source_v2_db": str(db.name),
        "cards_total": cards_total,
        "effects_total": eff_total,
        "cards_with_branch": cards_branchy,
        "effects_with_branch": eff_branchy,
        "old_branch_ratio": round(cards_branchy / max(1, cards_total), 4),
        "effect_class_counts": classes,
        "class_ratio_of_branchy_effects": {
            k: round(v / max(1, eff_branchy), 4) for k, v in classes.items()},
        "tag_counts": by_tag,
        "tag_examples": examples,
        "present_unparsed_examples": effs_out,
        "elapsed_s": round(time.time() - t0, 2),
    }
    return res
