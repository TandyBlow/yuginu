"""Observe first discovery milestones from search diagnostic events."""
from .search_goals import B_ENDBOARD_GOAL, snapshot_holds


DEFAULT_MILESTONES = {
    "crystal_wing": {"field": [50954680]},
    "baronne": {"field": [84815190]},
    "both": {"field": [50954680, 84815190]},
    "full_endboard": B_ENDBOARD_GOAL,
}


class MilestoneObserver:
    def __init__(self, self_player=0, milestones=None):
        self.self_player = int(self_player)
        self.milestones = milestones or DEFAULT_MILESTONES
        self.first = {}
        self.goal_event = None

    def hook(self, ev):
        if ev.get("kind") != "node":
            return
        snap = ev.get("snapshot")
        if not snap:
            return
        for name, goal in self.milestones.items():
            if name in self.first:
                continue
            if snapshot_holds(snap, goal, self.self_player):
                self.first[name] = {
                    "node_index": ev.get("node_index"),
                    "depth": ev.get("depth"),
                    "time_sec": ev.get("time_sec"),
                    "status": ev.get("status"),
                    "goal_hit": bool(ev.get("goal_hit")),
                }
        if ev.get("goal_hit") and self.goal_event is None:
            self.goal_event = {k: ev.get(k) for k in
                               ("node_index", "depth", "time_sec", "status",
                                "prompt_name")}

    def to_dict(self):
        return {
            "first": self.first,
            "missing": sorted(set(self.milestones) - set(self.first)),
            "goal_event": self.goal_event,
        }


class HookFanout:
    def __init__(self, *hooks):
        self.hooks = [h for h in hooks if h is not None]

    def hook(self, ev):
        for h in self.hooks:
            h.hook(ev)


class RecorderWithMilestones:
    def __init__(self, recorder=None, observer=None):
        self.fanout = HookFanout(recorder, observer)

    def hook(self, ev):
        self.fanout.hook(ev)
