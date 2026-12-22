"""Auto-extract short reusable combo templates from program-discovered traces."""
from .template_preconditions import _find_loc, _preconditions
from .template_replay import (parse_label, parse_units, replay_prefix_states,
                              resource_delta, state_has)


def _norm_entry(ent, before, spec, facts):
    info = parse_label(ent["label"])
    forbidden = {int(x) for x in spec.get("forbidden", ())}
    codes = [int(x) for x in info.get("codes") or ()]
    if info.get("code") and info["code"] not in codes:
        codes.append(int(info["code"]))
    wildcard = bool(codes) and all(c in forbidden for c in codes)
    actor = int(info["code"]) if info.get("code") else None
    locs = list(info.get("locations") or ())
    if not locs and actor is not None and info["prefix"] in (
            "activate", "chain", "yes", "spsummon", "summon"):
        extra = {int(x) for x in spec.get("extra", ())}
        if actor in extra:
            locs = ["extra"]
        else:
            found = _find_loc(before, actor)
            if found:
                locs = [found]
    return {
        "pt": ent["pt"], "prefix": info["prefix"], "code": info.get("code"),
        "codes": codes, "desc_idx": info.get("desc_idx"), "locs": locs,
        "seqs": list(info.get("seqs") or ()), "place": info.get("place"),
        "position": info.get("position"), "tribute": info.get("tribute"),
        "wildcard": wildcard,
    }


def _template_for_range(units, specs, facts, start, end, tid):
    sub = units[start:end]
    entries = [_norm_entry(e, u["before"], specs, facts)
               for u in sub for e in u["entries"]]
    before, after = sub[0]["before"], sub[-1]["after"]
    res = resource_delta(before, after)
    pre = _preconditions(sub, specs, facts)
    locks = []
    for u in sub:
        for e in u["entries"]:
            info = parse_label(e["label"])
            if info.get("code") in facts:
                locks.extend(facts[int(info["code"])].get("self_locks", ()))
    followups = []
    moved = set(res["consumed"]) | set(res["produced"])
    for code in sorted(moved):
        fact = facts.get(int(code)) or {}
        for e in fact.get("effects", ()):
            if e.get("event") in ("EVENT_BE_MATERIAL", "EVENT_SUMMON_SUCCESS",
                                  "EVENT_SPSUMMON_SUCCESS"):
                followups.append({"code": int(code), "effect_id": e["id"],
                                  "event": e["event"], "kind": e["kind"]})
    return {
        "id": tid, "source": "program_discovered",
        "length_units": len(sub), "unit_range": [start, end],
        "unit_summaries": [
            {"unit": u["index"],
             "entries": [e["label"] for e in u["entries"]]}
            for u in sub],
        "entries": entries, "preconditions": pre, "resources": res,
        "self_locks": locks, "count_limits": pre["count_limits_used"],
        "followups": followups,
        "unit_before": before, "unit_after": after,
        "wildcards": sum(1 for e in entries if e["wildcard"]),
    }


def _signature(tpl):
    return tuple((e["pt"], e["prefix"], tuple(e["codes"]),
                  e["desc_idx"], e["place"], e["position"], e["wildcard"])
                 for e in tpl["entries"])


def extract_templates(spec, prefix, index, facts=None, source_tag="program",
                      lengths=(1, 2, 3), chain_block=3, root=None, corpus=None,
                      snaps=None):
    if facts is None:
        codes = set(spec.get("hand", ())) | set(spec.get("deck", ())) | \
            set(spec.get("extra", ()))
        for ent in prefix:
            info = parse_label(ent.get("label", ""))
            codes.update(c for c in info.get("codes") or () if c)
            if info.get("code"):
                codes.add(info["code"])
        facts = index.load_all(codes)
    if snaps is None:
        replay = replay_prefix_states(spec, prefix, root=root, corpus=corpus)
        snaps = replay["snaps"]
    units = parse_units(prefix, snaps)
    templates, by_sig = [], {}
    for ln in lengths:
        for i in range(0, len(units) - ln + 1):
            tpl = _template_for_range(units, spec, facts, i, i + ln,
                                      f"T{ln}_{i}")
            tpl["source_tag"] = source_tag
            sig = _signature(tpl)
            if sig in by_sig:
                by_sig[sig]["occurrences"].append([i, i + ln])
                continue
            tpl["occurrences"] = [[i, i + ln]]
            by_sig[sig] = tpl
            templates.append(tpl)
    chain = []
    i = 0
    while i < len(units):
        end = min(len(units), i + chain_block)
        tpl = _template_for_range(units, spec, facts, i, end, f"C{i}")
        tpl["source_tag"] = source_tag
        tpl["wildcards"] = sum(1 for e in tpl["entries"] if e["wildcard"])
        chain.append(tpl)
        i = end
    unit_chain = [_template_for_range(units, spec, facts, i, i + 1,
                                      f"U{i}")
                  for i in range(len(units))]
    return {
        "schema": "r7_templates_v1", "source_tag": source_tag,
        "prefix_len": len(prefix), "unit_count": len(units),
        "units": [{"index": u["index"],
                   "entries": [e["label"] for e in u["entries"]]}
                  for u in units],
        "templates": templates, "unique_templates": len(templates),
        "chain": chain, "chain_blocks": len(chain),
        "unit_templates": unit_chain,
        "root": str(root) if root else None,
    }
