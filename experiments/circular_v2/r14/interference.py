"""Finite minimax model for negates, bait and follow-up threats.

Unit of loss is the visible resource swing / payoff defined by the rule
table itself (no per-card strength score is assigned).  Opponent chooses
which remaining threat to play (or stop); defender chooses negate or pass
with full knowledge of public threat types.  Values are exact minimax.
"""
from functools import lru_cache

DEFAULT_THREATS = {
    "draw2": {"loss": 2, "spawn": ()},
    "summon": {"loss": 1, "spawn": ()},
    "destroy2": {"loss": 2, "spawn": ()},
    "combo": {"loss": 0, "spawn": ("draw2", "draw2")},
    "combo2": {"loss": 0, "spawn": ("draw2", "summon")},
    "bait": {"loss": 1, "spawn": ()},
}


def _remove_one(tup, item):
    i = tup.index(item)
    return tup[:i] + tup[i + 1:]


def minimax_loss(threats, negates, specs=None, negate_cost=0):
    specs = specs or DEFAULT_THREATS
    start = tuple(sorted(threats))

    @lru_cache(maxsize=None)
    def val(th, k):
        if not th:
            return 0
        best = 0  # opponent may stop
        for t in sorted(set(th)):
            rest = _remove_one(th, t)
            sp = specs[t]
            pass_val = sp["loss"] + val(tuple(sorted(rest + sp["spawn"])), k)
            if k > 0:
                neg_val = negate_cost + val(rest, k - 1)
                choice = min(pass_val, neg_val)
            else:
                choice = pass_val
            if choice > best:
                best = choice
        return best

    return val(start, int(negates))


def negate_value_table(threats, max_negates=3, specs=None, negate_cost=0):
    base = minimax_loss(threats, 0, specs, negate_cost)
    rows = {}
    for k in range(0, max_negates + 1):
        loss = minimax_loss(threats, k, specs, negate_cost)
        rows[str(k)] = {
            "negates": k, "loss": loss, "saved": base - loss,
            "marginal_vs_previous": (
                None if k == 0 else
                base - loss - rows[str(k - 1)]["saved"]),
        }
    return {"threats": list(threats), "base_loss": base,
            "negate_cost": negate_cost, "rows": rows,
            "values_saved": [rows[str(k)]["saved"]
                             for k in range(max_negates + 1)],
            "marginals": [rows[str(k)]["marginal_vs_previous"]
                          for k in range(1, max_negates + 1)]}


def combo_payoff_game(starters, negates, *, negate_cost=0, payoff=5,
                      backup_payoff_same=True):
    """Opponent wins payoff if any starter resolves; backups = extra starters.

    Each starter threat is identical.  Defender may negate any one for cost.
    Once one resolves, the game ends with loss=payoff (backups irrelevant).
    If all starters are negated/passed? Passing resolves, so to avoid payoff
    all starters must be negated.
    """
    @lru_cache(maxsize=None)
    def val(m, k, spent):
        # m starters remain; k negates left; spent negates already used
        if m <= 0:
            return spent * negate_cost
        # opponent plays one starter
        pass_val = payoff
        if k > 0:
            neg_val = val(m - 1, k - 1, spent + 1)
            # defender chooses min(pass, negate)
            return min(pass_val, neg_val)
        return pass_val

    # Implement iterative recursion with spent tracked by (initial_k - k)
    total_table = {}
    for k in range(0, negates + 1):
        def rec(m, left, spent):
            if m <= 0:
                return spent * negate_cost
            pass_val = payoff
            if left > 0:
                neg_val = rec(m - 1, left - 1, spent + 1)
                return min(pass_val, neg_val)
            return pass_val
        total_table[str(k)] = rec(starters, k, 0)
    base = total_table["0"]
    rows = {}
    for k in range(0, negates + 1):
        loss = total_table[str(k)]
        rows[str(k)] = {"negates": k, "loss": loss, "saved": base - loss,
                        "marginal": None if k == 0 else
                        total_table[str(k - 1)] - loss}
    return {
        "starters": starters, "negate_cost": negate_cost, "payoff": payoff,
        "base_loss": base, "rows": rows,
        "values_saved": [rows[str(k)]["saved"] for k in range(negates + 1)],
        "marginals": [rows[str(k)]["marginal"]
                      for k in range(1, negates + 1)],
    }


def followup_negate_value(primary=("combo",), backups=(), negates=3,
                          specs=None, negate_cost=0):
    """Value of k negates with vs without opponent backup threats."""
    specs = specs or DEFAULT_THREATS
    no_backup = negate_value_table(primary, max_negates=negates,
                                   specs=specs, negate_cost=negate_cost)
    with_backup = negate_value_table(tuple(primary) + tuple(backups),
                                     max_negates=negates, specs=specs,
                                     negate_cost=negate_cost)
    return {"without_backup": no_backup, "with_backup": with_backup,
            "saved_difference": [
                with_backup["values_saved"][i] - no_backup["values_saved"][i]
                for i in range(negates + 1)]}
