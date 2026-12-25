"""Generic target/capability goal inference from deck + DB metadata."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import procedures as PR

from . import grant_rule as GR
from . import schema as S


def _xyz_proc(cid):
    try:
        spec = PR.procedure(int(cid))
    except Exception:
        return None
    return spec if spec.get("kind") == "xyz" else None


def infer_goals(deck, capability="negate", scope=None):
    """Find Xyz targets and materials that can grant the requested capability."""
    targets, sources = [], []
    for cid in sorted(set(deck.get("extra") or ())):
        spec = _xyz_proc(cid)
        if spec is not None:
            targets.append((int(cid), spec))
    for cid in sorted(set(deck.get("main") or ())):
        for cap in GR.grant_sources(cid):
            if cap.kind == capability and (scope is None or cap.negate_scope == scope):
                sources.append(int(cid))
    out = []
    for target, spec in targets:
        for source in sources:
            if spec.get("level") is not None and C.level(source) != spec.get("level"):
                continue
            if spec.get("filter") and not S.matches_filter(source, spec["filter"]):
                continue
            if not GR.grant_target_ok(source, target):
                continue
            out.append({
                "target": target, "goal_level": "G3",
                "granted_by": source, "material_card": source,
                "capability": capability, "scope": scope or "any",
            })
    return out
