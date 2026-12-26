"""Compatibility adapter from r256 tactic records (split)."""


def from_r256_tactic(rec):
    from .tactic_model import from_plan, tactic_id
    si = {"H": rec.get("H"), "D": rec.get("D"), "E": rec.get("E"),
          "required_main": rec.get("required_main") or {},
          "required_extra": rec.get("required_extra") or {},
          "deck_required": {}, "extra_required": rec.get("required_extra") or {}}
    ver = rec.get("verification") or {}
    if rec.get("source") == "r255" and rec.get("plan"):
        return from_plan(rec["plan"], si, ver, source="r255", action_lookup=None)
    steps = rec.get("steps") or []
    plan = {"steps": steps, "outcomes": [], "payoffs": rec.get("tags") or [],
            "hand_init": [int(s.get("source_cid") or s.get("cid"))
                          for s in (rec.get("H") or [])
                          if (s.get("source_cid") is not None or s.get("cid"))],
            "external": []}
    t = from_plan(plan, si, ver, source=rec.get("source") or "r256")
    t["cards"]["extra_targets"] = sorted(int(k) for k in
                                         (rec.get("required_extra") or {}))
    t["raw_tags"] = rec.get("tags") or []
    t["id"] = tactic_id(t)
    return t
