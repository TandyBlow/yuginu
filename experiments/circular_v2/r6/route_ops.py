"""Semantic operation representation for route migration."""
import re

CODE_RE = re.compile(r"c(\d+)")
CARD_RE = re.compile(r"c(\d+)(?:@p(\d+):(\d+):(\d+))?")
PASS = ("no_chain", "cancel", "finish")
PHASE = ("to_ep", "to_bp")


def label_codes(label):
    return sorted({int(x) for x in CODE_RE.findall(label or "")})


def is_pass(label):
    if label is None:
        return True
    return label in PASS or label.startswith("no_chain") or \
        label.startswith("no:") or label in ("no",)


def _card_meta(label):
    out = []
    for code, p, loc, seq in CARD_RE.findall(label or ""):
        out.append({"code": int(code), "player": p, "loc": loc, "seq": seq})
    return out


def _norm_prompt_label(label):
    # Strip concrete card indices while keeping prompt action and card codes.
    return re.sub(r"@p\d+:\d+:\d+", "", label or "")


def op_from_step(pt, label, player=None, step=None):
    if is_pass(label):
        return None
    pref = (label or "").split(":", 1)[0]
    codes = label_codes(label)
    meta = _card_meta(label)
    base = {"pt": pt, "label": label, "player": player, "step": step,
            "codes": codes, "meta": meta, "prefix": pref}
    if pt == "SELECT_IDLECMD":
        action = pref
        if action in PHASE:
            return {**base, "kind": "phase", "action": action}
        return {**base, "kind": "idle", "action": action}
    if pt == "SELECT_CHAIN":
        parts = (label or "").split(":")
        desc = parts[2] if len(parts) > 2 and pref == "chain" else None
        # chain:index:cCode:desc:loc:seq
        if pref == "chain" and len(parts) >= 4:
            desc = parts[3]
        return {**base, "kind": "chain", "desc": desc}
    if pt == "SELECT_EFFECTYN":
        return {**base, "kind": "effectyn", "answer": pref}
    if pt == "SELECT_YESNO":
        return {**base, "kind": "yesno", "answer": pref}
    if pt == "SELECT_PLACE":
        parts = (label or "").split(":")
        body = parts[1] if len(parts) > 1 else ""
        vals = body.split("/")
        return {**base, "kind": "place", "place_body": body,
                "loc": vals[1] if len(vals) > 2 else None,
                "seq": vals[2] if len(vals) > 2 else None}
    if pt == "SELECT_POSITION":
        return {**base, "kind": "position", "position": pref}
    if pt in ("SELECT_OPTION", "SELECT_NUMBER_OPTION"):
        return {**base, "kind": "option", "option": label}
    if pt == "SELECT_UNSELECT_CARD" and pref == "unselect_pick":
        return {**base, "kind": "select", "sub": "unselect_pick"}
    if pt.startswith("SELECT_"):
        return {**base, "kind": "select", "sub": pref}
    return {**base, "kind": "generic", "sub": pref}


def _choice_match(op, raw, prompt_name):
    kind = op["kind"]
    pref = op["prefix"]
    if kind == "idle":
        want = (op["action"], tuple(op["codes"]))
        for c in raw:
            p = c["label"].split(":", 1)[0]
            if p == pref and tuple(label_codes(c["label"])) == want[1]:
                return c, "exact_code"
        return None
    if kind == "chain":
        want_codes = tuple(op["codes"])
        want_desc = op.get("desc")
        for c in raw:
            p = c["label"].split(":", 1)[0]
            if p != "chain" or tuple(label_codes(c["label"])) != want_codes:
                continue
            parts = c["label"].split(":")
            desc = parts[3] if len(parts) >= 4 else None
            if want_desc is None or desc == want_desc:
                return c, "exact_code"
        for c in raw:
            p = c["label"].split(":", 1)[0]
            if p == "chain" and tuple(label_codes(c["label"])) == want_codes:
                return c, "code_desc_shift"
        return None
    if kind in ("select", "effectyn", "yesno", "generic"):
        if kind in ("effectyn", "yesno"):
            for c in raw:
                if c["label"] == op["label"]:
                    return c, "exact"
        want_answer = op.get("answer")
        want_codes = tuple(op["codes"])
        for c in raw:
            p = c["label"].split(":", 1)[0]
            if kind in ("effectyn", "yesno") and want_answer and p != want_answer:
                continue
            if want_codes and tuple(label_codes(c["label"])) == want_codes:
                return c, "exact_code"
        if kind == "select":
            # Fall back to prompt action + normalized label for code-less choices.
            for c in raw:
                if _norm_prompt_label(c["label"]) == _norm_prompt_label(op["label"]):
                    return c, "norm_label"
        return None
    if kind == "place":
        same_loc = []
        for c in raw:
            parts = c["label"].split(":")
            if parts[0] != "place" or len(parts) < 2:
                continue
            vals = parts[1].split("/")
            if len(vals) > 2 and vals[1] == op.get("loc"):
                if vals[2] == op.get("seq"):
                    return c, "exact_zone"
                same_loc.append(c)
        if same_loc:
            return same_loc[0], "zone_index_shift"
        return None
    if kind == "position":
        for c in raw:
            if c["label"] == op["label"]:
                return c, "exact"
        return None
    if kind in ("option", "phase"):
        for c in raw:
            if c["label"] == op["label"]:
                return c, "exact"
        return None
    return None


def match_op(op, raw, prompt_name):
    if not raw:
        return None, None
    # Prompt names are a strong structural signal.
    if op["pt"] != prompt_name and op["kind"] not in ("select",):
        return None, None
    got = _choice_match(op, raw, prompt_name)
    return got if isinstance(got, tuple) else (None, None)


def pass_choice(raw):
    for c in raw or ():
        lab = c["label"]
        if lab in ("no_chain", "no:", "cancel", "finish", "no") or \
                lab.startswith("no_chain"):
            return c
    return None
