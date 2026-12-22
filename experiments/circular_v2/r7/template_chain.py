"""Run extracted template blocks sequentially on a live engine session."""
from collections import Counter

from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from .template_exec import execute_template
from .template_match import _settle_between, check_preconditions
from .template_replay import compact_snapshot


def run_template_chain(templates, spec, root=None, corpus=None,
                       script_source="lua", allow_skip=True,
                       unit_templates=None, fallback_units=False):
    work = resolve_spec(spec, "optimized", True)
    session = DuelSession(work, mode="optimized", corpus=corpus, root=root,
                          extended=True, script_source=script_source,
                          strict_scripts=False, allow_missing_scripts=True)
    self_player = int(spec.get("self_player", 0))
    extra_pool = Counter(int(x) for x in spec.get("extra", ()))
    records, applied_blocks = [], 0

    def _refresh(ev_cur, next_tpl):
        ev2 = _settle_between(session, ev_cur, spec, next_tpl)
        st = compact_snapshot(session.snapshot2(), self_player)
        st["extra"] = [c for c, n in extra_pool.items() for _ in range(n)]
        return ev2, st

    try:
        ev = session.advance()
        state = compact_snapshot(session.snapshot2(), self_player)
        for ti, tpl in enumerate(templates):
            nxt = templates[ti + 1] if ti + 1 < len(templates) else None
            avoid_center = any(
                2 in (b.get("preconditions") or {}).get("center_zones_free", ())
                for b in templates[ti + 1:])
            pre_fail = check_preconditions(tpl, state, spec, extra_pool)
            if pre_fail:
                urange = tpl.get("unit_range")
                if fallback_units and unit_templates and urange:
                    unit_res = []
                    for ui in range(urange[0], urange[1]):
                        ut = unit_templates[ui]
                        ufail = check_preconditions(ut, state, spec, extra_pool)
                        if ufail:
                            unit_res.append({
                                "id": ut.get("id"), "status": "skipped_precondition",
                                "precondition_failures": ufail})
                            continue
                        avoid_u = avoid_center or any(
                            2 in (u.get("preconditions") or {}).get(
                                "center_zones_free", ())
                            for u in unit_templates[ui + 1:urange[1]])
                        ures = execute_template(ut, session, ev, spec, extra_pool,
                                                avoid_center=avoid_u)
                        ev = ures.pop("ev", ev)
                        nxt_unit = (unit_templates[ui + 1]
                                    if ui + 1 < urange[1] else None)
                        ev, state = _refresh(ev, nxt_unit or nxt)
                        unit_res.append({"id": ut.get("id"), **ures})
                        if ures["status"] != "ok":
                            break
                    records.append({
                        "id": tpl.get("id"), "unit_range": urange,
                        "status": "fallback_units",
                        "precondition_failures": pre_fail,
                        "unit_results": unit_res})
                    if unit_res and all(u.get("status") == "ok"
                                        for u in unit_res) and \
                            len(unit_res) == urange[1] - urange[0]:
                        applied_blocks += 1
                    elif not allow_skip:
                        break
                    continue
                records.append({"id": tpl.get("id"),
                                "unit_range": urange,
                                "status": "skipped_precondition",
                                "precondition_failures": pre_fail})
                if not allow_skip:
                    break
                continue
            res = execute_template(tpl, session, ev, spec, extra_pool,
                                   avoid_center=avoid_center)
            ev = res.pop("ev", ev)
            ev, state = _refresh(ev, nxt)
            rec = {"id": tpl.get("id"), "unit_range": tpl.get("unit_range"),
                   **res}
            records.append(rec)
            if res["status"] == "ok":
                applied_blocks += 1
            else:
                break
        total = len(templates)
        return {
            "schema": "r7_template_chain_v1",
            "blocks_total": total, "blocks_applied": applied_blocks,
            "completed_all": applied_blocks == total,
            "records": records, "final_state": state,
        }
    finally:
        session.close()
