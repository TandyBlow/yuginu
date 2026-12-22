"""Replay a search prefix and split it into semantic action units."""
import re
from collections import Counter

from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..native_protocol import info
from ..replay import entry_to_choice, prompt_hash

DECLINE_PREFIXES = ("no_chain", "to_ep", "to_bp", "cancel", "finish", "no:")
LOC_DECODE = {1: "deck", 2: "hand", 4: "mzone", 8: "szone", 16: "grave",
              32: "removed", 64: "extra", 0x40: "extra", 0x10: "grave",
              0x04: "mzone", 0x08: "szone", 0x02: "hand", 0x01: "deck"}


def compact_snapshot(snap, self_player=0):
    z = snap["zones"][str(self_player)]
    extra_zone = z.get("extra", ())
    return {
        "hand": [x["code"] for x in z.get("hand", ())],
        "mzone": [(x["code"], x["sequence"], x["position"])
                  for x in z.get("mzone", ())],
        "szone": [(x["code"], x["sequence"], x["position"])
                  for x in z.get("szone", ())],
        "grave": [x["code"] for x in z.get("grave", ())],
        "removed": [x["code"] for x in z.get("removed", ())],
        "deck": [c["code"] for c in snap["deck_order"][self_player]],
        "extra": [x["code"] for x in extra_zone],
        "normal": int(snap["normal_summon_activity"][self_player]),
        "turn": [snap["turn_player"], snap["turn_count"], snap["phase"]],
    }


def location_codes(state, loc):
    if loc in ("hand", "deck", "grave", "removed", "extra"):
        return list(state[loc])
    if loc == "mzone":
        return [c for c, _, _ in state["mzone"]]
    if loc == "szone":
        return [c for c, _, _ in state["szone"]]
    if loc in ("field", "onfield"):
        return [c for c, _, _ in state["mzone"]] + \
            [c for c, _, _ in state["szone"]]
    return []


def state_has(state, loc, code):
    return int(code) in location_codes(state, loc)


def parse_label(label):
    parts = label.split(":")
    pref = parts[0]
    out = {"prefix": pref, "code": None, "codes": [], "desc_idx": None,
           "locations": [], "seqs": [], "place": None, "position": None,
           "tribute": []}
    if pref in ("activate", "spsummon", "summon", "chain", "attack",
                "select", "yes", "no"):
        for p in parts[1:]:
            if p.startswith("c") and p[1:].isdigit():
                out["code"] = int(p[1:])
                out["codes"] = [out["code"]]
                break
    if pref in ("activate", "chain") and out["code"]:
        for p in parts[1:]:
            if p.startswith("d") and p[1:].isdigit():
                out["desc_idx"] = int(p[1:]) - out["code"] * 16
                break
    if pref in ("select", "select_sum"):
        for m in re.finditer(r"c(\d+)@(?:p(\d+):)?(\d+):(\d+)", label):
            code, _pl, loc, seq = (int(x) if x is not None else None
                                   for x in m.groups())
            out["codes"].append(code)
            out["locations"].append(LOC_DECODE.get(loc, str(loc)))
            out["seqs"].append(seq)
        if out["codes"] and out["code"] is None:
            out["code"] = out["codes"][0]
    if pref == "place" and len(parts) > 1:
        vals = parts[1].split(",")[0].split("/")
        if len(vals) == 3:
            out["place"] = tuple(int(x) for x in vals)
            out["locations"] = [LOC_DECODE.get(out["place"][1], "mzone")]
            out["seqs"] = [out["place"][2]]
    if pref == "position" and len(parts) > 1 and parts[1].isdigit():
        out["position"] = int(parts[1])
    if pref == "tribute":
        out["tribute"] = [int(x) for x in re.findall(r"c(\d+)", label)]
        out["codes"] = out["tribute"]
    return out


def is_decline(label):
    return label.startswith(DECLINE_PREFIXES)


def replay_prefix_states(spec, prefix, root=None, corpus=None,
                         script_source="lua"):
    work_spec = resolve_spec(spec, "optimized", True)
    session = DuelSession(work_spec, mode="optimized", corpus=corpus,
                          root=root, extended=True,
                          script_source=script_source,
                          strict_scripts=False,
                          allow_missing_scripts=True)
    try:
        ev = session.advance()
        snaps = [compact_snapshot(session.snapshot2(),
                                  int(spec.get("self_player", 0)))]
        for i, ent in enumerate(prefix):
            if ev["kind"] != "prompt":
                raise RuntimeError(f"prefix ended at entry {i}")
            session.respond(entry_to_choice(ent))
            ev = session.advance()
            snaps.append(compact_snapshot(session.snapshot2(),
                                          int(spec.get("self_player", 0))))
        return {"snaps": snaps, "final_kind": ev["kind"],
                "prompt": ev.get("prompt", {}).get("name")}
    finally:
        session.close()


def parse_units(prefix, snaps):
    units = []
    cur = None
    for idx, ent in enumerate(prefix):
        pt = ent.get("pt")
        label = ent.get("label", "")
        if is_decline(label):
            continue
        info_l = parse_label(label)
        is_action = pt in ("SELECT_IDLECMD", "SELECT_CHAIN",
                           "SELECT_EFFECTYN", "SELECT_YESNO") and \
            label not in ("to_ep", "to_bp", "no_chain") and \
            not label.startswith("no:")
        is_sel = pt in ("SELECT_CARD", "SELECT_SUM", "SELECT_PLACE",
                        "SELECT_POSITION", "SELECT_TRIBUTE")
        if is_action:
            cur = {"index": len(units), "entry_indices": [], "entries": [],
                   "start": idx, "end": idx + 1}
            units.append(cur)
        if cur is None:
            cur = {"index": len(units), "entry_indices": [], "entries": [],
                   "start": idx, "end": idx + 1}
            units.append(cur)
        cur["entries"].append({"pt": pt, "label": label, **info_l})
        cur["entry_indices"].append(idx)
        cur["end"] = idx + 1
    for u in units:
        u["before"] = snaps[u["start"]]
        u["after"] = snaps[u["end"]]
    return units


def zone_delta(before, after):
    def vals(state, key, seq_index=1):
        return {(x[seq_index], x[0]) for x in state[key]}

    freed, occupied = [], []
    for key in ("mzone", "szone"):
        b, a = vals(before, key), vals(after, key)
        freed.extend({"zone": key, "seq": s, "code": c}
                     for s, c in sorted(b - a))
        occupied.extend({"zone": key, "seq": s, "code": c}
                        for s, c in sorted(a - b))
    return freed, occupied


def resource_delta(before, after):
    keys = ("hand", "mzone", "szone", "grave", "removed", "deck", "extra")
    b = Counter()
    a = Counter()
    for key in keys:
        for x in before[key]:
            b[x[0] if isinstance(x, tuple) else x] += 1
        for x in after[key]:
            a[x[0] if isinstance(x, tuple) else x] += 1
    consumed = sorted((b - a).elements())
    produced = sorted((a - b).elements())
    freed, occupied = zone_delta(before, after)
    return {"consumed": consumed, "produced": produced,
            "freed_zones": freed, "occupied_zones": occupied,
            "normal_used_delta": after["normal"] - before["normal"],
            "deck_size_delta": len(after["deck"]) - len(before["deck"]),
            "hand_delta": len(after["hand"]) - len(before["hand"])}
