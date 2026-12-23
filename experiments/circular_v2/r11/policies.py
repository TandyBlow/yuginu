"""Legal-information interference policies and public-state views."""
from ..r6.continuation_util import _pref_choice

DECLINE_LABELS = ("no_chain", "no:", "cancel", "finish", "place:none")
RESPONSE_PROMPTS = ("SELECT_CHAIN", "SELECT_EFFECTYN", "SELECT_YESNO")


def is_decline_label(label):
    lab = label or ""
    return any(lab == x or lab.startswith(x) for x in DECLINE_LABELS)


def decline_choice(raw):
    c = _pref_choice(raw)
    if c is not None:
        return c
    for x in raw:
        if is_decline_label(x.get("label")):
            return x
    return raw[0] if raw else None


def response_options(prompt_name, raw):
    if prompt_name not in RESPONSE_PROMPTS:
        return []
    return [c for c in raw if not is_decline_label(c.get("label"))]


def public_state(snap):
    """Visible state only: opponent hidden hand codes and deck order removed."""
    if snap is None:
        return {}
    zones = snap.get("zones") or {}
    z0 = zones.get("0") or {}
    z1 = zones.get("1") or {}
    return {
        "turn_player": snap.get("turn_player"),
        "phase": snap.get("phase"),
        "turn_count": snap.get("turn_count"),
        "lp": list(snap.get("lp") or []),
        "my_field": [int(c["code"]) for c in z0.get("mzone", ())],
        "my_szone": [int(c["code"]) for c in z0.get("szone", ())],
        "my_hand": [int(c["code"]) for c in z0.get("hand", ())],
        "opp_field": [int(c["code"]) for c in z1.get("mzone", ())],
        "opp_szone": [int(c["code"]) for c in z1.get("szone", ())],
        "opp_hand_count": len(z1.get("hand", ())),
        "opp_deck_count": (snap.get("deck_counts") or [0, 0])[1],
        "chain": snap.get("chain") or [],
    }


class ResponsePolicy:
    """Public-info response policy: never reads opponent hand or deck order."""

    def __init__(self, mode="decline", budget=0, action_keywords=(),
                 option_index=0):
        self.mode = mode
        self.budget = int(budget)
        self.option_index = int(option_index)
        self.action_keywords = tuple(action_keywords)
        self.used = 0
        self.active = False
        self.log = []
        self.last_public_action = None

    def _should_wait(self, pub=None):
        if not self.action_keywords:
            return False
        pub = pub or {}
        if "field" in self.action_keywords:
            return not (pub.get("opp_field") or pub.get("opp_szone"))
        return False

    def __call__(self, p, raw, snap, session, ev):
        name = p.get("name")
        pub = public_state(snap)
        opts = response_options(name, raw)
        if opts and self.mode != "decline":
            own = set(pub.get("my_field") or ()) | set(
                pub.get("my_szone") or ()) | set(pub.get("my_hand") or ())
            if session is not None and session.chain_active and                     any(int(c) in own for c in session.chain_active):
                self.log.append({"prompt": name, "act": False,
                                 "reason": "own_chain_active"})
                return decline_choice(raw)
            if self.used >= self.budget or self._should_wait(pub):
                choice = decline_choice(raw)
                self.log.append({"prompt": name, "act": False,
                                 "reason": "budget_or_wait"})
                return choice
            idx = self.option_index if self.option_index < len(opts) else 0
            choice = opts[idx]
            self.used += 1
            self.active = True
            self.log.append({"prompt": name, "act": True,
                             "label": choice.get("label"),
                             "public_my_field": pub.get("my_field"),
                             "public_opp_field": pub.get("opp_field"),
                             "public_opp_hand_count": pub.get("opp_hand_count")})
            return choice
        if self.active and name not in RESPONSE_PROMPTS:
            labs = [c for c in raw if not is_decline_label(c.get("label"))]
            if name in ("SELECT_CARD", "SELECT_SUM"):
                opp = [c for c in labs if "@p1" in (c.get("label") or "")]
                pick = (opp or labs or raw)[0]
            elif name == "SELECT_UNSELECT_CARD":
                picks = [c for c in labs if (c.get("label") or "").startswith(
                    ("unselect_pick", "select:"))]
                pick = (picks or labs or raw)[0]
            else:
                pick = (labs or raw)[0]
            self.log.append({"prompt": name, "act": "resolve",
                             "label": pick.get("label")})
            return pick
        if self.active and name in RESPONSE_PROMPTS and not opts:
            self.active = False
        if p.get("player") == 1 and name == "SELECT_IDLECMD":
            self.active = False
        if name == "SELECT_IDLECMD":
            self.last_public_action = None
        return decline_choice(raw)


class PerfectInfoPolicy(ResponsePolicy):
    """Diagnostic-only oracle using the hidden opponent plan target step."""

    def __init__(self, target_codes=(), budget=3):
        super().__init__(mode="first_legal", budget=budget)
        self.target_codes = set(int(x) for x in target_codes)

    def __call__(self, p, raw, snap, session, ev):
        opts = response_options(p.get("name"), raw)
        if opts and self.used < self.budget:
            hit = None
            for c in opts:
                lab = c.get("label", "")
                if any(str(t) in lab for t in self.target_codes):
                    hit = c
                    break
            if hit is None and self.target_codes:
                return decline_choice(raw)
            choice = hit or opts[0]
            self.used += 1
            self.active = True
            self.log.append({"prompt": p.get("name"), "act": True,
                             "label": choice.get("label"), "oracle": True})
            return choice
        return super().__call__(p, raw, snap, session, ev)


def public_info_signature(policy_log):
    """Decisions must be reproducible from public fields alone."""
    return [(r.get("prompt"), r.get("act"), r.get("label"),
             tuple(r.get("public_my_field") or ()),
             tuple(r.get("public_opp_field") or ()),
             r.get("public_opp_hand_count")) for r in policy_log]
