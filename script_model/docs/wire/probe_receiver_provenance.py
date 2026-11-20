"""Batch-six step-1 probe: premise recheck + receiver-provenance release rate.
只读测量：①复测前提与 AST 事实；②v1 判据模拟放行产出组数带与三分账（基线=v5 断言）。"""
import collections, json, pathlib, sqlite3, sys, time

_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_ROOT))

from script_model.wire import receiver_provenance as rp, summon_groups
from script_model.wire.context import effect_refs
from script_model.wire.gate import DEFAULT_BUILD_ZIP_HASH
from script_model.wire.map import map_script
from script_model.wire.sites import classify, scan_sources
from script_model.wire.summon_structure import escape
from script_model.wire import receiver_provenance as rp

DB = _ROOT / "script_model" / "_out" / "v2.sqlite3"
V5 = _ROOT / "script_model" / "docs" / "wire" / "export_v5"
OUT = _ROOT / "script_model" / "docs" / "wire" / "probe-receiver-provenance.json"
PROTOCOL_APIS = {"SpecialSummon", "SpecialSummonStep", "SpecialSummonComplete"}

stats = collections.Counter()
pool_invoke = collections.Counter()
barrier_invoke = collections.Counter()
released_others = collections.Counter()
duel_value = collections.Counter()
base_reasons = collections.Counter()
snaps, released_ptrs = {}, set()
orig_blockers = summon_groups.blockers


def generic_walk(node, parent_key):
    if isinstance(node, list):
        for v in node:
            generic_walk(v, parent_key)
        return
    if not isinstance(node, dict):
        return
    tag = node.get("node")
    if tag == "AttrAction":
        stats["attr_action"] += 1
    elif tag == "Invoke":
        stats["invoke_sites"] += 1
        pool_invoke[rp.invoke_site(node, {})] += 1
        obj = node.get("obj") or {}
        stats["invoke_obj_" + str(obj.get("node"))] += 1
        stats["duel_receiver_invoke"] += (obj.get("node"), obj.get("id")) == ("Name", "Duel")
        stats["protocol_api_invoke"] += node.get("method") in PROTOCOL_APIS
    elif tag == "Field" and (node.get("obj") or {}).get("id") == "Duel" \
            and parent_key in ("values", "args", "value"):
        duel_value[node.get("name")] += 1
    elif tag in ("LocalAssign", "Assign") and any(
            isinstance(v, dict) and v.get("node") == "Name"
            and v.get("id") == "Duel" for v in node.get("values") or []):
        stats["duel_alias"] += 1
    for key, v in node.items():
        generic_walk(v, key)


def make_wrapper(release):
    def wrapper(step, pointer, mapped_or_excluded=()):
        reasons = list(orig_blockers(step, pointer, mapped_or_excluded))
        if "opaque_invoke" in reasons:
            classes = rp.step_invoke_classes(step, pointer, snaps)
            if release and all(c == "passed_native" for c in classes):
                others = [r for r in reasons if r != "opaque_invoke"]
                reasons = others
                released_ptrs.add(pointer)
                released_others.update(others)
                stats["released_clean" if not others
                      else "released_with_others"] += 1
            elif not release:
                barrier_invoke.update(classes)
        return reasons
    return wrapper


def protocol_atoms(script):
    records, sites = map_script(script), scan_sources(script)
    _cls, uncovered, record_sites = classify(script, sites)
    for record in records:
        record.setdefault("sub_type", "")
        key = (record.get("function"), record.get("span"), record["atom_type"])
        paths = record_sites.get(key, [])
        record["site"] = paths.pop(0) if paths else None
    return records, sites


def phase_view(atoms, phase, groups):
    return ({a["site"]: a.get("protocol_group") for a in atoms
             if a.get("summon_phase") == phase},
            {g["id"]: g for g in groups})


def run_pair(script, atoms, sites):
    snaps.clear()
    snaps.update(rp.build_env(script, effect_refs(script)))
    released_ptrs.clear()
    summon_groups.blockers = make_wrapper(release=False)
    base_atoms = [dict(a) for a in atoms]
    base_groups = summon_groups.annotate_protocol(script, base_atoms, sites)
    base_reasons.update(a["protocol_reason"] for a in base_atoms
                        if a.get("summon_phase") in ("step", "complete")
                        and not a.get("protocol_group"))
    sim_atoms = [dict(a) for a in atoms]
    summon_groups.blockers = make_wrapper(release=True)
    sim_groups = summon_groups.annotate_protocol(script, sim_atoms, sites)
    summon_groups.blockers = orig_blockers
    return base_atoms, base_groups, sim_atoms, sim_groups


def account(base_atoms, base_groups, sim_atoms, sim_groups):
    base_step, base_g = phase_view(base_atoms, "step", base_groups)
    sim_step, sim_g = phase_view(sim_atoms, "step", sim_groups)
    stats["base_groups"] += len(base_g)
    stats["sim_groups"] += len(sim_g)
    stats["new_groups"] += len(sim_g.keys() - base_g.keys())
    for gid, g in base_g.items():
        assert gid in sim_g and set(g["step_sites"]) \
            <= set(sim_g[gid]["step_sites"]), f"组消失或缩水 {gid}"
    for site, gid in sim_step.items():
        if gid and base_step.get(site) is None:
            stats["absorbed_steps" if gid in base_g
                  else "steps_in_new_groups"] += 1
    stats["released_statements"] += len(released_ptrs)
    stats["base_steps_grouped"] += sum(1 for v in base_step.values() if v)
    stats["sim_steps_grouped"] += sum(1 for v in sim_step.values() if v)
    stats["sim_complete_grouped"] += sum(
        1 for v in phase_view(sim_atoms, "complete", sim_groups)[0].values() if v)
    stats["sim_conditional"] += sum(g["conditional"] for g in sim_groups)
    stats["sim_looped"] += sum(g["looped"] for g in sim_groups)


def main():
    started = time.time()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    meta = dict(conn.execute("SELECT key, value FROM meta"))
    assert str(meta.get("build_zip_hash")) == DEFAULT_BUILD_ZIP_HASH, "换库拒绝"
    v5 = json.loads((V5 / "coverage.json").read_text(encoding="utf-8"))[
        "special_summon_protocol"]
    v5_unresolved = collections.Counter(r["reason"] for r in v5["unresolved"])
    rows = conn.execute("SELECT path, kind, sha256, json FROM v2_script "
                        "ORDER BY path").fetchall()
    conn.close()
    fn_params, script_count, errors = 0, 0, []
    for path, kind, sha, blob in rows:
        try:
            script = json.loads(blob)
            script_count += 1
            fn_params += sum(1 for f in (script.get("functions") or {}).values()
                             if isinstance(f.get("params"), list))
            generic_walk(script, "script")  # 整卡口径（含 effects/attrs）
            atoms, sites = protocol_atoms(script)
            if any(a.get("summon_phase") for a in atoms):
                account(*run_pair(script, atoms, sites))
        except Exception as exc:
            errors.append(f"{path}: {type(exc).__name__}: {exc}")
    assert not errors, errors[:5]
    assert (stats["base_groups"], stats["base_steps_grouped"]) \
        == (v5["source_groups"], v5["step_sites_in_groups"]) == (64, 80)
    assert dict(base_reasons) == dict(v5_unresolved), "基线未解直方图≠v5"
    report = {
        "premise": {"duel_alias_assignments": stats["duel_alias"],
                    "duel_receiver_invoke": stats["duel_receiver_invoke"],
                    "protocol_api_invoke": stats["protocol_api_invoke"],
                    "v5_unresolved_total": sum(v5_unresolved.values()),
                    "v5_pure_opaque_invoke": v5_unresolved["opaque_invoke"]},
        "ast_facts": {"invoke_obj_nodes": {k[11:]: n for k, n
                                           in sorted(stats.items())
                                           if k.startswith("invoke_obj_")},
                      "functions_with_params": fn_params,
                      "scripts": script_count, "attr_action": stats["attr_action"],
                      "duel_method_as_value_total": sum(duel_value.values()),
                      "duel_method_as_value_top": dict(sorted(
                          duel_value.items(), key=lambda kv: -kv[1])[:8])},
        "invoke_receiver": {"pool_wide_whole_card_no_env":
                            dict(sorted(pool_invoke.items())),
                            "in_opaque_invoke_barriers_with_env":
                            dict(sorted(barrier_invoke.items()))},
        "release": {"base_groups": stats["base_groups"],
                    "sim_groups": stats["sim_groups"],
                    "new_groups": stats["new_groups"],
                    "base_steps_grouped": stats["base_steps_grouped"],
                    "sim_steps_grouped": stats["sim_steps_grouped"],
                    "absorbed_into_existing": stats["absorbed_steps"],
                    "steps_in_new_groups": stats["steps_in_new_groups"],
                    "sim_complete_grouped": stats["sim_complete_grouped"],
                    "released_statements": stats["released_statements"],
                    "released_clean": stats["released_clean"],
                    "released_with_others": stats["released_with_others"],
                    "other_barriers_in_released": dict(sorted(
                        released_others.items())),
                    "sim_conditional": stats["sim_conditional"],
                    "sim_looped": stats["sim_looped"]},
        "errors": len(errors), "wall_seconds": round(time.time() - started, 1)}
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
