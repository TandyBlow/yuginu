"""天救龙 probability and avoidance probes (real engine)."""
import copy
from math import comb

from .continuation import Driver, _pref_choice, make_controlled_spec
from .core import (ELF_CAND, R6_RESULTS, load_r6_deck, read_json)
from .fulfillment_common import state_summary

TJ = 70088809
BASELINE_PREFIX_PREFIX = "e5688129"


def hand_prob(copies, deck_size, hand_size):
    if copies <= 0 or hand_size > deck_size:
        return 0.0
    return 1.0 - comb(deck_size - copies, hand_size) / comb(deck_size, hand_size)


def load_baseline(root):
    ad = read_json(R6_RESULTS / "search_a" /
                   "elf_cand_single_13597785.json")
    term = next(t for t in ad["terminals"]
                if t["prefix_sha256"].startswith(BASELINE_PREFIX_PREFIX))
    spec = copy.deepcopy(ad["spec"])
    spec["forbidden"] = set(spec.get("forbidden") or [])
    elf = load_r6_deck(ELF_CAND, root)
    spec["opp_hand"] = [TJ, 89631139, 89631139, 89631139, 89631139]
    spec["opp_extra"] = list(elf["extra"])
    spec["opp_deck"] = [89631139] * 30
    return {"terminal": term, "prefix": term["prefix"], "spec": spec,
            "elf": elf, "source_run": "elf_cand_single_13597785",
            "prefix_sha256": term["prefix_sha256"]}


def _probe_action(root, corpus, name, hand, field, code, chain_mode=False):
    elf = load_r6_deck(ELF_CAND, root)
    sp = make_controlled_spec(
        elf, hand, mzone=field,
        opp_hand=[TJ, 89631139, 89631139, 89631139, 89631139],
        opp_extra=list(elf["extra"]))
    drv = Driver(sp, root, corpus)
    rec = {"id": name, "notes": "opponent holds 天救龙 with full Synchro Extra",
           "tj_window_opened": False, "chain_choices": [],
           "core_errors": []}
    try:
        raw, err = drv.raw()
        if err:
            rec["error"] = err
            return rec
        if chain_mode:
            ch = next((c for c in raw
                       if f"c{code}" in c["label"]
                       and c["label"].startswith("chain")), None)
        else:
            ch = next((c for c in raw
                       if f"c{code}" in c["label"]
                       and c["label"].startswith("activate")), None)
        if ch is None:
            rec["error"] = "action_not_offered"
            rec["available"] = [c["label"] for c in raw][:12]
            return rec
        rec["chosen"] = ch["label"]
        drv.respond(ch, "probe_action")
        if f"c{code}" == f"c{56651978}":
            raw2, _ = drv.raw()
            if raw2 and drv.ev.get("prompt", {}).get("name") == "SELECT_CARD":
                drv.respond(raw2[0], "cost")
        for _ in range(12):
            if drv.ev["kind"] != "prompt":
                break
            p = drv.ev["prompt"]
            raw2, err2 = drv.raw()
            if err2:
                rec["error"] = err2
                break
            labs = [c["label"] for c in raw2]
            if p.get("player") == drv.opponent and p["name"] == "SELECT_CHAIN":
                rec["chain_choices"].append(labs[:8])
                if any(f"c{TJ}" in x for x in labs):
                    rec["tj_window_opened"] = True
            if p["name"] == "SELECT_IDLECMD":
                break
            if p["name"] == "SELECT_CHAIN":
                ch2 = _pref_choice(raw2) or raw2[0]
            elif p.get("player") == drv.self_player and p["name"] == "SELECT_PLACE":
                ch2 = raw2[0]
            elif p.get("player") == drv.self_player and p["name"] == "SELECT_CARD":
                ch2 = raw2[0]
            else:
                ch2 = _pref_choice(raw2) or raw2[0]
            drv.respond(ch2, "probe_settle")
        rec["core_errors"] = list(drv.session.core.errors)
        return rec
    finally:
        drv.close()


def avoidance_probes(root, corpus):
    elf = load_r6_deck(ELF_CAND, root)
    probes = []
    probes.append(_probe_action(
        root, corpus, "mzone_monster_effect",
        [89631139] * 5,
        [{"code": 13597785, "position": 1, "sequence": 2}],
        13597785, chain_mode=False))
    probes.append(_probe_action(
        root, corpus, "spell_effect",
        [64491754, 12375297, 89631139, 89631139, 89631139], [],
        64491754, chain_mode=False))
    probes.append(_probe_action(
        root, corpus, "hand_monster_effect",
        [56651978, 13597785, 89631139, 89631139, 89631139], [],
        56651978, chain_mode=True))
    base = load_baseline(root)
    drv = Driver(base["spec"], root, corpus)
    rec = {"id": "proactive_passive_no_mzone_effect",
           "notes": "summon 花诗 by procedure, then pass without activating its MZONE effect"}
    try:
        raw, _ = drv.raw()
        ch = next(c for c in raw if c["label"].startswith("spsummon:c13597785"))
        drv.respond(ch, "spsummon_huashi")
        tj_seen = []
        for _ in range(30):
            if drv.ev["kind"] != "prompt":
                break
            p = drv.ev["prompt"]
            raw, err = drv.raw()
            if err:
                break
            labs = [c["label"] for c in raw]
            if any(f"c{TJ}" in x for x in labs):
                tj_seen.append(labs[:6])
            if p.get("player") == drv.opponent and p["name"] == "SELECT_IDLECMD":
                rec["end_ok"] = True
                rec["end_snapshot"] = drv.session.snapshot2()
                break
            if p.get("player") == drv.self_player and p["name"] == "SELECT_IDLECMD":
                to_ep = next((c for c in raw if c["label"] == "to_ep"), None)
                if to_ep:
                    drv.respond(to_ep, "pass")
                    continue
            if p.get("player") == drv.self_player and p["name"] == "SELECT_POSITION":
                drv.respond(raw[0], "pos")
                continue
            drv.respond(_pref_choice(raw) or raw[0], "passive")
        if not rec.get("end_ok"):
            end = drv.end_to_opp_main()
            rec["reached_opponent_main"] = end.get("ok")
            rec["end_snapshot"] = end.get("snapshot")
        else:
            rec["reached_opponent_main"] = True
        rec["tj_windows_along_line"] = len(tj_seen)
        rec["state"] = state_summary(rec.get("end_snapshot") or
                                     drv.session.snapshot2())
        rec["core_errors"] = list(drv.session.core.errors)
        rec["checks"] = {
            "no_tj_window": len(tj_seen) == 0,
            "huashi_on_field": any(e["code"] == 13597785
                                   for e in rec["state"]["our_field"]),
            "tj_not_on_field": not any(e["code"] == TJ
                                       for e in rec["state"]["opp_field"]),
        }
        probes.append(rec)
    finally:
        drv.close()
    return probes


def probability_section(elf):
    copies = list(elf["main"]).count(TJ)
    deck_size = len(elf["main"])
    out = {"card": TJ, "copies_in_elfnote_main": copies,
           "deck_size": deck_size,
           "p_5": hand_prob(copies, deck_size, 5),
           "p_6": hand_prob(copies, deck_size, 6),
           "p_no_copy_5": 1.0 - hand_prob(copies, deck_size, 5)}
    out["formula"] = "1 - C(deck-copies, hand)/C(deck, hand)"
    out["notes"] = ("5 = opening hand; 6 = opening plus draw before opponent "
                    "main if going second; exact hypergeometric, no mulligan")
    return out
