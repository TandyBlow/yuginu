"""Trigger/cost hint extraction from V2 functions (facade re-exports)."""
from . import v2_eval as E
from .v2_extra_filter_expr import (_ATTR_BITS, _const_bits, _empty_filter,
                                   _expr_to_filter, _filter_from_fn, _walk)


def trigger_summary(cid, node_id):
    doc = E.raw_doc(int(cid))
    if not doc:
        return None
    eff = None
    for e in doc.get("effects") or ():
        if e.get("node_id") == node_id:
            eff = e
            break
    if eff is None:
        return None
    fn = None
    h = eff.get("handlers") or {}
    if h.get("condition"):
        nm = h["condition"].split("/")[-1]
        fn = (doc.get("functions") or {}).get(nm)
    if fn is None:
        cond_arg = None
        for a in (eff.get("attrs") or ()):
            if a.get("set") == "SetCondition" and a.get("args"):
                cond_arg = a["args"][0]
                break
        if cond_arg:
            fn = E.resolve_fn(doc, cond_arg, int(cid))
    if fn is None:
        return None
    out = {"exclude_self": False, "min_count": 1, "filter": None,
           "source": "v2:condition_fn"}
    for nd in _walk(fn):
        if nd.get("node") == "Invoke" and nd.get("method") == "IsExists":
            args = nd.get("args") or []
            if len(args) >= 2 and args[0].get("node") == "Field":
                fname = "%s.%s" % (args[0]["obj"].get("id"),
                                   args[0].get("name"))
                ffn = (doc.get("functions") or {}).get(fname)
                if ffn is None:
                    ffn = E.resolve_fn(doc, args[0], int(cid))
                flt = _filter_from_fn(ffn, doc, int(cid))
                if flt:
                    out["filter"] = flt
                if args[1].get("node") == "Lit":
                    out["min_count"] = int(args[1].get("value") or 1)
        if nd.get("node") == "Invoke" and nd.get("method") == "IsContains":
            out["exclude_self"] = True
    if out["filter"] is None:
        return None
    return out


def cost_attribute_hints(cid, node_id):
    doc = E.raw_doc(int(cid))
    if not doc:
        return None
    eff = None
    for e in doc.get("effects") or ():
        if e.get("node_id") == node_id:
            eff = e
            break
    if eff is None:
        return None
    h = eff.get("handlers") or {}
    fname = None
    for key in ("cost", "target"):
        if h.get(key):
            fname = h[key].split("/")[-1]
            break
    if not fname:
        return None
    fn = (doc.get("functions") or {}).get(fname)
    if fn is None:
        return None
    const_names = [nd.get("name") for nd in _walk(fn)
                   if nd.get("node") == "ConstRef"]
    if "LOCATION_HAND" not in const_names:
        return None
    fns = doc.get("functions") or {}
    scan = [fn]
    for nd in _walk(fn):
        if nd.get("node") == "Field" and nd.get("obj", {}).get("node") == "Name":
            nm = "%s.%s" % (nd["obj"].get("id"), nd.get("name"))
            sub = fns.get(nm)
            if sub is not None and sub not in scan:
                scan.append(sub)
    bits, names, min_count = 0, [], 1
    for sub in scan:
        for nd in _walk(sub):
            if nd.get("node") == "Invoke" and nd.get("method") == "IsAttribute":
                args = nd.get("args") or []
                if args:
                    b, ns = _const_bits(args[0])
                    bits |= b
                    for n in ns:
                        if n not in names:
                            names.append(n)
            if nd.get("node") == "Invoke" and nd.get("method") == "CheckSubGroup":
                args = nd.get("args") or []
                for a in args:
                    if a.get("node") == "ConstRef":
                        b, ns = _const_bits(a)
                        bits |= b
                        for n in ns:
                            if n not in names:
                                names.append(n)
                nums = [a.get("value") for a in args
                        if a.get("node") == "Lit" and isinstance(a.get("value"),
                                                                 int)]
                if nums:
                    min_count = max(1, nums[0])
    if not bits:
        return None
    return {"attrs": names, "bits": bits, "min_count": min_count,
            "zones": ["hand"], "source": "v2:cost_attribute_hints"}
