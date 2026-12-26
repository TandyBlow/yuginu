"""Prioritized full-pool swap neighborhoods for the R25.8 builder."""
from collections import Counter

from experiments.circular_v2.r256 import deckspace as DS

from experiments.circular_v2.r258 import handtrap as HT
from experiments.circular_v2.r258.builder_seed import _h


def _probe_values(table, envs, cid):
    vals = []
    for env in envs:
        cards = ((table.get("envs") or {}).get(env) or {}).get("cards") or {}
        row = cards.get(str(cid)) or {}
        legal, imp = row.get("P_legal_route"), row.get("impact_rate")
        if legal is not None and imp is not None:
            vals.append(float(legal) * float(imp))
    return vals


def _rec_key(search, cid):
    if search.table and search.envs:
        vals = _probe_values(search.table, search.envs, cid)
        if vals:
            return (0, -max(vals), _h(search.seed, "rec", cid))
        return (1, 0.0, _h(search.seed, "rec", cid))
    try:
        cap = HT.capability(cid)
    except Exception:
        cap = {}
    cats = len(cap.get("categories") or ())
    return (0 if cap.get("handtrap_like") else 1,
            0 if cap.get("interference_effect") else 1,
            -cats, _h(search.seed, "rec", cid))


def _main_cands(search, rec, main, extra):
    donor_k = int(getattr(search, "donor_k", 8))
    donors = sorted(main, key=lambda c: (
        -main[c],
        0 if not (search.sem.get(c) or {}).get("hand_trap") else 1,
        search.part.get(c, 0), _h(search.seed, "donor", c)))
    recips = [b for b in search.mains
              if main.get(b, 0) < DS.cap_for(search.rules, b)]
    recips.sort(key=lambda b: _rec_key(search, b))
    out = []
    for b in recips:
        ds = [d for d in donors if d != b][:donor_k]
        for d in ds:
            m = Counter(main)
            m[d] -= 1
            if m[d] <= 0:
                del m[d]
            m[b] += 1
            out.append(("main", m, Counter(extra)))
    return out


def _extra_cands(search, rec, main, extra):
    emax = int(search.rules.get("extra_max", 15))
    donors = sorted(extra, key=lambda c: (
        search.part.get(c, 0), _h(search.seed, "edonor", c)))
    out = []
    for b in search.extras:
        if extra.get(b, 0) >= DS.cap_for(search.rules, b):
            continue
        if sum(extra.values()) < emax:
            e = Counter(extra)
            e[b] += 1
            out.append(("extra_add", Counter(main), e))
        elif donors:
            d = next((x for x in donors if x != b), None)
            if d is not None:
                e = Counter(extra)
                e[d] -= 1
                if e[d] <= 0:
                    del e[d]
                e[b] += 1
                out.append(("extra_swap", Counter(main), e))
    for d in sorted(extra):
        e = Counter(extra)
        e[d] -= 1
        if e[d] <= 0:
            del e[d]
        out.append(("extra_del", Counter(main), e))
    return out


def make_neighbors(search, rec):
    main, extra = Counter(rec["main"]), Counter(rec["extra"])
    mc = _main_cands(search, rec, main, extra)
    ec = _extra_cands(search, rec, main, extra)
    out, i, j = [], 0, 0
    while i < len(mc) or j < len(ec):
        for _ in range(3):
            if i < len(mc):
                out.append(mc[i])
                i += 1
        if j < len(ec):
            out.append(ec[j])
            j += 1
    return out
