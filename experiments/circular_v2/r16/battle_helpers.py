"""Constants, policies and stop predicates for directed battle scenarios."""
from .battle_runner import policy_basic
from .turns import prefix_to_turn

BE = 89631139
SUMMONED_SKULL = 70781052
GIANT_SOLDIER = 13039848
LA_JINN = 97590747
SPEAR_DRAGON = 31553716
ZOMBYRA = 88472456
HAYABUSA = 21015833
GIANT_RAT = 97017120
HONEST = 37742478
ACID_GOLEM = 81330115
NEGATE_ATTACK = 14315573
COMPULSORY = 94192409
GOBLIN_REMEDY = 11868825
BURN_800 = 19523799
EXODIA_HEAD = 33396948
EXODIA_PIECES = [70903634, 7902349, 8124921, 44519536]
LUSTER_DRAGON = 11091375


def turn2(spec):
    return prefix_to_turn(spec, player=1)["prefix"]


def stop_after(kind, names=("SELECT_BATTLECMD", "SELECT_IDLECMD"), count=1):
    def _stop(runner, actions):
        if not runner.at_prompt():
            return False
        p = runner.prompt()
        if p["name"] not in names:
            return False
        return sum(1 for e in runner.session.events
                   if e["kind"] == kind) >= count
    return _stop


def stop_at_prompt(names, player=None):
    def _stop(runner, actions):
        if not runner.at_prompt():
            return False
        p = runner.prompt()
        return (p["name"] in names
                and (player is None or p.get("player") == player))
    return _stop


def _combat(attack=True, **kw):
    return lambda r, p, l: policy_basic(r, p, l, attack=attack, **kw)


def _heal_policy(r, p, legal):
    if p["name"] == "SELECT_IDLECMD":
        from .battle_cases import _first
        hit = _first(legal, ("activate:",))
        if hit:
            return hit
    return policy_basic(r, p, legal, attack=False)


def _ced_policy(r, p, legal):
    from .policy import pass_choice
    if p["name"] == "SELECT_CHAIN":
        used = any(e["kind"] == "chain_activate" and e["code"] == COMPULSORY
                   for e in r.session.events)
        recent = r.session.events[-8:]
        if (not used and any(e["kind"] == "attack" for e in recent)
                and not any(e["kind"] == "damage_step_start"
                            for e in recent)):
            chains = [c for c in legal if c["label"].startswith("chain:")]
            if chains:
                return chains[0]
        return pass_choice(legal) or legal[0]
    return policy_basic(r, p, legal, attack=True, yes=True,
                        target_player="opp")


def _rat_policy(r, p, legal):
    return policy_basic(r, p, legal, attack=True, yes=True,
                        target_player="opp")


def _end_only(r, p, legal):
    return policy_basic(r, p, legal, attack=False)


def _cancel_policy(r, p, legal):
    return policy_basic(r, p, legal, attack=True, cancel_first=True,
                        target_player="opp")


def _ced_stop(runner, actions):
    if not runner.at_prompt():
        return False
    p = runner.prompt()
    if p["name"] not in ("SELECT_BATTLECMD", "SELECT_IDLECMD"):
        return False
    return any(e["kind"] == "battle" for e in runner.session.events)


def _cancel_stop(runner, actions):
    if not runner.at_prompt():
        return False
    return (runner.prompt()["name"] == "SELECT_BATTLECMD"
            and any(a["label"].startswith("cancel") for a in actions))


def _stop_bc(r, a):
    return r.at_prompt() and r.prompt()["name"] == "SELECT_BATTLECMD"


def _stop_damage_any(r, a):
    return (r.at_prompt() and any(e["kind"] == "damage"
                                  for e in r.session.events)
            and r.prompt()["name"] in ("SELECT_BATTLECMD", "SELECT_IDLECMD",
                                       "SELECT_CHAIN"))


def _stop_rat(r, a):
    return (r.at_prompt()
            and any(e["kind"] == "spsummoning" for e in r.session.events)
            and r.prompt()["name"] in ("SELECT_BATTLECMD", "SELECT_IDLECMD"))


def _stop_hayabusa(r, a):
    if not r.at_prompt():
        return False
    return (r.prompt()["name"] in ("SELECT_BATTLECMD", "SELECT_IDLECMD")
            and sum(1 for e in r.session.events if e["kind"] == "battle") >= 2)


def _mp2_policy(r, p, legal):
    from .battle_cases import _first
    if p["name"] == "SELECT_BATTLECMD":
        hit = _first(legal, ("attack:",))
        if hit:
            return hit
        hit = _first(legal, ("to_m2",))
        if hit:
            return hit
        return _first(legal, ("to_ep",)) or legal[0]
    return policy_basic(r, p, legal, attack=True)


def _mp2_stop(r, a):
    if not r.at_prompt():
        return False
    return any(e["kind"] == "new_phase" and e.get("raw") == "0001"
               for e in r.session.events)
