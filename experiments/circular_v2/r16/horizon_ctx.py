"""Context for bounded finite-horizon real-engine evaluation."""
from .duel import make_runner, normalize_spec


class HorizonContext:
    def __init__(self, spec, player, cutoff_turn, budget, self_rule, opp_rule,
                 information_mode, mode, corpus, script_source, max_prompts,
                 max_depth):
        self.spec = normalize_spec(spec)
        self.player = player
        self.cutoff_turn = cutoff_turn
        self.budget = [budget]
        self.self_rule, self.opp_rule = self_rule, opp_rule
        self.information_mode = information_mode
        self.mode, self.corpus = mode, corpus
        self.script_source = script_source
        self.max_prompts, self.max_depth = max_prompts, max_depth
        self.memo = {}
        self.expansions = 0
        self.steps = 0
        self.terminals = 0
        self.unknowns = 0
        self.memo_hits = 0
        self.unsupported = None
        self.error = None

    def make(self, prefix):
        return make_runner(self.spec, mode=self.mode, corpus=self.corpus,
                           extended=True, prefix=prefix,
                           script_source=self.script_source)
