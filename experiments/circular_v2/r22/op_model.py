"""Normalized action ops and prompt matching for R22 tactics."""
import re

from . import card_meta as CM

CARD_LOC = {"DECK": 1, "HAND": 2, "MZONE": 4, "SZONE": 8,
            "GRAVE": 16, "REMOVED": 32, "EXTRA": 64, "FZONE": 128}
LOC_NAME = {1: "deck", 2: "hand", 4: "mzone", 8: "szone", 16: "grave",
            32: "removed", 64: "extra", 128: "fzone"}

_TYPE_RE = re.compile(r"^(activate|chain|summon|mset|sset|reposition|spsummon|"
                      r"place|position|select|select_sum|unselect_pick|"
                      r"attack|direct_attack|yes|no|option|effectyn|"
                      r"select_chain|to_bp|to_ep|to_m2|finish|cancel|"
                      r"no_chain|select_place|select_position|select_card)")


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


def op_matches(op, prompt, choice):
    """Return (ok, specificity) if choice satisfies op at prompt."""
    pname = (prompt or {}).get("name")
    if op.get("prompt") and pname and op["prompt"] != pname:
        return False, 0
    t = op.get("type")
    lab = str(choice.get("label", ""))
    ct = parse_label(lab, prompt)
    if t == "chain":
        if ct["type"] != "chain":
            return False, 0
        if op.get("code") and ct.get("code") != op["code"]:
            return False, 0
        if op.get("desc") is not None and ct.get("desc") is not None and \
                op["desc"] != ct["desc"]:
            return False, 0
        return True, 3
    if t in ("activate", "summon", "mset", "sset", "spsummon", "reposition"):
        if ct["type"] != t:
            return False, 0
        if op.get("code") and ct.get("code") != op["code"]:
            return False, 0
        if t == "activate" and op.get("desc") is not None and \
                ct.get("desc") is not None and op["desc"] != ct["desc"]:
            return False, 0
        return True, 3
    if t in ("select", "unselect_pick", "select_sum"):
        if pname and pname not in (
                "SELECT_CARD", "SELECT_TRIBUTE", "SELECT_RELEASE",
                "SELECT_SUM", "SELECT_UNSELECT_CARD", "SELECT_UNSELECT",
                "SELECT_DISFIELD", "SELECT_SPSUMMON_CARD", "SELECT_FUSION",
                "SELECT_SYNCHRO", "SELECT_XYZ", "SELECT_LINK",
                "SELECT_MATERIAL"):
            return False, 0
        if op.get("role"):
            if not _pred_match(op, choice):
                return False, 0
            mrule = (op.get("role") or {}).get("material_rule") or {}
            if mrule.get("kind") == "link":
                cc = _choice_codes(choice)
                if cc and not CM.type_flags(cc[0]).get("link"):
                    return True, 4
                return True, 1
            cc = _choice_codes(choice)
            oc = _op_codes(op)
            if oc and sorted(oc) == cc:
                return True, 3
            return True, 2
        oc, cc = _op_codes(op), _choice_codes(choice)
        if oc:
            if sorted(oc) != cc:
                return False, 0
            return True, 3
        if op.get("count") and len(cc) != op["count"]:
            return False, 0
        return True, 2
    if t in ("place", "select_place"):
        if not lab.startswith("place:"):
            return False, 0
        if op.get("player") is not None and ct.get("player") != op["player"]:
            return False, 0
        if op.get("loc") is not None and ct.get("loc") != op["loc"]:
            return False, 0
        spec = 3 if ct.get("seq") == op.get("seq") else 2
        return True, spec
    if t in ("position", "select_position"):
        if not lab.startswith("position:"):
            return False, 0
        if op.get("value") is not None and ct.get("value") != op["value"]:
            return False, 0
        return True, 3
    if t in ("yes", "no", "option", "effectyn"):
        if op.get("code") is not None and ct.get("code") is not None and \
                op.get("code") != ct.get("code"):
            return False, 0
        if t in ("effectyn", "option"):
            if not lab.startswith(t):
                return False, 0
            if op.get("value") is not None:
                tail = lab.split(":", 1)[1] if ":" in lab else ""
                if tail and tail.split(":")[0] != str(op["value"]):
                    return False, 0
            return True, 3
        if t == "yes":
            if not lab.startswith("yes"):
                return False, 0
            return True, 3
        if not lab.startswith("no") and not lab.startswith("cancel"):
            return False, 0
        return True, 3
    if t == "attack":
        if not lab.startswith("attack:"):
            return False, 0
        if op.get("code") and ct.get("code") != op["code"]:
            return False, 0
        return True, 3
    if t == "direct_attack":
        return lab == "direct_attack", 3
    if t in ("to_bp", "to_ep", "to_m2", "finish", "cancel", "no_chain"):
        return lab == t, 3
    return (lab == op.get("label")), 1


def eng_prefix(lab, t):
    if t == "yes" and lab.startswith("yes"):
        return "yes"
    if t == "no" and (lab.startswith("no") or lab.startswith("cancel")):
        return "no"
    return lab.split(":", 1)[0]


def best_match(ops, prompt, legal):
    """Find best (op_index, choice_index, spec) among pending ops/choices."""
    best = None
    for oi, op in enumerate(ops):
        for ci, ch in enumerate(legal):
            ok, spec = op_matches(op, prompt, ch)
            if not ok:
                continue
            # prefer earlier pending ops, then specificity
            score = (spec, -oi)
            if best is None or score > best[0]:
                best = (score, oi, ci)
    return best
