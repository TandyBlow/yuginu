"""Markdown table helpers for the round-2 report."""

CARD_NAMES = {
    36521307: "斩机 圆武", 27182739: "斩机 西格玛", 17946349: "斩机 径武",
    87804365: "斩机超阶乘", 85692042: "块斩机 算子达朗贝尔",
    59859086: "飞溅闪屏法师", 61245672: "解码语者·炽热之魂",
    24842059: "连环栗仔球", 88021907: "块斩机 算子拉普拉斯",
}


def table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "\\|") for x in r) + " |")
    return "\n".join(out)


def fmt_feats(f):
    keys = ("hand_count", "field_monsters", "field_links", "szone_count",
            "overlay_material_count", "normal_summon_available", "lp",
            "grave_count", "removed_count", "extra_count",
            "distinct_cards_accessed", "restriction_count", "activation_count")
    return ", ".join(f"{k}={f.get(k)}" for k in keys if k in f)


def card(code):
    name = CARD_NAMES.get(code)
    return f"{code}({name})" if name else str(code)


def codes_line(codes):
    return ", ".join(card(c) for c in codes) if codes else "-"


def route_steps_md(rep):
    rows = []
    for st in rep["trace"]["steps"]:
        delta = ", ".join(f"{k}:{v:+d}" for k, v in st["delta"].items())
        moves = ", ".join(f"{card(m['code'])}:{m['from']}->{m['to']}"
                          for m in st["zone_moves"])
        rows.append([st["step"], st["prompt"], st["player"], st["choice"],
                     delta or "-", moves or "-"])
    return table(["step", "prompt", "player", "choice", "delta", "zone_moves"], rows)


def budget_rows(rows):
    out = []
    for r in rows:
        st = r["stats"]
        out.append([r["budget_nodes"], st["nodes_explored"], st["unique_states"],
                    r["terminal_count"], r["board_count"], r["pareto_frontier_size"],
                    r["dominated_count"], st["elapsed_sec"],
                    st["python_peak_kb"], st["pruned_duplicate_states"],
                    st["pruned_cycles"], st["pruned_symmetry_options"],
                    ",".join(st["budget"]) or "exhausted"])
    return table(["budget", "nodes", "unique_states", "terminals", "boards",
                  "pareto_frontier", "dominated", "sec", "py_peak_kb",
                  "dup_pruned", "cycle_pruned", "sym_pruned", "budget_hit"], out)


def mode_rows(verify):
    out = []
    for scenario in ("T1", "T3"):
        if scenario not in verify:
            continue
        for tag, row in verify[scenario].items():
            out.append([scenario, tag, row["nodes"], row["boards"],
                        row["missing_vs_conservative"],
                        row["extra_vs_conservative"], row["elapsed_sec"],
                        row["pruned_duplicate_states"],
                        row["pruned_symmetry_options"]])
    return table(["scenario", "mode", "nodes", "boards", "missing_vs_cons",
                  "extra_vs_cons", "sec", "dup_pruned", "sym_pruned"], out)


def removal_rows(removals):
    out = []
    for r in removals["removals"]:
        s = r["search"]
        comp = r["comparison"]
        fr = r["search"].get("feature_ranges", {})
        out.append([
            card(r["card_id"]), r["removed_from"], s["stats"]["nodes_explored"],
            s["board_count"], s["pareto_frontier_size"],
            comp.get("tactics_missing_vs_base"), comp.get("tactics_new_vs_base"),
            fr.get("field_monsters", {}).get("max"),
            fr.get("overlay_material_count", {}).get("max"),
            fr.get("field_links", {}).get("max"),
            fr.get("hand_count", {}).get("max"),
            s["interference"]["max_opponent_hand_lost"],
            s["interference"]["max_opponent_field_lost"],
            s["interference"]["max_negated_effects"],
            ",".join(s["stats"]["budget"]) or "exhausted",
        ])
    return table(["removed", "from", "nodes", "boards", "frontier",
                  "tactics_lost", "tactics_new", "max_field", "max_overlay",
                  "max_links", "max_hand", "max_opp_hand_lost",
                  "max_opp_field_lost", "max_negated", "budget_hit"], out)


def acceptance_rows(acc):
    out = []
    for name, r in acc.items():
        out.append([name, r["goal"], r["round1_status"],
                    r.get("round1_prefix_len", "-"),
                    r.get("goal_less_source", "-"),
                    r.get("goal_less_nodes", "-"), r.get("goal_less_boards", "-"),
                    r.get("found_in_goal_less", "not_checked")])
    return table(["case", "goal", "round1_status", "prefix_len", "goal_less_source",
                  "goal_less_nodes", "goal_less_boards", "found_in_goal_less"], out)


def potential_rows(reps):
    out = []
    for r in reps:
        p = r.get("potential") or {}
        trans = "; ".join(f"{card(t['code'])}:{t['from']}->{'/'.join(t['reachable_zones'])}"
                          for t in p.get("transitions", [])) or "-"
        acts = ", ".join(card(a[0]) for a in p.get("newly_activated", [])) or "-"
        st = p.get("continuation_stats", {})
        out.append([r["rep_index"], p.get("future_terminal_count"),
                    p.get("future_board_classes"), st.get("nodes_explored"),
                    trans, acts, p.get("reached_max_nodes_budget")])
    return table(["rep", "future_terms", "future_classes", "cont_nodes",
                  "reachable_card_transitions", "newly_activated", "budget_hit"], out)
