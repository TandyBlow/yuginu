"""R11 generic semantic enrichment: pendulum zones, pendulum summon, extra faceup."""
import re
import sys

from ..r10 import semantics_r10
from ..r8 import filter_parse
from ..r8.effect_parse import selection_calls
from .semantics_r11_parse import (_blocks, _option_choice,
                                   analyze_filter_text_r11, bind_orig)

_ORIG_ENRICH = None
_ORIG_FILTER = None


def _enrich_effect(e, pb, funcs):
    ranges = e.get("ranges") or ()
    op = pb["role_texts"].get("operation", "")
    cond = pb["role_texts"].get("condition", "")
    cost = pb["role_texts"].get("cost", "")
    target = pb["role_texts"].get("target", "")
    codes = e.get("codes") or ()
    actions = list(e.get("actions") or ())
    pzone = "LOCATION_PZONE" in ranges
    if pzone:
        e["source_locations"] = ["LOCATION_PZONE"]
        e["pzone_effect"] = True
        if re.search(r"Duel\.Destroy\(\s*c", op):
            e["pendulum_self_destroy"] = True
        if "Duel.Draw" in op and "SendtoGrave" in op:
            m = re.search(r"Duel\.Draw\([^,]+,\s*(\d+)", op)
            e["draw_n"] = int(m.group(1)) if m else 2
            e["discard_n"] = 1
            e["actions"] = ["pzone_destroy_draw"]
            e["selection"] = None
        elif "special_summon" in actions and e.get("pendulum_self_destroy"):
            oc = _option_choice(pb, funcs)
            if oc:
                e["option_choice"] = oc
    if "EFFECT_SPSUMMON_PROC" in codes and "LOCATION_EXTRA" in ranges and \
            "TYPE_FUSION" in cond and "TYPE_SYNCHRO" in cond and \
            "TYPE_XYZ" in cond:
        e["proc_summon"] = {"required_types": [0x40, 0x2000, 0x800000]}
        e["actions"] = ["proc_summon"]
    if "special_summon" in actions and re.search(r"Duel\.Destroy\(\s*c", op) \
            and not pzone:
        e["self_destroy"] = True
    if "cost_banish" in actions and cost:
        m = re.search(r"GetDecktopGroup\([^,]+,\s*(\d+)", cost)
        if m:
            e["cost_banish_deck"] = int(m.group(1))
    if "EVENT_TO_DECK" in codes and (
            "LOCATION_EXTRA" in cond or "IsFaceup" in cond):
        e["trigger_extra_faceup"] = True
        e["source_locations"] = ["extra_faceup"]
        if not e.get("actions"):
            e["actions"] = ["to_hand"]
    if e.get("kind", "").startswith("trigger") and \
            e.get("event") == "EVENT_SPSUMMON_SUCCESS" and \
            not e.get("trigger_event_filter"):
        f = analyze_filter_text_r11(cond)
        keep = {k: f.get(k) for k in ("setcards", "type_masks") if f.get(k)}
        if keep:
            e["trigger_event_filter"] = keep
    if e.get("selection") is None and "to_hand" in actions and op:
        lbl = pb.get("label")
        calls = selection_calls(op + "\n" + target, funcs, lbl)
        for c in calls:
            locs = list(c.get("locations") or ())
            if not set(locs) & {"LOCATION_GRAVE", "LOCATION_EXTRA",
                                "LOCATION_DECK"}:
                continue
            if "LOCATION_EXTRA" in locs and (
                    "IsFaceup" in (op + target) or "IsFaceupEx" in (op + target)):
                locs = ["LOCATION_EXTRA_FACEUP" if x == "LOCATION_EXTRA" else x
                        for x in locs]
            e["selection"] = {"call": c["call"], "locations": locs,
                              "filter": c["filter"]}
            break
    return e


def enrich_fact_r11(source, cid, fact):
    if _ORIG_ENRICH is not None:
        _ORIG_ENRICH(source, cid, fact)
    try:
        blocks, funcs = _blocks(source, cid)
    except Exception:
        return fact
    if not blocks:
        return fact
    for e in fact.get("effects", ()):
        pb = blocks.get(e.get("id"))
        if pb:
            _enrich_effect(e, pb, funcs)
    return fact


def rebind(old, new):
    for name, mod in list(sys.modules.items()):
        if not name.startswith("experiments.circular_v2."):
            continue
        for attr, val in list(vars(mod).items()):
            if attr.startswith("_ORIG"):
                continue
            if val is old:
                try:
                    setattr(mod, attr, new)
                except Exception:
                    pass


_ORIG_PATCHES_APPLY = None


def _install_layers():
    import experiments.circular_v2.r9.patches as r9p
    import experiments.circular_v2.r8.filters as f8
    import experiments.circular_v2.r8.effect_common as ec8
    import experiments.circular_v2.r8.effect_parse as ep8
    from . import pendulum, pendulum_exec, pendulum_ops
    filter_parse.analyze_filter_text = analyze_filter_text_r11
    if _ORIG_FILTER is not None:
        rebind(_ORIG_FILTER, analyze_filter_text_r11)
    f8.analyze_filter_text = analyze_filter_text_r11
    ec8.analyze_filter_text = analyze_filter_text_r11
    ep8.analyze_filter_text = analyze_filter_text_r11
    r9p.enrich_fact = enrich_fact_r11
    pendulum.install()
    pendulum_ops.install()
    pendulum_exec.install()


def _patches_apply_wrapper(*args, **kwargs):
    out = _ORIG_PATCHES_APPLY(*args, **kwargs)
    _install_layers()
    return out


def apply():
    global _ORIG_ENRICH, _ORIG_PATCHES_APPLY, _ORIG_FILTER
    semantics_r10.apply()
    import experiments.circular_v2.r9.patches as r9p
    if _ORIG_ENRICH is None:
        _ORIG_ENRICH = r9p.enrich_fact
    if _ORIG_FILTER is None and \
            filter_parse.analyze_filter_text is not analyze_filter_text_r11:
        _ORIG_FILTER = filter_parse.analyze_filter_text
    if _ORIG_FILTER is not None:
        bind_orig(_ORIG_FILTER)
    if _ORIG_PATCHES_APPLY is None:
        _ORIG_PATCHES_APPLY = r9p.apply
    _install_layers()
    r9p.apply = _patches_apply_wrapper
    return {"pendulum": True, "multi_setcard": True, "extra_faceup": True}
