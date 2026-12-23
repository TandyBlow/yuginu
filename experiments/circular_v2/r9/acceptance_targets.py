"""Corrected R8 acceptance target definitions and snapshot checks."""
from ..r8 import core
from ..r8.goalcheck import normalize_goal


def _case(name, starter, deck, raw_condition, meta=None):
    return {"name": name, "starter": int(starter), "deck": deck,
            "raw_condition": raw_condition, "condition": normalize_goal(raw_condition),
            "meta": meta or {}}


def _elf_targets(cases):
    t = [
        ("elf_base", {"field": [84815190, 50954680],
                      "faceup_szone": [24092792]}),
        ("elf_lucina_full", {"field": [84815190, 50954680],
                             "faceup_szone": [24092792, 64491754],
                             "hand": [56651978], "normal_used": True}),
        ("elf_hana", {"field": [84815190], "faceup_szone": [24092792]}),
        ("elf_crystal", {"field": [50954680]}),
        ("elf_both", {"field": [84815190, 50954680]}),
        ("elf_both_red", {"field": [84815190, 50954680],
                          "faceup_szone": [24092792]}),
        ("elf_both_red_green_greenhand",
         {"field": [84815190, 50954680],
          "faceup_szone": [24092792, 64491754], "hand": [56651978]}),
        ("elf_hongguang", {"field": [79606837]}),
        ("elf_equation", {"field": [33158448]}),
    ]
    out = [_case(n, 13597785, core.ELF_CAND, c,
                 {"family": "elf_base_targets"}) for n, c in t]
    base = cases.get("elfnote", {}).get("base") or {}
    if base:
        c = {"field": base.get("field", []),
             "faceup_szone": base.get("backrow", [])}
        out.append(_case("case_elf_base", 13597785, core.ELF_CAND, c,
                         {"family": "elfnote_base"}))
    for gi, grp in enumerate(cases.get("elfnote", {}).get("groups", ())):
        for starter in grp.get("starters", ()):
            for var in grp.get("variants", ()):
                pol = var.get("policy") or "variant"
                c = {}
                if var.get("field"):
                    c["field"] = list(var["field"])
                if var.get("field_candidate"):
                    c["field"] = list(c.get("field", [])) + \
                        list(var["field_candidate"])
                if var.get("hand"):
                    c["hand"] = list(var["hand"])
                if c:
                    meta = {"family": "elfnote_group", "group": gi,
                            "policy": pol,
                            "trivial_if_starter_in_hand":
                                (starter in (c.get("hand") or []))}
                    out.append(_case(f"case_{starter}_{pol}", starter,
                                     core.ELF_CAND, c, meta))
    return out


def _math_targets(cases):
    m = cases.get("mathmech", {})
    out = []
    if m.get("field"):
        out.append(_case("math_field", 36521307, core.MATH_CAND,
                         {"field": m["field"]}, {"family": "mathmech"}))
    if m.get("set"):
        out.append(_case("math_set", 36521307, core.MATH_CAND,
                         {"set": m["set"]}, {"family": "mathmech"}))
    opp = m.get("opponent_turn") or {}
    if opp.get("xyz"):
        c = {"field": [opp["xyz"]],
             "overlays_contains": [opp["material"]]}
        out.append(_case("math_opponent_xyz", 36521307, core.MATH_CAND, c,
                         {"family": "mathmech",
                          "unchecked_fields": ["send_from",
                                               "test_granted_negate"]}))
    for i, opt in enumerate(m.get("optional") or ()):
        c = {}
        raw = {}
        if opt.get("grave"):
            c["grave_contains"] = [opt["grave"]]
        if opt.get("link"):
            c["field"] = [opt["link"]]
            raw["field"] = [opt["link"]]
            name = f"math_optional_{i}_link"
        elif opt.get("field"):
            c["field"] = [opt["field"]]
            raw["field"] = [opt["field"]]
            name = f"math_optional_{i}_field"
        else:
            continue
        out.append(_case(name, 36521307, core.MATH_CAND, raw,
                         {"family": "mathmech",
                          "condition_extended": c}))
    return out


def all_targets(cases):
    return _elf_targets(cases) + _math_targets(cases)


def check_summary(raw_condition, extra_condition, summary):
    """Membership/normal-used checks on a snapshot summary dict."""
    s = summary or {}
    cond = normalize_goal(raw_condition)
    extra = extra_condition or {}
    missing = []
    pools = {
        "field": set(s.get("field_codes") or ()),
        "faceup_szone": set(s.get("faceup_szone") or ()),
        "set_szone": set(s.get("set_szone") or ()),
        "hand": set(s.get("hand_codes") or ()),
        "grave": set(s.get("grave") or ()),
    }
    for loc in ("field", "faceup_szone", "set_szone", "hand"):
        for code in cond[loc]:
            if int(code) not in pools[loc]:
                missing.append([loc, int(code)])
    for key, loc in (("hand_contains", "hand"), ("field_contains", "field"),
                     ("faceup_backrow", "faceup_szone"),
                     ("overlays_contains", "overlays"),
                     ("grave_contains", "grave")):
        pool = pools.get(loc, set())
        if key == "overlays_contains":
            pool = set(s.get("overlays") or ())
        for code in (raw_condition or {}).get(key, ()):
            if int(code) not in pool:
                missing.append([key, int(code)])
    for code in extra.get("grave_contains", ()):
        if int(code) not in pools["grave"]:
            missing.append(["grave_contains", int(code)])
    if (raw_condition or {}).get("normal_used") is not None:
        if bool(s.get("normal_used")) != bool(raw_condition["normal_used"]):
            missing.append(["normal_used", bool(raw_condition["normal_used"])])
    return {"satisfied": not missing, "missing": missing}


