"""Choice encoding and active-player choice helpers for R11 runners."""
from ..choice_filter import p0_legal_choices


def choice_plain(choice):
    if choice is None:
        return None
    val = choice["value"]
    return {"kind": choice["kind"],
            "value": int(val) if choice["kind"] == "i" else bytes(val).hex()}


def choice_obj(rec):
    val = rec["value"]
    return {"kind": rec["kind"],
            "value": int(val) if rec["kind"] == "i" else bytes.fromhex(val)}


def _pick_pass(raw):
    for key in ("to_ep", "to_bp"):
        c = next((x for x in raw if x.get("label") == key), None)
        if c is not None:
            return c
    return None


def _choose_active(ex, p, raw, pass_mode):
    if pass_mode and p["name"] == "SELECT_IDLECMD":
        c = _pick_pass(raw)
        if c is not None:
            return c, "pass_phase", None
    if len(raw) == 1:
        choice = raw[0]
        mismatch = ex._absorb_auto(p, choice)
        if mismatch:
            return None, "auto_mismatch", mismatch
        return choice, "auto", None
    legal, meta = p0_legal_choices(p, ex.spec)
    if meta.get("blocked") or not legal:
        return None, "no_legal_choice", meta.get("blocked") or "none"
    choice, note, err, _st = ex._choose(p, legal, raw)
    return choice, note, err


