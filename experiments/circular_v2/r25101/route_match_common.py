"""Entity mapping helpers for route replay."""
def map_cid(cid, mapping):
    if cid is None:
        return None
    return int(mapping.get(int(cid), int(cid)))


def map_list(xs, mapping):
    return [map_cid(x, mapping) for x in (xs or ())]


def _same_multiset(a, b):
    return sorted(x for x in a if x is not None) ==         sorted(x for x in b if x is not None)


def _concrete(xs):
    return [int(x) for x in (xs or ()) if x is not None]


def _spec_matches_pending(spec, p, mapping):
    if spec.get("op") not in ("activate", "trigger"):
        return False
    return (map_cid(spec.get("card"), mapping) == p.get("cid") and
            spec.get("effect") == p.get("eid"))
