"""Discovery-summary helpers for Yushen diagnosis."""
from collections import Counter

from . import identity

YUSHEN = [97556336, 25661743, 10266279, 70488851, 12375297]
TARGETS = {"鲜花": 84815190, "水晶翼": 50954680, "红阵": 24092792,
           "电光赛道名将": 33158448, "小绿在手": 56651978}


def state_has(final, code):
    if not final:
        return False
    return (int(code) in [int(x) for x in final.get("field_codes") or ()] or
            int(code) in [int(x) for x in final.get("faceup_szone") or ()] or
            int(code) in [int(x) for x in final.get("hand_codes") or ()])


def statuses(rows):
    out = {}
    for code in YUSHEN:
        out[str(code)] = {"name": identity.db_name(code), "configs": {}}
        for cfg in sorted({r["config"] for r in rows
                           if r.get("config_starter") == code}):
            rr = [r for r in rows if r.get("config_starter") == code and
                  r["config"] == cfg]
            c = Counter(r["status"] for r in rr)
            ver = [r for r in rr if r.get("engine_verified")]
            out[str(code)]["configs"][cfg] = {
                "rows": len(rr), "statuses": dict(c),
                "verified_goals": sorted({r["goal_name"] for r in ver}),
            }
    for code in YUSHEN:
        rows_c = [r for r in rows if code in
                  [int(x) for x in (r.get("config_hand_cards") or
                                    r.get("hand") or ())]]
        ver = [r for r in rows_c if r.get("engine_verified")]
        out[str(code)]["as_hand_component"] = {
            "rows": len(rows_c), "verified_rows": len(ver),
            "statuses": dict(Counter(r["status"] for r in rows_c)),
            "verified_goals": sorted({r["goal_name"] for r in ver}),
        }
    return out


def targeted(rows):
    out = {str(c): {"name": identity.db_name(c),
                    "targets": {t: {"rows": 0, "examples": []}
                                for t in TARGETS}} for c in YUSHEN}
    for code in YUSHEN:
        rr = [r for r in rows if code in
              [int(x) for x in (r.get("config_hand_cards") or
                                r.get("hand") or ())]]
        for tname, tcode in TARGETS.items():
            for r in rr:
                if not r.get("engine_verified"):
                    continue
                if state_has(r.get("final_summary"), tcode):
                    rec = out[str(code)]["targets"][tname]
                    rec["rows"] += 1
                    if len(rec["examples"]) < 4:
                        rec["examples"].append({
                            "config": r.get("config"),
                            "hand": r.get("config_hand_cards"),
                            "starter": r.get("config_starter"),
                            "goal": r.get("goal_name"),
                            "steps": (r.get("exec") or {}).get("steps_done"),
                            "natural_deck": r.get("natural_deck"),
                            "natural_seed": r.get("natural_seed"),
                        })
    return out
