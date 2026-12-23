"""Initial state factory and ranking helpers for Builder."""


def init_initial():
    return {
        "hand": [], "our_mzone": [], "our_szone": [], "our_fzone": [],
        "opp_mzone": [], "opp_szone": [], "opp_hand": None,
        "our_grave": [], "opp_grave": [], "extra_required": [],
        "deck_required": [],
    }


class RankMixin:

    def cost_summary(self):
        return {
            "hand_cards": list(self.initial["hand"]),
            "hand_count": len(self.initial["hand"]),
            "givens": len(self.givens),
            "assumptions": len(self.assumptions),
            "unverified": len(self.unverified),
            "open_conditions": len(self.open_conditions),
            "turns": self.turn,
            "steps": len(self.steps),
        }

    def rank_key(self):
        rs = self.cfg.get("require_solutions", ())
        rej = 0
        for r in rs:
            if not r(self):
                rej += 1
        return (rej, len(self.open_conditions), len(self.unverified),
                len(self.givens), len(self.initial["hand"]), self.turn,
                len(self.steps))
