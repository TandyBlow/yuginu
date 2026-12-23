"""Per-card V2 index semantics summary for R13."""
import json

from ..r12 import common
from ..r12 import v2_filters as F
from ..r12.retrieve_base_helpers import _BASE_PREDICATE_KINDS


def _req_brief(atom):
    out = {"kind": atom.get("kind")}
    for k in ("event", "events", "actor", "owner", "locations", "negated",
              "cost", "pred", "params", "values", "role", "rule", "span",
              "name"):
        v = atom.get(k)
        if v not in (None, [], {}, False):
            out[k] = v
    filt = atom.get("filter")
    if isinstance(filt, dict) and not F.filter_is_empty(filt):
        out["filter"] = F.describe_filter(filt)
    return out


def _prov_brief(atom):
    out = {"kind": atom.get("kind")}
    for k in ("event", "events", "actor", "name", "mode", "op", "scope",
              "mandatory", "rule", "span"):
        v = atom.get(k)
        if v not in (None, [], {}, False):
            out[k] = v
    tgt = atom.get("target")
    if isinstance(tgt, dict):
        tb = {}
        for k, v in tgt.items():
            if v in (None, [], {}, False):
                continue
            if k == "filter" and isinstance(v, dict):
                tb[k] = "any" if F.filter_is_empty(v) else \
                    F.describe_filter(v)
            else:
                tb[k] = v
        out["target"] = tb
    return out


def card_semantics(cid, conn):
    row = conn.execute("select status,json from card where card_id=?",
                       (cid,)).fetchone()
    card = json.loads(row[1]) if row else {}
    meta = common.card_meta(cid)
    effects = [{
        "effect_id": e.get("effect_id"), "kind": e.get("kind"),
        "mandatory": e.get("mandatory"), "span": e.get("span"),
        "event_codes": e.get("event_codes"),
        "n_requirements": len(e.get("requirements") or ()),
        "n_provisions": len(e.get("provisions") or ()),
    } for e in card.get("effects") or ()]
    reqs, provs = [], []
    for eid, kind, name, blob in conn.execute(
            "select effect_id,kind,name,json from requirement "
            "where card_id=? order by effect_id,kind", (cid,)):
        b = _req_brief(json.loads(blob))
        b.update({"effect_id": eid, "name": name})
        reqs.append(b)
    for eid, kind, name, blob in conn.execute(
            "select effect_id,kind,name,json from provision "
            "where card_id=? order by effect_id,kind", (cid,)):
        b = _prov_brief(json.loads(blob))
        b.update({"effect_id": eid, "name": name})
        provs.append(b)
    preds = sorted({r["kind"] for r in reqs
                    if r["kind"] in _BASE_PREDICATE_KINDS})
    gaps = []
    for p in provs:
        if p.get("kind") == "op" and not p.get("target"):
            gaps.append("op:%s has empty target binding" % p.get("op"))
        if p.get("kind") == "event":
            gaps.append("event:%s actor=%s only relative controller; "
                        "no object/target binding" % (
                            p.get("event"), p.get("actor")))
    return {
        "card_id": cid, "name": meta.get("name"),
        "type": meta.get("type"), "type_hex": hex(int(meta.get("type", 0))),
        "level_raw": meta.get("level_raw"), "atk": meta.get("atk"),
        "def": meta.get("def"), "status": row[0] if row else None,
        "effects": effects, "requirements": reqs, "provisions": provs,
        "unverified_predicate_kinds": preds,
        "provenance": sorted({(r.get("rule"), r.get("span"))
                              for r in reqs + provs
                              if r.get("rule") is not None}),
        "semantic_gap_flags": sorted(set(gaps)),
    }
