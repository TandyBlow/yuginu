"""Recovery, direct-win and burn part of raw-Lua fallback."""
import re

from . import model as M


def _base(card_id, meta, kind, eid, **kw):
    d = dict(kind=kind, card_id=card_id, card_name=meta.get("name", ""),
             effect_id=eid, source="raw_lua", evidence="V0_raw_lua",
             state="needs_setup")
    d.update(kw)
    return M.Capability(**d)


def extract_raw_more(card_id, meta, lua, base):
    caps = []
    text = lua or ""
    # recovery / search / revive
    rec = []
    if "Duel.Recover(" in text:
        rec.append("recover_lp")
    if "Duel.Draw(" in text:
        rec.append("draw")
    if re.search(r"Duel\.SpecialSummon\w*\s*\([^)]*LOCATION_GRAVE", text) \
            or "SelectTarget(tp,s.spfilter,tp,LOCATION_GRAVE" in text \
            or "LOCATION_DECK+LOCATION_HAND+LOCATION_GRAVE" in text:
        rec.append("revive_gy")
    if "SelectMatchingCard" in text and "LOCATION_DECK" in text \
            and ("SendtoHand" in text or "SpecialSummon" in text):
        rec.append("search_deck")
    if rec:
        caps.append(_base(card_id, meta, "recovery", "raw_recovery",
                          subtypes=tuple(dict.fromkeys(rec)),
                          resolution=list(dict.fromkeys(rec)),
                          target_zone="self", target_scope="self",
                          activation_group="%d:raw:recovery" % card_id,
                          tags=["recovery"], raw_handler="raw",
                          extra={"raw": True}))
    # direct win / burn
    if "Duel.Win(" in text:
        reasons = re.findall(r"Win\s*\([^,]+,\s*([^)]+)\)", text)
        caps.append(_base(card_id, meta, "direct_win", "raw_win",
                          subtypes=("special_win",), resolution=["win"] + reasons,
                          target_zone="player", target_scope="self",
                          activation_group="%d:raw:win" % card_id,
                          tags=["direct_win"], branchy="if " in text,
                          raw_handler="raw", extra={"raw": True}))
    if "Duel.Damage(" in text or "Duel.Burn(" in text:
        caps.append(_base(card_id, meta, "burn", "raw_burn",
                          subtypes=("effect",), resolution=["damage"],
                          target_zone="player", target_scope="self",
                          activation_group="%d:raw:burn" % card_id,
                          tags=["burn"], raw_handler="raw",
                          extra={"raw": True}))
    return caps
