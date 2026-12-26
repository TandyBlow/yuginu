"""Typed data interfaces for next-round count optimization (P11)."""
from dataclasses import asdict, dataclass, field


@dataclass
class HandCapability:
    deck_id: str
    hand: list
    status: str
    quick_tags: list = field(default_factory=list)
    best_units: dict = field(default_factory=dict)
    n_states: int = 0
    stats: dict = field(default_factory=dict)


@dataclass
class RouteRequirement:
    steps: int = 0
    deck: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)
    hand: dict = field(default_factory=dict)
    normal_used: bool = False
    hopt_used: dict = field(default_factory=dict)
    locks: list = field(default_factory=list)


@dataclass
class CardContribution:
    card: int
    change: str
    gained_tags: list = field(default_factory=list)
    lost_tags: list = field(default_factory=list)
    unit_delta: dict = field(default_factory=dict)
    base_status: str = ""
    changed_status: str = ""


@dataclass
class ReplacementResult:
    case: str
    role: str = ""
    source_card: int = 0
    target_card: int = 0
    target_in_hand: bool = True
    status: str = ""
    gained_tags: list = field(default_factory=list)
    lost_tags: list = field(default_factory=list)
    routes: int = 0


@dataclass
class ResourceCounterfactual:
    rid: str
    kind: str
    restriction: dict = field(default_factory=dict)
    tags_lost: list = field(default_factory=list)
    tags_gained: list = field(default_factory=list)
    used_in_continuation: bool = False
    no_use_found: bool = False
    status: str = ""


@dataclass
class InterruptionOutcome:
    hand_tag: str
    trap: str
    window: int
    activated: bool = False
    resources_changed: bool = False
    original_plan_interrupted: bool = False
    replan_expands: bool = False
    terminal_dropped: bool = False
    semantic_unknown: list = field(default_factory=list)
    new_uses: list = field(default_factory=list)


@dataclass
class TerminalCapability:
    route_id: str
    legal_units: dict = field(default_factory=dict)
    conditional_units: dict = field(default_factory=dict)
    behavior_units: dict = field(default_factory=dict)
    competition: list = field(default_factory=list)
    zones: dict = field(default_factory=dict)
    resources: dict = field(default_factory=dict)


def as_dict(obj):
    return asdict(obj)


def load_replacement_results(doc):
    out = []
    for c in (doc or {}).get("cases") or []:
        s = c.get("summary") or {}
        out.append(ReplacementResult(
            case=str(c.get("tag")), role="search_target_in_hand",
            status=str(c.get("status") or ""),
            routes=int(s.get("routes") or 0)))
    return out


def load_resource_counterfactuals(doc):
    out = []
    for r in (doc or {}).get("resources") or []:
        d = r.get("delta") or {}
        out.append(ResourceCounterfactual(
            rid=str(r.get("rid")), kind=str(r.get("kind")),
            restriction=r.get("restriction") or {},
            tags_lost=d.get("tags_lost") or [],
            tags_gained=d.get("tags_gained") or [],
            used_in_continuation=bool(r.get("used_in_continuation")),
            no_use_found=bool(r.get("no_use_found")),
            status=str(d.get("status") or "")))
    return out


def load_interruption_outcomes(doc):
    out = []
    for htag, h in ((doc or {}).get("hands") or {}).items():
        for a in h.get("activations") or []:
            oc = a.get("outcome") or {}
            out.append(InterruptionOutcome(
                hand_tag=str(htag), trap=str(a.get("trap")),
                window=int(a.get("activate_index") or 0),
                activated=bool(oc.get("activated_and_resolved")),
                resources_changed=bool(oc.get("resources_changed")),
                original_plan_interrupted=bool(
                    oc.get("original_plan_interrupted")),
                replan_expands=bool(oc.get("replan_expands")),
                terminal_dropped=bool(oc.get("replan_terminal_dropped")),
                semantic_unknown=list(oc.get("semantic_unknown") or []),
                new_uses=list(a.get("new_uses_after") or [])))
    return out


def load_terminal_capabilities(doc):
    out = []
    for tag, p in ((doc or {}).get("profiles") or {}).items():
        out.append(TerminalCapability(
            route_id=str(p.get("route_id") or tag),
            legal_units=p.get("legal_units") or {},
            conditional_units=p.get("conditional_units") or {},
            behavior_units=p.get("behavior_units") or {},
            competition=p.get("competition") or [],
            zones=p.get("zones") or {}, resources=p.get("resources") or {}))
    return out
