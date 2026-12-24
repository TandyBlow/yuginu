"""Extended engine-state snapshot: card ids, dynamic effects, chain, flags."""
import json

from .snapshot_lua import decode_logs
from .extended_hook_lua import HOOK_LUA
from .extended_snap2_lua import SNAP2_DEF

__all__ = ["HOOK_LUA", "SNAP2_DEF", "decode_snap2_logs", "parse_snap2"]


def decode_snap2_logs(logs):
    parts, count = {}, None
    for entry in logs:
        text = entry["message"] if isinstance(entry, dict) else entry
        if text.startswith("SNAP_RAW "):
            _, idx, total, chunk = text[9:].split(":", 3)
            idx, total = int(idx), int(total)
            parts[idx], count = chunk, total
    if count is not None:
        if len(parts) != count:
            raise ValueError(f"incomplete snapshot frames: {len(parts)}/{count}")
        return json.loads("".join(parts[i] for i in range(1, count + 1)))
    _, text = decode_logs(logs)
    return json.loads(text)


def _zone(entries, mzone=False):
    out = []
    for e in entries:
        item = {"code": e[0], "sequence": e[1], "position": e[2],
                "disabled": bool(e[3]), "fid": e[5] if mzone else e[4]}
        if mzone:
            item["overlays"] = [{"code": c, "fid": f, "index": i}
                                for i, (c, f) in enumerate(zip(e[4], e[6]))]
        out.append(item)
    return out


ZONE_ORDER = ("hand", "mzone", "szone", "grave", "removed", "extra")


def parse_snap2(arr):
    snap = {
        "turn_player": arr[0], "turn_count": arr[1], "phase": arr[2],
        "lp": [arr[3], arr[4]], "deck_counts": [arr[5], arr[6]],
        "zones": {"0": {}, "1": {}}, "raw": arr[:22],
    }
    for p in (0, 1):
        for zi, name in enumerate(ZONE_ORDER):
            entries = arr[7 + 6 * p + zi]
            snap["zones"][str(p)][name] = _zone(entries, mzone=(name == "mzone"))
    snap["normal_summon_activity"] = list(arr[19])
    snap["deck_order"] = [[{"code": c, "sequence": s, "fid": f} for c, s, f in arr[20][p]]
                          for p in (0, 1)]
    snap["activity"] = [list(x) for x in arr[21]]
    snap["dyn_effects"] = {str(fid): [[int(x) for x in row] for row in rows]
                           for fid, rows in arr[22]}
    snap["player_effects"] = {str(p): [[int(x) for x in row] for row in rows]
                              for p, rows in arr[23]}
    snap["flags"] = {str(k): {str(code): [int(cnt), int(turn)] for code, cnt, turn in rows}
                     for k, rows in arr[24]}
    snap["restrictions"] = {str(p): {"cannot_ss": bool(a), "cannot_summon": bool(b),
                                     "cannot_activate": bool(c)}
                            for p, a, b, c in arr[25]}
    snap["chain"] = [{"code": c[0], "controller": c[1], "location": c[2],
                      "sequence": c[3], "position": c[4],
                      "targets": [{"code": t[0], "fid": t[1]} for t in c[5]],
                      "target_player": c[6], "target_param": c[7],
                      "chain_id": c[8]} for c in arr[26]]
    for p in (0, 1):
        fz = arr[27][p] if len(arr) > 27 else []
        snap["zones"][str(p)]["fzone"] = _zone(fz)
    snap["blocked_effects"] = list(arr[28]) if len(arr) > 28 else []
    if len(arr) > 29:
        snap["atkdef"] = {
            str(p): [{"sequence": r[0], "atk": r[1], "defense": r[2],
                      "position": r[3]} for r in rows]
            for p, rows in enumerate(arr[29])
        }
    return snap
