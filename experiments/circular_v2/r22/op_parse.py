"""Parsed engine choices and role matching helpers."""
import re

CARD_LOC = {"DECK": 1, "HAND": 2, "MZONE": 4, "SZONE": 8,
            "GRAVE": 16, "REMOVED": 32, "EXTRA": 64, "FZONE": 128}
LOC_NAME = {1: "deck", 2: "hand", 4: "mzone", 8: "szone", 16: "grave",
            32: "removed", 64: "extra", 128: "fzone"}


def parse_label(label, prompt=None):
    """Parse an engine choice label into a stable type/code/desc structure."""
    lab = str(label)
    pname = (prompt or {}).get("name") if isinstance(prompt, dict) else prompt
    out = {"label": lab, "prompt": pname, "type": lab.split(":", 1)[0],
           "code": None, "desc": None, "player": None, "loc": None,
           "seq": None, "value": None, "codes": []}
    if lab.startswith("activate:") or lab.startswith("chain:"):
        parts = lab.split(":")
        m = re.search(r"c(\d+)", lab)
        if m:
            out["code"] = int(m.group(1))
        d = re.search(r"d(\d+)", lab)
        if d:
            out["desc"] = int(d.group(1))
        if lab.startswith("chain:") and len(parts) >= 2:
            out["chain_index"] = parts[1]
        if out["code"]:
            out["codes"] = [out["code"]]
    elif lab.split(":", 1)[0] in ("summon", "mset", "sset", "reposition",
                                  "spsummon", "attack"):
        parts = lab.split(":")
        m = re.search(r"c(\d+)", lab)
        if m:
            out["code"] = int(m.group(1))
            out["codes"] = [out["code"]]
        if len(parts) >= 4 and parts[2].isdigit() and parts[3].isdigit():
            out["loc"], out["seq"] = int(parts[2]), int(parts[3])
    elif lab.startswith("select:"):
        for m in re.finditer(r"c(\d+)@p(\d+):(\d+):(\d+)", lab):
            code, pl, loc, seq = map(int, m.groups())
            out["codes"].append(code)
    elif lab.startswith("place:"):
        parts = lab.split(":", 1)[1].split("/")
        if len(parts) == 3 and all(x.isdigit() for x in parts):
            out["player"], out["loc"], out["seq"] = map(int, parts)
    elif lab.startswith("position:"):
        out["value"] = int(lab.split(":", 1)[1])
    elif lab.startswith(("yes", "no")):
        out["value"] = lab
        m = re.search(r"c(\d+)", lab)
        if m:
            out["code"] = int(m.group(1))
            out["codes"] = [out["code"]]
    elif lab.startswith(("option:", "effectyn:")):
        tail = lab.split(":", 1)[1].split(":")[0]
        if tail.isdigit():
            out["value"] = int(tail)
    elif lab.startswith("attack:"):
        parts = lab.split(":")
        if len(parts) >= 3 and parts[1].startswith("c"):
            out["code"] = int(parts[1][1:])
            out["codes"] = [out["code"]]
            out["seq"] = int(parts[2]) if parts[2].isdigit() else None
    return out


def op_from_choice(choice, prompt, extra=None):
    """Build a compact op dict from a legal choice dict."""
    parsed = parse_label(choice.get("label", ""), prompt)
    op = {
        "prompt": parsed["prompt"],
        "type": parsed["type"],
        "label": parsed["label"],
        "codes": parsed["codes"],
        "code": parsed["code"],
        "desc": parsed["desc"],
        "player": (prompt or {}).get("player"),
        "loc": parsed["loc"], "seq": parsed["seq"],
        "value": parsed["value"],
        "cards": [{"code": c.get("code"),
                   "player": c.get("player"),
                   "location": c.get("location"),
                   "sequence": c.get("sequence")}
                  for c in (choice.get("cards") or [])],
    }
    if extra:
        op.update(extra)
    cards = choice.get("cards") or []
    if op.get("code") is None and len(cards) == 1 and \
            cards[0].get("code") is not None:
        op["code"] = int(cards[0]["code"])
        op["codes"] = [op["code"]]
    return op


def is_pass_op(op):
    t = op.get("type")
    if t in ("no_chain", "to_bp", "to_ep", "to_m2", "finish", "cancel",
             "no"):
        return True
    return False


def _choice_codes(choice):
    return sorted(int(c.get("code")) for c in (choice.get("cards") or [])
                  if c.get("code") is not None)


def _op_codes(op):
    return sorted(int(c) for c in (op.get("codes") or []) if c is not None)


def _role_matches(role, choice, prompt):
    if not role:
        return True
    cards = choice.get("cards") or []
    if role.get("location") is not None:
        if any(c.get("location") != role["location"] for c in cards):
            return False
    cnt = role.get("count")
    if cnt is not None:
        if role.get("at_least"):
            if len(cards) < cnt:
                return False
        elif len(cards) != cnt:
            return False
    pats = [p for p in (role.get("patterns") or [])
            if not str(p).startswith("zone:")]
    allowed = role.get("allowed")
    if allowed:
        for c in cards:
            if c.get("code") is not None and str(c.get("code")) not in allowed:
                return False
    if pats:
        try:
            from . import card_meta as CM
        except Exception:
            CM = None
        for c in cards:
            code = c.get("code")
            if code is None or CM is None:
                continue
            cp = set(CM.patterns(code))
            if not all(p in cp for p in pats):
                return False
    return True


def _pred_match(op, choice):
    return _role_matches(op.get("role"), choice, op.get("prompt"))
