"""R25.7 action model: normalized legal actions from engine prompts/labels."""
from dataclasses import dataclass, asdict

PASS_LABELS = {"to_ep", "to_bp", "shuffle_hand", "no_chain", "finish"}
PHASE_PREFIXES = ("to_", "shuffle_", "no_")
CARD_PREFIXES = ("activate", "summon", "mset", "sset", "set", "spsummon",
                 "chain", "select", "place", "position")


@dataclass(frozen=True)
class Action:
    kind: str
    actor: int
    card: int = None
    location: str = None
    sequence: int = None
    desc: str = None
    raw: str = ""
    legal: bool = True

    def key(self):
        return (self.kind, self.actor, self.card, self.location,
                self.sequence, self.desc)


def _int_or_none(text):
    s = str(text)
    if s.startswith("c") and s[1:].isdigit():
        return int(s[1:])
    if s.isdigit():
        return int(s)
    return None


def parse_label(label, actor=None, prompt="SELECT_IDLECMD"):
    """Parse one engine choice label (e.g. activate:c36521307:2:0:d584340912)."""
    raw = str(label)
    parts = raw.split(":")
    head = parts[0]
    if head in ("to_ep", "to_bp", "shuffle_hand", "no_chain", "finish"):
        return Action("pass", actor, None, None, None, None, raw)
    if prompt == "SELECT_CHAIN" and head == "chain":
        # chain:<link>:c<code>:d<effect>:<loc>:<seq>
        desc = parts[3] if len(parts) > 3 else None
        loc = parts[4] if len(parts) > 4 else None
        seq = _int_or_none(parts[5]) if len(parts) > 5 else None
        return Action("activate", actor, _int_or_none(parts[2]) if len(parts) > 2
                      else None, loc, seq, desc, raw)
    if head in ("activate", "summon", "mset", "sset", "spsummon"):
        return Action(head, actor, _int_or_none(parts[1]) if len(parts) > 1
                      else None, parts[2] if len(parts) > 2 else None,
                      _int_or_none(parts[3]) if len(parts) > 3 else None,
                      parts[4] if len(parts) > 4 else None, raw)
    if head == "set":
        return Action("set", actor, _int_or_none(parts[1]) if len(parts) > 1
                      else None, None, None, None, raw)
    if head in ("select", "place", "position"):
        return Action(head, actor, None, None, None, None, raw)
    return Action("other", actor, None, None, None, None, raw)


def idle_actions(labels, actor=None):
    """All legal actions offered at an idle prompt, in label order."""
    return [parse_label(lab, actor=actor, prompt="SELECT_IDLECMD")
            for lab in (labels or ())]


def legal_action_count(labels, include_phase=False):
    """Count distinct card actions; phase/pass moves are excluded by default."""
    acts = [a for a in idle_actions(labels) if a.kind != "pass"]
    return len(acts) if include_phase else len(
        [a for a in acts if a.kind not in ("other",)])


def card_action_labels(labels):
    out = []
    for lab in labels or ():
        a = parse_label(lab)
        if a.kind not in ("pass", "other"):
            out.append(lab)
    return out


def to_dict(action):
    return asdict(action)
