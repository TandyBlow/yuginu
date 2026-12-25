"""Protection, lock, discard, recovery and direct-win semantic audit."""
from . import cap_cache as CC
from . import paths

PROTECT_CARDS = [16643334, 11738489, 13203964, 84815190, 50954680,
                 24092792, 48995978, 6165656, 15381421]
LOCK_CARDS = [59581480, 13597785, 85976588, 56651978, 17946349]
WIN_CARDS = [48995978, 6165656]


def _caps(cid):
    return [c.to_dict() for c in CC.caps_for(cid)]


def _protect_block(promises, subtypes):
    s = set(subtypes)
    out = {}
    for name in ("destroy_effect", "target_banish", "non_target_send",
                 "battle_destroy", "tribute_cost", "own_effect"):
        if name == "destroy_effect":
            out[name] = bool({"indestructible_effect", "immune_effect",
                              "destroy_replacement", "immune_all"} & s)
        elif name == "target_banish":
            out[name] = bool({"target", "immune_effect", "immune_all"} & s)
        elif name == "non_target_send":
            out[name] = bool({"immune_effect", "immune_all"} & s)
        elif name == "battle_destroy":
            out[name] = bool({"indestructible_battle", "leave_replacement",
                              "immune_all"} & s)
        elif name == "tribute_cost":
            out[name] = bool("immune_all" in s)
        else:
            out[name] = False
    return out


def protection_audit():
    out = {}
    for cid in PROTECT_CARDS:
        caps = _caps(cid)
        prot = [c for c in caps if c["kind"] == "protection"]
        subs = sorted({s for c in prot for s in (c.get("subtypes") or ())})
        out[str(cid)] = {
            "name": CC.name(cid),
            "protections": [{"effect_id": c["effect_id"],
                             "subtypes": c["subtypes"],
                             "state": c["state"],
                             "duration": c["duration"],
                             "conditions": c["conditions"]} for c in prot],
            "blocks": _protect_block(True, subs),
            "note": "protection does not imply cannot leave/be handled",
        }
    return out


def lock_discard_audit():
    out = {}
    for cid in LOCK_CARDS:
        caps = _caps(cid)
        out[str(cid)] = {
            "name": CC.name(cid),
            "locks": [{"effect_id": c["effect_id"],
                       "subtypes": c["subtypes"], "state": c["state"],
                       "duration": c["duration"]} for c in caps
                      if c["kind"] == "lock"],
            "discard": [{"effect_id": c["effect_id"],
                         "target_scope": c["target_scope"],
                         "target_count": c["target_count"],
                         "subtypes": c["subtypes"],
                         "tags": c["tags"]} for c in caps
                        if c["kind"] == "discard"],
            "removal": [{"effect_id": c["effect_id"],
                         "removal_subtype": c["removal_subtype"],
                         "target_zone": c["target_zone"],
                         "target_scope": c["target_scope"]}
                        for c in caps if c["kind"] == "removal"],
        }
    return out


def win_audit():
    out = {}
    for cid in WIN_CARDS:
        caps = _caps(cid)
        out[str(cid)] = {
            "name": CC.name(cid),
            "caps": [{"kind": c["kind"], "effect_id": c["effect_id"],
                      "resolution": c["resolution"],
                      "conditions": c["conditions"],
                      "state": c["state"]} for c in caps
                     if c["kind"] in ("direct_win", "burn", "removal")],
        }
    return out


def puppet_audit():
    out = []
    for cid, m in CC.meta().items():
        if "机关傀儡" not in (m.get("name") or ""):
            continue
        caps = [{"kind": c.kind, "effect_id": c.effect_id,
                 "amount": c.extra.get("amount"),
                 "subtypes": list(c.subtypes or ())}
                for c in CC.caps_for(cid)
                if c.kind in ("burn", "direct_win", "removal")]
        if caps:
            out.append({"id": cid, "name": m.get("name"), "caps": caps})
    return sorted(out, key=lambda x: x["id"])


def run():
    scan = paths.read_json(paths.OUT / "v2_scan_summary.json")
    out = {
        "schema": "r25_semantic_audit_v1",
        "scan": {k: scan[k] for k in (
            "elapsed_s", "cards_scanned", "totals", "subclasses",
            "unrecognized_v2_cards", "helper_traced_cards",
            "helper_traced_ratio", "branch_ambiguity_cards",
            "branch_ambiguity_ratio", "raw_fallback_cards", "examples")},
        "protection": protection_audit(),
        "locks_discard": lock_discard_audit(),
        "win": win_audit(),
        "puppet_cards": puppet_audit(),
        "rules": [
            "one independent impedance behavior = 1 unit",
            "one effect affecting multiple cards = 1 impedance unit",
            "discard/locks/protection/recovery never converted to fixed "
            "impedance counts",
            "protection != cannot leave/be handled",
            "direct win only when engine/script confirms win condition; "
            "theoretical burn is not declared a win",
        ],
    }
    paths.write_json(paths.OUT / "semantic_audit.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for k, v in d["protection"].items():
        print(k, v["name"], v["protections"], v["blocks"])
    print("wins", d["win"])
    print("puppets", len(d["puppet_cards"]))
