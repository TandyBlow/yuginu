"""Cross-opening migration experiment using auto-extracted templates."""
import json
import time

from . import core
from .goalcheck import normalize_goal
from .migration import (extract_route_templates, full_research, make_variants,
                        pick_template, replay_abstract_plan,
                        run_template_replay, template_plus_replan)
from .semantics import SemanticSource
from .tactics import extract_tactic


def load_route(name="elf_full"):
    data = json.loads((core.R8_DIR / "r8_routes" / "routes.json")
                      .read_text(encoding="utf-8"))
    for r in data["routes"]:
        if r["name"] == name:
            return r
    raise KeyError(name)


def run_migration(out_sub="r8_migration"):
    route = load_route("elf_full")
    spec = core.starter_spec(route["deck"], route["starter"])
    src = SemanticSource("hybrid")
    facts = src.load_all(core.semantic_scope(spec))
    goal = normalize_goal(route["goal"])
    tactic = extract_tactic(goal, spec, route["plan"],
                            {"final": route.get("final") or {}}, facts)
    t0 = time.perf_counter()
    tpl_data = extract_route_templates(spec, route["entries"], facts, src)
    extract_sec = time.perf_counter() - t0
    tpl = pick_template(tpl_data, spec, goal)
    variants = make_variants(spec, tactic)
    rows = []
    for name, vspec in variants:
        row = {"variant": name, "goal": route["goal"],
               "methods": {}, "template": tpl.get("id") if tpl else None}
        if name == "center_occupied":
            row["methods"]["full_route_replay"] = replay_abstract_plan(
                vspec, route["plan"], goal, facts, src)
        else:
            row["methods"]["full_route_replay"] = replay_abstract_plan(
                vspec, route["plan"], goal, facts, src)
        if tpl is not None:
            tr = run_template_replay(tpl, vspec, goal, src)
            sess = tr.pop("session", None)
            if sess is not None:
                sess.close()
            row["methods"]["local_template_reuse"] = tr
        row["methods"]["template_plus_replan"] = template_plus_replan(
            tpl, vspec, goal, src, facts,
            max_expansions=800, time_limit=8.0) if tpl else None
        row["methods"]["full_research"] = full_research(
            vspec, goal, src, facts, max_expansions=1200, time_limit=12.0)
        rows.append(row)
    orig_deck = core.ELF_ORIG
    orig_spec = core.starter_spec(orig_deck, route["starter"])
    orig_src = SemanticSource("hybrid")
    orig_facts = orig_src.load_all(core.semantic_scope(orig_spec))
    orig_row = {
        "variant": "original_deck", "goal": route["goal"],
        "methods": {
            "full_route_replay": replay_abstract_plan(
                orig_spec, route["plan"], goal, orig_facts, orig_src),
            "template_plus_replan": template_plus_replan(
                tpl, orig_spec, goal, orig_src, orig_facts,
                max_expansions=800, time_limit=8.0) if tpl else None,
            "full_research": full_research(
                orig_spec, goal, orig_src, orig_facts,
                max_expansions=1200, time_limit=12.0),
        },
    }
    rows.append(orig_row)
    out = {
        "schema": "r8_migration_v1", "route": "elf_full",
        "goal": route["goal"], "source_deck": route["deck"],
        "template_extract_seconds": round(extract_sec, 4),
        "template_schema": tpl_data.get("schema"),
        "template_count": tpl_data.get("unique_templates"),
        "unit_count": tpl_data.get("unit_count"),
        "selected_template": tpl.get("id") if tpl else None,
        "selected_template_entries": len(tpl.get("entries") or ())
        if tpl else 0,
        "variants": rows,
    }
    path = core.R8_DIR / out_sub / "migration.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    src.close()
    orig_src.close()
    return path


def main():
    print(json.dumps({"migration": str(run_migration())}))


if __name__ == "__main__":
    main()
