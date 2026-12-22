"""Canonical state signatures for goal-less search."""
from .replay import prompt_hash
from .events import action_history

FIELD_LOCS = (4, 8)
OVERLAY_LOC = 132


def _freeze(v):
    if isinstance(v, dict):
        return tuple(sorted((k, _freeze(x)) for k, x in v.items()))
    if isinstance(v, (list, tuple)):
        return tuple(_freeze(x) for x in v)
    return v


def build_ref_map(snap):
    exact, by_code = {}, {}

    def add(p, loc, seq, code, fid, pos=None):
        exact[(p, loc, seq, code, pos)] = fid
        by_code.setdefault((p, loc, code), []).append(fid)

    for p in (0, 1):
        for loc, name in ((2, "hand"), (4, "mzone"), (8, "szone"),
                          (16, "grave"), (32, "removed"), (64, "extra")):
            for c in snap["zones"][str(p)][name]:
                add(p, loc, c["sequence"], c["code"], c["fid"])
                if name == "mzone":
                    for o in c["overlays"]:
                        add(p, OVERLAY_LOC, c["sequence"], o["code"], o["fid"], o["index"])
        for c in snap["deck_order"][p]:
            add(p, 1, c["sequence"], c["code"], c["fid"])
    return exact, by_code


def _ref_fid(ref, exact, by_code):
    code, p, loc, seq = ref["code"], ref["player"], ref["location"], ref["sequence"]
    pos = ref.get("position")
    if loc == OVERLAY_LOC:
        if pos is not None and (p, loc, seq, code, pos) in exact:
            return exact[(p, loc, seq, code, pos)]
        cands = by_code.get((p, loc, code))
        if cands:
            return cands[0] if len(cands) == 1 else ("multi", tuple(sorted(cands)))
        return ("code", code)
    k = (p, loc, seq, code, None)
    if k in exact:
        return exact[k]
    cands = by_code.get((p, loc, code))
    if cands:
        return cands[0] if len(cands) == 1 else ("multi", tuple(sorted(cands)))
    return ("code", code)


def _prompt_ref_fid(entry, exact, by_code):
    i = entry["info"]
    return _ref_fid({"code": entry["code"], "player": i["player"],
                     "location": i["location"], "sequence": i["sequence"],
                     "position": i.get("position")}, exact, by_code)


def _ref_identity(r):
    if "info" in r:
        i = r["info"]
        return (r["code"], i["player"], i["location"], i["sequence"], i.get("position"))
    return (r["code"], r["player"], r["location"], r["sequence"], r.get("position"))


def canon_action(choice, prompt, exact=None, by_code=None):
    label = choice["label"]
    prefix = label.split(":", 1)[0]
    mapped = sorted((_ref_identity(r) for r in choice.get("cards", ())), key=repr)
    if prefix in ("place", "position", "option", "rps", "number_option", "announce"):
        return (prefix, label)
    if prefix == "chain":
        parts = label.split(":")
        desc = parts[3] if len(parts) > 3 else ""
        return (prefix, tuple(mapped), desc)
    if prefix == "activate":
        desc = label.split(":d", 1)[1] if ":d" in label else ""
        return (prefix, tuple(mapped), desc)
    if prefix == "unselect_pick":
        i = int(label.split(":i")[-1]) if ":i" in label else -1
        nsel = len(prompt.get("select", ()))
        return (prefix, tuple(mapped), i < nsel)
    if prefix in ("yes", "no"):
        return (prefix, tuple(mapped), "" if mapped else label)
    if prefix in ("finish", "cancel", "no_chain", "to_ep", "to_bp"):
        return (prefix,)
    return (prefix, tuple(mapped))


def canon_prompt(prompt, choices, exact=None, by_code=None):
    acts = tuple(sorted((canon_action(c, prompt) for c in choices), key=repr))
    sel = tuple(sorted((_ref_identity(e) for e in prompt.get("select", ())), key=repr))
    unsel = tuple(sorted((_ref_identity(e) for e in prompt.get("unselect", ())), key=repr))
    flags = (prompt.get("min"), prompt.get("max"), bool(prompt.get("cancelable")),
             bool(prompt.get("finishable")), bool(prompt.get("to_bp")),
             bool(prompt.get("to_ep")), bool(prompt.get("can_shuffle")))
    return (prompt["type"], flags, acts, sel, unsel)


def _canon_zone(name, entries):
    if name == "mzone":
        return tuple((c["code"], c["sequence"], c["position"], c["disabled"],
                      tuple(o["code"] for o in c["overlays"]))
                     for c in entries)
    if name == "szone":
        return tuple((c["code"], c["sequence"], c["position"], c["disabled"])
                     for c in entries)
    return tuple(sorted((c["code"], c["position"], c["disabled"]) for c in entries))


def canon_snap(snap):
    zones = tuple((p, name, _canon_zone(name, snap["zones"][str(p)][name]))
                  for p in (0, 1)
                  for name in ("hand", "mzone", "szone", "grave", "removed", "extra"))
    deck = tuple(tuple((c["code"], c["sequence"]) for c in snap["deck_order"][p])
                 for p in (0, 1))
    dyn = tuple((fid, tuple(sorted(tuple(row) for row in rows)))
                for fid, rows in sorted(snap["dyn_effects"].items(), key=lambda kv: int(kv[0])))
    pe = tuple((k, tuple(sorted(tuple(row) for row in rows)))
               for k, rows in sorted(snap["player_effects"].items(), key=lambda kv: int(kv[0])))
    fl = tuple((k, tuple(sorted((code, v[0], v[1]) for code, v in rows.items())))
               for k, rows in sorted(snap["flags"].items(), key=lambda kv: (len(kv[0]), kv[0])))
    restr = tuple(sorted((p, tuple(sorted(d.items()))) for p, d in snap["restrictions"].items()))
    # chain_id is an engine counter, not state identity; excluding it lets
    # equivalent states reached in different sessions merge.
    chain = tuple((c["code"], c["controller"], c["location"], c["sequence"], c["position"],
                   tuple(t["code"] for t in c["targets"]),
                   c["target_player"], c["target_param"])
                  for c in snap["chain"])
    return (snap["turn_player"], snap["turn_count"], snap["phase"], tuple(snap["lp"]),
            tuple(snap["deck_counts"]), zones, deck, tuple(snap["normal_summon_activity"]),
            tuple(tuple(x) for x in snap["activity"]), dyn, pe, fl, restr, chain)


def tail_ctx(prefix, n=2):
    return tuple((e.get("pt"), e.get("kind"), e.get("value"), e.get("label"))
                 for e in prefix[-n:])


def state_key(snap, prompt, choices, events, chain_active, rng_count, mode="optimized",
              tail=None):
    th, ah = action_history(events)
    if mode == "conservative":
        body = (_freeze(snap), prompt_hash(prompt))
    else:
        body = (canon_snap(snap), canon_prompt(prompt, choices))
    return (body, th, ah, tuple(chain_active), rng_count, tail)


def rng_count(events):
    return sum(1 for e in events if e["kind"] in ("random_selected", "rng"))


def board_key(snap, events, chain_active, rng, mode="optimized"):
    th, ah = action_history(events)
    body = _freeze(snap) if mode == "conservative" else canon_snap(snap)
    return (body, th, ah, tuple(chain_active), rng)


def digest_key(key):
    import hashlib
    return hashlib.blake2b(repr(key).encode("utf-8"), digest_size=16).hexdigest()
