"""R18 search context and root preparation on the real arena engine."""
import time
from collections import Counter

from ..r16.duel import normalize_spec
from ..r17.arena import ArenaRunner, DEFAULT_RESERVE
from ..r17.backend import shared_corpus_instance
from . import info as I
from . import v2_features as VF
from .engine_expand import expand_prefix  # noqa: F401
from .engine_lookahead import _apply_auto, _lookahead, _obs, _score, _sig  # noqa: F401


class R18Context:
    def __init__(self, spec, player, corpus=None, budget=200, max_prompts=800,
                 max_depth=400, information_mode="public_info", use_v2=True,
                 ordering="v2", macro_level="prompt_level", dedup=True,
                 por=True, algo="H1", time_limit=None, beam_width=8,
                 mcts_c=1.4, seed=1, lookahead_steps=0, avoid_labels=None):
        self.spec = normalize_spec(spec)
        self.player = int(player)
        self.corpus = corpus or shared_corpus_instance()
        self.budget = int(budget)
        self.budget_initial = int(budget)
        self.max_prompts, self.max_depth = int(max_prompts), int(max_depth)
        self.information_mode = information_mode
        self.use_v2 = bool(use_v2)
        self.ordering = ordering
        self.macro_level = macro_level
        self.dedup_enabled = bool(dedup)
        self.por_enabled = bool(por)
        self.algo = algo
        self.time_limit = None if time_limit is None else float(time_limit)
        self.deadline = None if time_limit is None else time.perf_counter() + float(time_limit)
        self.beam_width = int(beam_width)
        self.mcts_c = float(mcts_c)
        self.seed = int(seed)
        self.lookahead_steps = int(lookahead_steps)
        self.avoid_labels = set(avoid_labels or ())
        self.visited = I.Visited(enabled=self.dedup_enabled)
        self.own_deck = VF.features_for_lists(
            self.spec.get("deck", []), self.spec.get("extra", []))
        self.start_turn = None
        self.start_player = None
        self.expansions = 0
        self.nodes = 0
        self.steps = 0
        self.auto_steps = 0
        self.macro_steps = 0
        self.budget_exhausted = False
        self.limit_hit = False
        self.time_exhausted = False
        self.unsupported = None
        self.error = None
        self.width_pruned = 0
        self.por_pruned = 0
        self.leaf_reasons = Counter()
        self.by_prompt = Counter()
        self.by_action = Counter()
        self.by_action_card = Counter()
        self.by_first_action = Counter()
        self.leaf_first = Counter()
        self.legal_counts = Counter()
        self.depth_hist = Counter()
        self.max_depth_seen = 0
        self.cycles = 0
        self.dedup_pruned = 0
        self.decision_samples = []
        self.fail_samples = []

    def timed_out(self):
        return self.deadline is not None and time.perf_counter() >= self.deadline

    def opponent_mode_policy(self):
        return True

    def note_fail(self, reason):
        if len(self.fail_samples) < 40:
            self.fail_samples.append(reason)

    def note_leaf(self, kind, first=None, prompt=None):
        self.leaf_reasons[kind] += 1
        self.leaf_first[str(first)] += 1
        if len(self.fail_samples) < 40 and kind not in ("win",):
            self.fail_samples.append({"leaf": kind, "prompt": prompt,
                                      "first": first})


def prepare_root(ctx, prefix):
    runner = ArenaRunner(ctx.spec, mode="v2", corpus=ctx.corpus, extended=True,
                         prefix=prefix, arena_dll=None,
                         reserve_bytes=DEFAULT_RESERVE, stop_gc=True)
    try:
        win = runner.win_info()
        ctx.start_turn = runner.state["turn_count"]
        ctx.start_player = runner.state["turn_player"]
        snap = runner.snapshot2()
        obs = (I.public_observation(snap, ctx.player)
               if ctx.information_mode == "public_info" else snap)
        return {"win": win, "state": dict(runner.state), "obs": obs,
                "snapshot": snap, "prompt": runner.prompt() if runner.at_prompt() else None,
                "legal": len(runner.legal()) if runner.at_prompt() else 0}
    finally:
        runner.close()
