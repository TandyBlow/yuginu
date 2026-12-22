"""Record search diagnostics against route decision checkpoints."""


class RouteDiagnosticRecorder:
    def __init__(self, checkpoints, self_player=0, record_boards=False):
        self.checkpoints = checkpoints
        self.by_hash = {}
        for cp in checkpoints:
            if cp.get("state_hash"):
                self.by_hash.setdefault(cp["state_hash"], []).append(cp)
        self.self_player = self_player
        self.record_boards = record_boards
        self.visits = {}
        self.child_hits = {}
        self.budget_events = []
        self.goal_hit = None
        self.boards = []
        self.seen_board_nodes = set()
        self.event_counts = {"node": 0, "pruned": 0, "budget": 0}

    def _board(self, ev):
        snap = ev.get("snapshot")
        if not snap:
            return None
        z = snap.get("zones", {}).get(str(self.self_player), {})

        def codes(name):
            return sorted(x["code"] for x in z.get(name, ()))

        sz = z.get("szone", ())
        return {
            "node": ev.get("node_index"), "time": ev.get("time_sec"),
            "depth": ev.get("depth"), "status": ev.get("status"),
            "pruned_reason": ev.get("pruned_reason"),
            "field": codes("mzone"),
            "szone": codes("szone"),
            "szone_faceup": sorted(x["code"] for x in sz
                                   if (x.get("position", 0) & 8) == 0),
            "hand": codes("hand"), "grave": codes("grave"),
            "removed": codes("removed"),
        }

    def hook(self, ev):
        kind = ev.get("kind", "node")
        self.event_counts[kind] = self.event_counts.get(kind, 0) + 1
        if kind == "budget":
            self.budget_events.append(dict(ev))
            return
        if ev.get("goal_hit") and self.goal_hit is None:
            self.goal_hit = {k: ev.get(k) for k in
                             ("node_index", "depth", "time_sec", "status",
                              "prompt_name", "prefix", "snapshot")}
        node_index = ev.get("node_index")
        state_hash = ev.get("state_hash")
        parent_hash = ev.get("parent_hash")
        parent_choice = ev.get("parent_choice")
        if parent_hash in self.by_hash and parent_choice is not None:
            for cp in self.by_hash[parent_hash]:
                if cp["chosen_label"] != parent_choice:
                    continue
                if cp["id"] not in self.child_hits:
                    self.child_hits[cp["id"]] = {
                        "node_index": node_index,
                        "time_sec": ev.get("time_sec"),
                        "status": ev.get("status"),
                        "pruned_reason": ev.get("pruned_reason"),
                    }
        if state_hash in self.by_hash:
            for cp in self.by_hash[state_hash]:
                item = self.visits.setdefault(cp["id"], {"visits": []})
                item["visits"].append({
                    "node_index": node_index, "depth": ev.get("depth"),
                    "time_sec": ev.get("time_sec"), "status": ev.get("status"),
                    "pruned_reason": ev.get("pruned_reason"),
                    "choices": ev.get("choices"),
                    "correct_in_choices": (
                        cp["chosen_label"] in (ev.get("choices") or [])
                        if ev.get("choices") is not None else None),
                    "correct_rank_search": (
                        (ev.get("choices") or []).index(cp["chosen_label"]) + 1
                        if ev.get("choices") and
                        cp["chosen_label"] in ev["choices"] else None),
                })
        if self.record_boards and node_index not in self.seen_board_nodes:
            board = self._board(ev)
            if board is not None:
                self.seen_board_nodes.add(node_index)
                self.boards.append(board)

    def summary(self, search_stats=None):
        rows = []
        first_divergence = None
        search_stats = search_stats or {}
        budget_flag = bool(search_stats.get("budget")) or bool(self.budget_events)
        for cp in self.checkpoints:
            vis = self.visits.get(cp["id"], {}).get("visits", [])
            expanded = [v for v in vis if not v.get("pruned_reason")]
            first = expanded[0] if expanded else (vis[0] if vis else None)
            pruned_visit = vis[0] if (vis and not expanded) else None
            child = self.child_hits.get(cp["id"])
            if not cp["present_filtered"]:
                reason = "pruned_by_filter:" + str(cp["pruned_reason"])
            elif cp["state_hash"] is None:
                reason = "auto_collapsed"
            elif first is None:
                reason = "state_not_reached"
            elif pruned_visit is not None and not expanded:
                reason = "state_pruned:" + str(pruned_visit.get("pruned_reason"))
            elif child is None:
                reason = ("correct_action_not_explored_budget"
                          if budget_flag else
                          "correct_action_not_explored_order")
            elif child.get("pruned_reason"):
                reason = "correct_child_pruned:" + str(child["pruned_reason"])
            else:
                reason = "reached_and_correct_taken"
            if first and child:
                before = child["node_index"] - first["node_index"]
            else:
                before = None
            row = {
                "id": cp["id"], "semantic_step": cp["semantic_step"],
                "semantic_kind": cp["semantic_kind"],
                "prompt": cp["prompt"], "raw_count": cp["raw_count"],
                "filtered_count": cp["filtered_count"],
                "chosen_label": cp["chosen_label"],
                "present_raw": cp["present_raw"],
                "present_filtered": cp["present_filtered"],
                "rank_ordered": cp["rank_ordered"],
                "pruned_reason": cp["pruned_reason"],
                "state_hash": cp["state_hash"],
                "visited": bool(vis),
                "first_visit_node": first["node_index"] if first else None,
                "first_visit_depth": first["depth"] if first else None,
                "first_visit_time": first["time_sec"] if first else None,
                "pruned_by_search": (pruned_visit is not None and not expanded),
                "pruned_search_reason": (pruned_visit.get("pruned_reason")
                                         if pruned_visit else None),
                "visit_count": len(vis),
                "correct_action_child_node": (child["node_index"] if child else None),
                "correct_action_child_pruned": (child.get("pruned_reason")
                                                if child else None),
                "nodes_before_correct_action": before,
                "failure_reason": reason,
            }
            rows.append(row)
            if (first_divergence is None and reason not in
                    ("auto_collapsed", "reached_and_correct_taken")):
                first_divergence = {
                    "id": cp["id"], "semantic_step": cp["semantic_step"],
                    "semantic_kind": cp["semantic_kind"],
                    "prompt": cp["prompt"], "chosen_label": cp["chosen_label"],
                    "reason": reason,
                }
        return {
            "rows": rows,
            "first_divergence": first_divergence,
            "budget_events": self.budget_events[:20],
            "goal_hit": self.goal_hit,
            "event_counts": self.event_counts,
            "search_stats": search_stats or {},
            "boards": self.boards if self.record_boards else None,
        }
