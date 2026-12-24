"""Public execute_tactic entry point."""


def execute_tactic(duel_state, tactic, repair_budget=120, tier="T2",
                   **kwargs):
    """Generic entry: duel_state={'spec':..., 'prefix':...} or live runner."""
    from . import plan_extract, plan_runner
    if hasattr(duel_state, "spec"):
        spec = duel_state.spec
        root_prefix = list(getattr(duel_state, "actions", []) or [])
    else:
        spec = duel_state.get("spec") if isinstance(duel_state, dict) \
            else duel_state
        root_prefix = duel_state.get("root_prefix",
                                     duel_state.get("prefix")) \
            if isinstance(duel_state, dict) else None
    plan = tactic if tactic.get("ops") is not None else \
        plan_extract.build_plan(tactic)
    return plan_runner.run_plan(spec, plan, root_prefix=root_prefix,
                                tier=tier, repair_budget=repair_budget,
                                **kwargs)
