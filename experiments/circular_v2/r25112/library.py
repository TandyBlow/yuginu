"""Load hand caches and evaluate all 256 vectors exactly."""
import json
from collections import defaultdict

import numpy as np

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import route_lib as RL

DERIVED_CAPS = ("two_terminal_types", "no_effective_terminal")
CAT_BITS = {
    "caesar": ("caesar_1mat", "caesar_2mat"),
    "desirae": ("desirae_equip_seq", "desirae_negate_any",
                "desirae_negate_two"),
    "rextremende": ("rextremende_immune",),
}


def load_hands(mode, tag="main", filler="A", evidence=False):
    out = {}
    for h in HS.HANDS:
        path = RL.hand_file(mode, h, tag, filler)
        if not path.exists():
            out[K.hand_key(h)] = {"missing": True, "hvec": list(h)}
            continue
        d = json.loads(path.read_text(encoding="utf-8"))
        if not evidence:
            d.pop("evidence", None)
        out[K.hand_key(h)] = d
    return out


def global_groups(hand_data):
    gm = {}
    for hk, d in hand_data.items():
        for g in d.get("groups") or ():
            key = (tuple(g["hand_req"]), int(g["filler_req"]),
                   tuple(sorted((int(k), int(v)) for k, v in
                                g["deck_req"].items())),
                   tuple(sorted((int(k), int(v)) for k, v in
                                g["extra_req"].items())))
            gm.setdefault(key, set()).update(g.get("caps") or [])
    return gm


def _deck_vec(req):
    v = [0] * K.N
    for cid, n in req:
        i = K.comp_index(cid)
        if i is not None:
            v[i] = int(n)
    return tuple(v)


def _extra_ok(req, variant):
    caps = K.extra_caps(variant)
    return all(int(v) <= int(caps.get(int(k), 0))
               for k, v in req.items())


def _bit_index(all_caps):
    names = sorted(set(all_caps) | set(DERIVED_CAPS))
    return names, {c: i for i, c in enumerate(names)}


def build_hand_index(gm, variant, cap_idx):
    idx = []
    for h in HS.HANDS:
        fill = K.HAND_SIZE - sum(h)
        by_deck = defaultdict(int)
        for (hreq, freq, dreq, ereq), caps in gm.items():
            if any(hreq[i] > h[i] for i in range(K.N)) or freq > fill:
                continue
            if not _extra_ok(dict(ereq), variant):
                continue
            dv = _deck_vec(dreq)
            bits = 0
            for c in caps:
                j = cap_idx.get(c)
                if j is not None:
                    bits |= (1 << j)
            by_deck[dv] |= bits
        idx.append([(dv, bits) for dv, bits in by_deck.items() if bits])
    return idx


def weights_matrix():
    W = np.zeros((HS.N_X, HS.N_HANDS), dtype=np.float64)
    for xi, x in enumerate(HS.VECTORS):
        for hi, h in enumerate(HS.HANDS):
            W[xi, hi] = HS.weight(x, h) / HS.C40_5
    return W


def _derive(bits, cap_idx):
    def has(name):
        j = cap_idx.get(name)
        return j is not None and (bits >> j) & 1
    ncat = sum(1 for cat, names in CAT_BITS.items()
               if any(has(nm) for nm in names))
    if ncat >= 2 and "two_terminal_types" in cap_idx:
        bits |= 1 << cap_idx["two_terminal_types"]
    if not has("effective_terminal_any") and \
            "no_effective_terminal" in cap_idx:
        bits |= 1 << cap_idx["no_effective_terminal"]
    return bits


def evidence_feasible(route, h, x, variant):
    if any(h[i] > x[i] for i in range(K.N)):
        return False
    rem = [x[i] - h[i] for i in range(K.N)]
    for k, v in (route.get("extra_used") or {}).items():
        caps = K.extra_caps(variant)
        if int(v) > int(caps.get(int(k), 0)):
            return False
    for k, v in (route.get("deck_used") or {}).items():
        i = K.comp_index(int(k))
        if i is not None and int(v) > rem[i]:
            return False
    return True


def evaluate(hand_data, variant="loose", verified=None, modes=None):
    gm = global_groups(hand_data)
    all_caps = set(DERIVED_CAPS)
    for caps in gm.values():
        all_caps.update(caps)
    names, cap_idx = _bit_index(all_caps)
    G = len(names)
    hidx = build_hand_index(gm, variant, cap_idx)
    W = weights_matrix()
    PM = np.zeros((HS.N_X, G), dtype=np.float64)
    PD = np.zeros((HS.N_X, G), dtype=np.float64)
    PV = np.zeros((HS.N_X, G), dtype=np.float64)
    statuses = [hand_data.get(K.hand_key(h), {}).get("status")
                for h in HS.HANDS]
    verified = verified or {}
    for xi, x in enumerate(HS.VECTORS):
        for hi, h in enumerate(HS.HANDS):
            w = W[xi, hi]
            if w <= 0:
                continue
            rem = [x[i] - h[i] for i in range(K.N)]
            union = 0
            for dv, bits in hidx[hi]:
                if dv[0] <= rem[0] and dv[1] <= rem[1] and \
                        dv[2] <= rem[2] and dv[3] <= rem[3]:
                    union |= bits
            union = _derive(union, cap_idx)
            bits = union
            while bits:
                low = bits & -bits
                j = low.bit_length() - 1
                PM[xi, j] += w
                bits ^= low
            if statuses[hi] == "EXHAUSTED_COMPLETE":
                for j in range(G):
                    if not ((union >> j) & 1):
                        PD[xi, j] += w
            hk = K.hand_key(h)
            vlist = verified.get(hk) or ()
            for entry in vlist:
                cap = entry.get("cap")
                j = cap_idx.get(cap)
                if j is None:
                    continue
                if evidence_feasible(entry, h, x, variant):
                    PV[xi, j] += w
    return {"caps": names, "cap_idx": cap_idx, "P_model": PM,
            "P_dead": PD, "P_verified": PV, "variant": variant,
            "statuses": statuses, "n_groups": len(gm)}


def row_for_vector(vec):
    return list(K.all_vectors()).index(tuple(int(v) for v in vec))


def hand_caps_detail(hand_data, x, h, variant="loose"):
    gm = global_groups(hand_data)
    caps = set()
    feas = []
    for (hreq, freq, dreq, ereq), cs in gm.items():
        if any(hreq[i] > h[i] for i in range(K.N)):
            continue
        if freq > K.HAND_SIZE - sum(h):
            continue
        if not _extra_ok(dict(ereq), variant):
            continue
        dv = _deck_vec(dreq)
        rem = [x[i] - h[i] for i in range(K.N)]
        if all(dv[i] <= rem[i] for i in range(K.N)):
            caps |= cs
            feas.append({"hand_req": list(hreq), "filler_req": freq,
                         "deck_req": dict(dreq), "extra_req": dict(ereq),
                         "caps": sorted(cs)})
    return sorted(caps), feas
