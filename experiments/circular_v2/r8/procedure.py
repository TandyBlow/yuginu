"""Generic extraction of Synchro/Xyz/Link/Fusion summon procedures."""
import re

from ..r7.semantics_ast import find_calls
from .filters import analyze_filter_text

PROC_CALLS = ("aux.AddSynchroProcedure", "aux.AddSynchroMixProcedure",
              "aux.AddXyzProcedure", "aux.AddLinkProcedure",
              "Fusion.AddProcMix", "Synchro.AddProcedure",
              "Xyz.AddProcedure", "Link.AddProcedure")


def _fnames(text):
    return re.findall(r"\b[A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)*\b", text)


def _resolve(text, funcs):
    parts = [text]
    for name in _fnames(text):
        if name in funcs:
            parts.append(funcs[name])
    return "\n".join(parts)


def _arg_func_text(arg, funcs):
    return _resolve(arg, funcs)


def _is_nil(a):
    return a.strip() in ("nil", "nil\n", "")


def _numbers(arg, funcs):
    vals = []
    for tok in re.findall(r"-?\d+", arg):
        vals.append(int(tok))
    return vals


def _filter_from_arg(arg, funcs, mode):
    text = _resolve(arg, funcs)
    filt = analyze_filter_text(text)
    filt.pop("raw_text", None)
    out = {"filter": filt, "text": text.strip()[:400],
           "kind": mode, "empty": not any(
               filt.get(k) not in (None, 0, (), []) for k in (
                   "setcards", "type_masks", "race_bits", "attribute_bits",
                   "link_race_bits", "link_type_bits", "level_min",
                   "level_max", "level_eq", "is_tuner", "code_eq",
                   "not_codes"))}
    return out


def parse_procedure(lua_text, funcs=None):
    """Return a procedure descriptor; unknown/unmodelled parts are flagged."""
    funcs = funcs or {}
    out = {"method": None, "known": False, "unknown": []}
    for name in PROC_CALLS:
        calls = find_calls(lua_text, [name])
        if not calls:
            continue
        _n, args, _pos = calls[0]
        short = name.rsplit(".", 1)[-1]
        out["source_call"] = name
        if "Synchro" in short:
            out["method"] = "synchro"
            out["known"] = True
            out["target_kind"] = "level"
            if "Mix" in short:
                out["mix"] = True
                # (c, f1, f2, f3, f4, minc, maxc, gc): filters f1..f4 combine
                minc = _numbers(args[5], funcs) if len(args) > 5 else [2]
                maxc = _numbers(args[6], funcs) if len(args) > 6 else []
                out["min_non_tuners"] = minc[0] if minc else 2
                out["max_non_tuners"] = maxc[0] if maxc else None
                out["min_materials"] = max(2, out["min_non_tuners"])
                mix_filters = []
                for idx in (1, 2, 3, 4):
                    if len(args) > idx and not _is_nil(args[idx]):
                        mix_filters.append(
                            _filter_from_arg(args[idx], funcs, f"mix_f{idx}"))
                if mix_filters:
                    out["mix_filters"] = mix_filters
                    out["unknown"].append("mix_procedure_assignment")
            else:
                if len(args) >= 4:
                    nums = _numbers(args[3], funcs)
                    out["min_non_tuners"] = nums[0] if nums else 1
                    if len(args) >= 5:
                        nums2 = _numbers(args[4], funcs)
                        out["max_non_tuners"] = nums2[0] if nums2 else None
                    out["min_materials"] = max(2, out["min_non_tuners"] + 1)
                else:
                    out["min_non_tuners"] = 1
                    out["min_materials"] = 2
                # f1 tuner filter, f2 non-tuner filter
                if len(args) >= 2 and not _is_nil(args[1]):
                    out["tuner_filter"] = _filter_from_arg(args[1], funcs, "tuner")
                if len(args) >= 3 and not _is_nil(args[2]):
                    nt = _filter_from_arg(args[2], funcs, "non_tuner")
                    out["non_tuner_filter"] = nt
                    nt_f = nt["filter"]
                    if ("IsSynchroType" in nt["text"] or
                            any((t.get("mask", 0) & 0x2000) for t in
                                nt_f.get("type_masks", ()))):
                        nt_f["requires_synchro_type"] = True
                    if "NonTuner" in args[2]:
                        nt_f["requires_non_tuner"] = True
                if len(args) >= 5 and not _is_nil(args[4]):
                    nums2 = _numbers(args[4], funcs)
                    if nums2:
                        out["max_non_tuners"] = nums2[-1]
        elif "Xyz" in short:
            out["method"] = "xyz"
            out["known"] = True
            out["target_kind"] = "rank"
            if len(args) >= 4:
                rank = _numbers(args[2], funcs)
                ct = _numbers(args[3], funcs)
                out["rank"] = rank[0] if rank else None
                out["min_materials"] = ct[0] if ct else 2
                if len(args) >= 7:
                    mx = _numbers(args[6], funcs)
                    out["max_materials"] = mx[0] if mx else out["min_materials"]
                else:
                    out["max_materials"] = out["min_materials"]
                if len(args) >= 5 and not _is_nil(args[4]):
                    out["alter_filter"] = _filter_from_arg(args[4], funcs, "alter")
                if not _is_nil(args[1]):
                    out["material_filter"] = _filter_from_arg(args[1], funcs, "material")
                    out["unknown"].append("xyz_material_filter")
            else:
                out["unknown"].append("xyz_short_args")
        elif "Link" in short:
            out["method"] = "link"
            out["known"] = True
            out["target_kind"] = "link_rating"
            if len(args) >= 3:
                nums = _numbers(args[2], funcs)
                out["min_materials"] = nums[0] if nums else 1
                if len(args) >= 4:
                    nmax = _numbers(args[3], funcs)
                    out["max_materials"] = nmax[0] if nmax else None
                if len(args) >= 2 and not _is_nil(args[1]):
                    out["material_filter"] = _filter_from_arg(args[1], funcs, "link_material")
            else:
                out["unknown"].append("link_short_args")
        elif "Fusion" in short:
            out["method"] = "fusion"
            out["known"] = False
            out["unknown"].append("fusion_procedure_unmodelled")
        return out
    return out
