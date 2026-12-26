"""Compact normalized card semantics for R25.10 with generic fusion fixes."""
import json
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filter_parse as FP
from experiments.circular_v2.r255 import semantics as SM

from .semantics_filter import (action_tag, brief, compact_action,
                               compact_filter, describe_filter, filter_match)
from .semantics_fix import (_CIRC, _add_not_code, _effect_text,
                            _extra_locks, _fix_costs, _fix_field_only,
                            _fix_locks, _fix_other, _fix_self_from,
                            _fusion_effect_info, _merge_filters, _v2_effect)


@lru_cache(maxsize=256)
def _fast_document(card_id):
    """Exact-path V2 script lookup; LIKE full-scans a 274MB db."""
    cid = int(card_id)
    con = FP.conn()
    row = con.execute("select json from v2_script where path=?",
                      ("script/c%d.lua" % cid,)).fetchone()
    if row is None:
        row = con.execute("select json from v2_script where path like ?",
                          ("%%c%d.lua" % cid,)).fetchone()
    if not row:
        return None, {}, {}
    doc = json.loads(row[0])
    funcs = doc.get("functions") or {}
    from experiments.circular_v2.r12 import v2_ast as A
    aliases = A._getid_aliases(doc, cid)
    return doc, funcs, aliases

FP.document = _fast_document


def _postprocess(cid, a):
    a = dict(a)
    txt = _effect_text(cid, a.get("eid"))
    if txt:
        a["text"] = txt
    a["locks"] = _fix_locks(a.get("text") or "")
    _fix_field_only(a)
    _fix_other(a, int(cid))
    _fix_costs(a, int(cid))
    _fix_self_from(a)
    if "装备魔法卡" in (a.get("text") or "") and \
            ("当作" in a["text"] or "视为" in a["text"]):
        moves = []
        for m in a.get("moves") or ():
            if m.get("op") in ("send_to_grave", "to_szone", "equip") and \
                    m.get("self") and m.get("filter"):
                m = dict(m)
                zs = [z for z in (m.get("from") or ())
                      if z in ("HAND", "MZONE", "GRAVE", "ONFIELD")]
                if "从手卡" in a["text"] and "HAND" not in zs:
                    zs = ["HAND"] + zs
                if "墓地把这张卡" in a["text"] and "GRAVE" not in zs:
                    zs.append("GRAVE")
                m["op"] = "equip_self"
                m["from"] = zs or ["MZONE", "GRAVE"]
                m["to"] = ["SZONE"]
                m["self"] = True
            moves.append(m)
        a["moves"] = moves
    fus = _fusion_effect_info(cid, a)
    if fus:
        a["fusion"] = fus
        has_ss_extra = any(
            m["op"] == "special_summon_other" and "EXTRA" in m.get("from", [])
            for m in a.get("moves") or ())
        mat_zones = set(fus["material_zones"]) | {"EXTRA"}
        keep = []
        for m in a.get("moves") or ():
            if "EXTRA" in m.get("from", []):
                continue
            if not has_ss_extra and m["op"] in (
                    "revive", "to_deck", "send_to_grave", "special_summon_other"
            ) and set(m.get("from") or ()) <= mat_zones:
                continue
            keep.append(m)
        a["moves"] = keep
    # OR-moves: same source/filter add-to-hand or special-summon alternatives
    mv = a.get("moves") or []
    for i in range(len(mv)):
        for j in range(i + 1, len(mv)):
            if mv[i]["from"] == mv[j]["from"] and \
                    mv[i]["filter"] == mv[j]["filter"] and \
                    {mv[i]["op"], mv[j]["op"]} == {"revive", "to_hand"}:
                a["or_moves"] = [[i, j]]
    return compact_action(a)


@lru_cache(maxsize=20000)
def build_actions(cid):
    try:
        raw = SM.card_actions(int(cid))
    except Exception:
        raw = []
    return tuple(_postprocess(int(cid), a) for a in raw)


def action_signature(cid):
    return tuple((a.get("eid"), a.get("tkind"), tuple(a.get("zones") or ()),
                  action_tag(a), a.get("external")) for a in build_actions(cid))
