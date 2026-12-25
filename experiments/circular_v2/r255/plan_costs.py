"""Cost option enumeration and payment for plan_apply."""
from . import plan_state as PS, semantics as SM, support_index as SI
from experiments.circular_v2.r251 import cards as C

COST_DEST = {"release": ("GRAVE", "RELEASE"),
             "send_to_grave": ("GRAVE", "TO_GRAVE"),
             "discard": ("GRAVE", "TO_GRAVE"),
             "send_self_to_grave": ("GRAVE", "TO_GRAVE"),
             "banish": ("REMOVED", "REMOVE"),
             "banish_self": ("REMOVED", "REMOVE")}
ZKEY = {"HAND": "hand", "GRAVE": "grave", "MZONE": "field", "ONFIELD": "field",
        "DECK": "deck", "SZONE": "szone", "EXTRA": "extra", "REMOVED": "removed"}

def _get_zone(st, z):
    k = ZKEY.get(str(z).upper())
    if not k:
        return None
    if k not in st:
        st[k] = PS.Counter()
    return k


def _move_zone(st, cid, src_key, dest_upper):
    dest_key = _get_zone(st, dest_upper)
    if dest_key is None or st[src_key].get(cid, 0) <= 0:
        return False
    st[src_key][cid] -= 1
    if st[src_key][cid] <= 0:
        del st[src_key][cid]
    st[dest_key][cid] += 1
    return True


def _cost_options(st, cid, act, src_zone, opts):
    costs = act.get("costs") or []
    out = [[]]
    cap = int(opts.get("cost_cap", 5))
    for cost in costs:
        kind = cost.get("kind")
        if kind not in COST_DEST:
            return []
        dest, evkind = COST_DEST[kind]
        nxt = []
        for chosen in out:
            if cost.get("self"):
                if kind == "release" and src_zone != "field":
                    txt = act.get("text") or ""
                    if not ("手卡" in txt and "解放" in txt):
                        continue
                if st[src_zone].get(cid, 0) <= 0:
                    continue
                spec = {"cid": cid, "from_zone": src_zone.upper(),
                        "dest": dest, "ev": evkind, "self": True,
                        "kind": kind, "source": cid}
                nxt.append(chosen + [spec])
                continue
            zones = [str(z).upper() for z in cost.get("zones") or ["HAND"]]
            flt = cost.get("filter") or {}
            cands = []
            for z in zones:
                k = ZKEY.get(z)
                if k and z != "HAND":
                    for c, n in st.get(k, {}).items():
                        if n > 0 and c != cid and SM.matches(c, flt):
                            if c not in cands:
                                cands.append(c)
            if "HAND" in zones:
                for c, n in st["hand"].items():
                    if n > 0 and c != cid and SM.matches(c, flt) and \
                            c not in cands:
                        cands.append(c)
                for c in PS.candidates(st, ["DECK"], flt, exclude=(cid,),
                                       cap=cap, prefer=st.get("prefer") or (),
                                       allow_support=False):
                    if c not in cands:
                        cands.append(c)
            open_need = st["hand_used"]
            cands.sort(key=lambda c: (
                0 if c in st["prefer"] else 1,
                0 if st["hand"].get(c, 0) > 0 else 1, c))
            for ch in cands[:cap]:
                if "HAND" in zones and st["hand"].get(ch, 0) <= 0 and \
                        open_need >= 5:
                    continue
                spec = {"cid": ch, "from_zone": "HAND" if "HAND" in zones
                        else (zones[0] if zones else "HAND"),
                        "dest": dest, "ev": evkind, "self": False,
                        "kind": kind, "source": cid}
                nxt.append(chosen + [spec])
        out = nxt
        if not out:
            return []
    return out


def _pay_costs(st, costs):
    evs = []
    for spec in costs:
        cid = spec["cid"]
        fz = spec["from_zone"]
        if fz == "HAND" and not spec.get("self") and st["hand"].get(cid, 0) <= 0:
            if st["hand_used"] >= 5 or st["deck"].get(cid, 0) <= 0:
                return None
            if cid not in st["hand_opened"]:
                st["hand_init"].append(cid)
                st["hand_opened"].add(cid)
            st["hand_used"] += 1
            st["deck"][cid] -= 1
            if st["deck"][cid] <= 0:
                del st["deck"][cid]
            st["hand"][cid] += 1
        src_key = _get_zone(st, fz)
        if src_key is None or st[src_key].get(cid, 0) <= 0:
            return None
        if not _move_zone(st, cid, src_key, spec["dest"]):
            return None
        evs.append({"kind": spec["ev"], "cid": cid, "from_zone": fz,
                    "by_effect": False, "source_cid": spec.get("source"),
                    "controller": "self"})
    return evs


