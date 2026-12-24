"""Search context, budget counters, and choice helpers for real engine search."""
import time

from ..replay import make_entry, prompt_hash
from .duel import make_runner, normalize_spec
from .policy import resolve_policy, is_pass_choice, interference_cost
from .state_hash import state_digest, summary2, public_snapshot
from .lethal_order import order_choices, order_attacker_choices

FOUND, FAIL, BUDGET, UNSUPPORTED, ERROR = (
    "FOUND", "FAIL", "BUDGET", "UNSUPPORTED", "ERROR")


def lite_entry(entry):
    keys = ["kind", "value", "label", "pt", "ph"]
    if "player" in entry:
        keys.append("player")
    return {k: entry[k] for k in keys}


class Context:
    def __init__(self, spec, attacker, budget=200, mode="v2", corpus=None,
                 opponent_mode="policy", opponent_policy="decline",
                 interference_budget=None, max_prompts=600, max_depth=300,
                 extended=True, script_source=None, strict_scripts=False,
                 order_context=None, information_mode="perfect_info",
                 backend="replay", arena_dll=None, reserve_bytes=None,
                 stop_gc=True, algo="baseline", time_limit=None):
        self.spec = normalize_spec(spec)
        self.attacker = attacker
        self.budget = int(budget)
        self.time_limit = None if time_limit is None else float(time_limit)
        self.time_exhausted = False
        self.mode, self.corpus = mode, corpus
        self.extended = extended
        self.script_source = script_source
        self.strict_scripts = strict_scripts
        self.opponent_mode = opponent_mode
        self.opp_policy = (None if opponent_mode == "universal"
                           else resolve_policy(opponent_policy))
        self.interference_budget = interference_budget
        self.max_prompts, self.max_depth = max_prompts, max_depth
        self.order_context = order_context
        self.information_mode = information_mode
        self.backend = backend
        self.algo = algo
        self.arena_dll = arena_dll
        self.reserve_bytes = reserve_bytes
        self.stop_gc = stop_gc
        self.nodes = 0
        self.expansions = 0
        self.steps = 0
        self.dead = 0
        self.budget_exhausted = False
        self.limit_hit = False
        self.unsupported = None
        self.error = None
        self.start_turn = None
        self.start_player = None
        self.fail_reasons = []
        self.branch_samples = []
        self.t0 = time.perf_counter()
        self.deadline = (None if self.time_limit is None
                         else self.t0 + self.time_limit)

    def timed_out(self):
        return self.deadline is not None and time.perf_counter() >= self.deadline

    def make(self, prefix):
        if self.backend in ("arena", "arena_replay"):
            from ..r17.arena import ArenaRunner, DEFAULT_RESERVE
            return ArenaRunner(
                self.spec, mode=self.mode, corpus=self.corpus,
                extended=self.extended, prefix=prefix,
                script_source=self.script_source,
                strict_scripts=self.strict_scripts,
                arena_dll=self.arena_dll,
                reserve_bytes=self.reserve_bytes or DEFAULT_RESERVE,
                stop_gc=self.stop_gc)
        return make_runner(self.spec, mode=self.mode, corpus=self.corpus,
                           extended=self.extended, prefix=prefix,
                           script_source=self.script_source,
                           strict_scripts=self.strict_scripts)

    def note_fail(self, reason):
        if len(self.fail_reasons) < 60:
            self.fail_reasons.append(reason)


def _do(runner, choice, prompt):
    entry = lite_entry(make_entry(choice, prompt))
    entry["player"] = prompt.get("player")
    runner.respond(choice, record=True)
    return entry, runner.last_retry


def _deterministic(runner, prompt, legal, policy):
    choice = policy(runner, prompt, legal) if policy else (
        legal[0] if len(legal) == 1 else None)
    remaining = list(legal)
    while choice is not None:
        entry, retry = _do(runner, choice, prompt)
        if not retry:
            return entry
        remaining = [c for c in remaining if c is not choice]
        if not remaining:
            return None
        choice = (policy(runner, prompt, remaining) if policy
                  else remaining[0])
    return None
