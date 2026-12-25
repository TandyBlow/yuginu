"""Parse V2 procedure call arguments into material specs."""
from experiments.circular_v2.r12 import v2_ast as A

from . import filter_parse as FP
from . import filters as F


def _lit(x):
    if isinstance(x, dict) and x.get("node") == "Lit":
        return x.get("value")
    return None


def _is_none(x):
    return x is None or _lit(x) is None


def _filter(x, funcs, aliases):
    return FP.analyze_expr(x, funcs, aliases)


def parse_v2(method, args, funcs, aliases):
    if method in ("AddXyzProcedure",) and len(args) >= 4:
        return {"kind": "xyz", "filter": _filter(args[1], funcs, aliases),
                "level": _lit(args[2]), "count": _lit(args[3]),
                "extra": [A.expr_const_text(a) for a in args[4:]],
                "unmodeled": [] if len(args) <= 4 or all(
                    _is_none(a) for a in args[4:]) else ["xyz_extra_args"]}
    if method == "AddXyzProcedureLevelFree" and len(args) >= 5:
        return {"kind": "xyz_level_free", "filter": _filter(args[1], funcs, aliases),
                "min": _lit(args[3]), "max": _lit(args[4]),
                "unmodeled": ["level_free_xyz"]}
    if method == "AddLinkProcedure" and len(args) >= 3:
        mn = _lit(args[2])
        mx = _lit(args[3]) if len(args) >= 4 else None
        return {"kind": "link", "filter": _filter(args[1], funcs, aliases),
                "min": mn, "max": mx if isinstance(mx, int) else None,
                "extra": [A.expr_const_text(a) for a in args[4:]],
                "unmodeled": [] if len(args) <= 4 else ["link_extra_args"]}
    if method == "AddSynchroProcedure" and len(args) >= 4:
        nf = _filter(args[2], funcs, aliases)
        mn = _lit(args[3]) if isinstance(_lit(args[3]), int) else 1
        return {"kind": "synchro", "filter": _filter(args[1], funcs, aliases),
                "non_tuner_filter": nf, "non_tuner_min": mn,
                "non_tuner_max": None,
                "extra": [A.expr_const_text(a) for a in args[4:]],
                "unmodeled": [] if len(args) <= 4 else ["synchro_extra_args"]}
    if method == "AddSynchroMixProcedure" and len(args) >= 5:
        return {"kind": "synchro_mix",
                "non_tuner_filter": _filter(args[1], funcs, aliases),
                "tuner_filter": _filter(args[4], funcs, aliases),
                "non_tuner_min": _lit(args[5]) if len(args) > 5 else 1,
                "non_tuner_max": _lit(args[6]) if len(args) > 6 else 99,
                "unmodeled": ["synchro_mix_procedure"]}
    if method in ("AddFusionProcFun2",) and len(args) >= 4:
        return {"kind": "fusion", "allow_same": bool(_lit(args[3])),
                "parts": [{"filter": _filter(args[1], funcs, aliases), "count": 1},
                          {"filter": _filter(args[2], funcs, aliases), "count": 1}],
                "unmodeled": []}
    if method in ("AddFusionProcFunRep",) and len(args) >= 4:
        return {"kind": "fusion", "allow_same": bool(_lit(args[3])),
                "parts": [{"filter": _filter(args[1], funcs, aliases),
                           "count": _lit(args[2]) or 2}],
                "unmodeled": []}
    if method in ("AddFusionProcCode2",) and len(args) >= 4:
        return {"kind": "fusion", "allow_same": bool(_lit(args[3])),
                "parts": [{"codes": [_lit(args[1])]}, {"codes": [_lit(args[2])]}],
                "unmodeled": []}
    if method in ("AddFusionProcCode3",) and len(args) >= 5:
        return {"kind": "fusion", "allow_same": bool(_lit(args[4])),
                "parts": [{"codes": [_lit(args[1])]}, {"codes": [_lit(args[2])]},
                          {"codes": [_lit(args[3])]}], "unmodeled": []}
    if method in ("AddFusionProcCode4",) and len(args) >= 6:
        return {"kind": "fusion", "allow_same": bool(_lit(args[5])),
                "parts": [{"codes": [_lit(args[1])]}, {"codes": [_lit(args[2])]},
                          {"codes": [_lit(args[3])]}, {"codes": [_lit(args[4])]}],
                "unmodeled": []}
    if method in ("AddFusionProcFunFun",) and len(args) >= 5:
        return {"kind": "fusion", "allow_same": bool(_lit(args[4])),
                "parts": [{"filter": _filter(args[1], funcs, aliases), "count": 1},
                          {"filter": _filter(args[2], funcs, aliases),
                           "count": _lit(args[3]) or 1}], "unmodeled": []}
    if method in ("AddFusionProcCodeFun",) and len(args) >= 5:
        return {"kind": "fusion", "allow_same": bool(_lit(args[4])),
                "parts": [{"codes": [_lit(args[1])]},
                          {"filter": _filter(args[2], funcs, aliases),
                           "count": _lit(args[3]) or 1}], "unmodeled": []}
    if method in ("AddFusionProcCodeRep",) and len(args) >= 4:
        return {"kind": "fusion", "allow_same": bool(_lit(args[3])),
                "parts": [{"codes": [_lit(args[1])],
                           "count": _lit(args[2]) or 2}], "unmodeled": []}
    if method in ("AddContactFusionProcedure",) and len(args) >= 4:
        locs = A.const_names(args[2])
        return {"kind": "contact_fusion",
                "filter": _filter(args[1], funcs, aliases),
                "locations": locs, "unmodeled": ["contact_fusion_count"]}
    if method.startswith("AddRitualProc"):
        mode = "greater" if "Greater" in method else "equal"
        code = None
        filt = F.empty()
        for a in args[1:]:
            v = _lit(a)
            if isinstance(v, int) and v > 100:
                code = v
            elif isinstance(a, dict) and a.get("node") in ("Field", "Call"):
                f = _filter(a, funcs, aliases)
                if not F.is_empty(f) or f.get("unmodeled"):
                    filt = f
        return {"kind": "ritual", "mode": mode, "filter": filt,
                "ritual_spell_code": code, "unmodeled": ["ritual_spell_required"]}
    return {"kind": "complex_" + method, "unmodeled": ["procedure:" + method],
            "raw_args": [A.expr_const_text(a) for a in args[1:]]}


