"""Unified terminal capability record A(S,T,C)."""
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Capability:
    kind: str
    card_id: int = 0
    card_name: str = ""
    effect_id: str = ""
    source: str = "v2_ast"
    evidence: str = "V0_v2_ast"
    state: str = "abstract"
    subtypes: tuple = ()
    conditions: list = field(default_factory=list)
    response_events: list = field(default_factory=list)
    timing: str = ""
    costs: list = field(default_factory=list)
    resolution: list = field(default_factory=list)
    target_zone: str = ""
    target_scope: str = "single"
    target_count: Any = 1
    duration: str = ""
    uses: str = ""
    resource_costs: list = field(default_factory=list)
    dependencies: list = field(default_factory=list)
    followups: list = field(default_factory=list)
    state_changes: list = field(default_factory=list)
    unmodeled: list = field(default_factory=list)
    # impedance details
    removal_subtype: str = ""
    negate_mode: str = ""
    negate_scope: str = ""
    hardness: str = ""
    attached_processing: list = field(default_factory=list)
    # counting / provenance
    activation_group: str = ""
    counted: bool = True
    multi_card: bool = False
    branchy: bool = False
    helper_traced: bool = False
    generated_from: str = ""
    raw_handler: str = ""
    tags: list = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    def signature(self):
        return (self.kind, self.card_id, self.effect_id, self.subtypes,
                self.removal_subtype, self.negate_mode, self.negate_scope,
                self.hardness, self.target_scope, str(self.target_count))

    def to_dict(self):
        d = asdict(self)
        for k, v in list(d.items()):
            if isinstance(v, tuple):
                d[k] = list(v)
        return d


def cap(kind, **kw):
    return Capability(kind=kind, **kw)


def dedupe_caps(caps):
    seen, out = set(), []
    for c in caps:
        sig = c.signature()
        if sig in seen:
            continue
        seen.add(sig)
        out.append(c)
    return out


def group(caps, kind=None):
    if kind is None:
        return {k: [c for c in caps if c.kind == k]
                for k in sorted({c.kind for c in caps})}
    return [c for c in caps if c.kind == kind]


def is_impedance(c):
    return c.kind in ("removal", "grave_banish", "erase", "negate")


def cap_vector(caps):
    """Multidimensional outcome counts; never a single weighted score."""
    imp = [c for c in caps if is_impedance(c) and c.counted]
    return {
        "impedance": len(imp),
        "negate": sum(1 for c in imp if c.kind == "negate"),
        "removal": sum(1 for c in imp if c.kind == "removal"),
        "erase": sum(1 for c in imp if c.kind == "erase"),
        "grave_banish": sum(1 for c in imp if c.kind == "grave_banish"),
        "discard": sum(1 for c in caps if c.kind == "discard"),
        "locks": sum(1 for c in caps if c.kind == "lock"),
        "protections": sum(1 for c in caps if c.kind == "protection"),
        "recovery": sum(1 for c in caps if c.kind == "recovery"),
        "direct_wins": sum(1 for c in caps if c.kind == "direct_win"),
    }
