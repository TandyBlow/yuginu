"""Deterministic policies over engine-reported legal choices."""

PASS_LABELS = ("no_chain", "no:", "cancel", "finish", "to_ep", "to_m2",
               "place:none")


def _prefix(choice):
    return choice["label"].split(":", 1)[0]


def is_pass_choice(choice):
    label = choice["label"]
    if label in PASS_LABELS:
        return True
    return label.startswith(("no:", "no_chain", "cancel", "finish", "to_ep",
                             "to_m2", "place:none", "select:none"))


def pass_choice(legal):
    for key in PASS_LABELS:
        for c in legal:
            if c["label"] == key or c["label"].startswith(key):
                return c
    if len(legal) == 1:
        return legal[0]
    return None


def policy_decline(runner, prompt, legal):
    return pass_choice(legal) or (legal[0] if legal else None)


def policy_first(runner, prompt, legal):
    return legal[0] if legal else None


def policy_greedy(runner, prompt, legal):
    if not legal:
        return None
    name = prompt["name"]
    by = {_prefix(c): c for c in legal}
    if name == "SELECT_CHAIN":
        if prompt.get("forced"):
            return legal[0]
        ch = [c for c in legal if c["label"].startswith("chain:")]
        return ch[0] if ch else pass_choice(legal)
    if name == "SELECT_IDLECMD":
        for pref in ("activate", "spsummon", "summon", "sset", "mset"):
            hits = [c for c in legal if c["label"].startswith(pref + ":")]
            if hits:
                return hits[0]
        return by.get("to_bp") or by.get("to_ep") or by.get("reposition") or legal[0]
    if name == "SELECT_BATTLECMD":
        direct = [c for c in legal if c["label"].startswith("attack:")
                  and c.get("direct")]
        att = [c for c in legal if c["label"].startswith("attack:")]
        act = [c for c in legal if c["label"].startswith("activate:")]
        hit = (direct or att or act)
        return hit[0] if hit else (by.get("to_ep") or by.get("to_m2") or legal[0])
    if name in ("SELECT_YESNO", "SELECT_EFFECTYN"):
        yes = [c for c in legal if c["label"].startswith("yes")]
        no = [c for c in legal if c["label"].startswith("no")]
        if prompt.get("desc") == 31 and yes:
            return yes[0]
        if prompt.get("desc") == 30 and yes:
            return yes[0]
        if no:
            return no[0]
        return legal[0]
    if name == "SELECT_POSITION":
        for bit in (1, 4, 2, 8):
            if f"position:{bit}" in by:
                return by[f"position:{bit}"]
    return legal[0]


INTERFERENCE_PROMPTS = frozenset({
    "SELECT_CHAIN", "SELECT_EFFECTYN", "SELECT_YESNO", "SELECT_OPTION"})


def interference_cost(prompt, choice):
    """One interference = one optional activation/action by the responder."""
    if is_pass_choice(choice):
        return 0
    name = prompt.get("name", "")
    if name in INTERFERENCE_PROMPTS:
        return 1
    if name in ("SELECT_IDLECMD", "SELECT_BATTLECMD"):
        return 1 if choice["label"].startswith(
            ("activate:", "summon:", "spsummon:", "attack:", "sset:", "mset:")) else 0
    return 0


def policy_activate(runner, prompt, legal):
    """Activate any offered chain, otherwise decline/pass."""
    if prompt["name"] == "SELECT_CHAIN":
        ch = [c for c in legal if c["label"].startswith("chain:")]
        if ch:
            return ch[0]
    if prompt["name"] in ("SELECT_YESNO", "SELECT_EFFECTYN"):
        yes = [c for c in legal if c["label"].startswith("yes")]
        if yes and prompt.get("desc") not in (30,):
            return yes[0]
    return policy_decline(runner, prompt, legal)


def _resolve(policy):
    if callable(policy):
        return policy
    table = {"decline": policy_decline, "greedy": policy_greedy,
             "first": policy_first, "activate": policy_activate}
    if policy not in table:
        raise ValueError(f"unknown policy: {policy}")
    return table[policy]


def resolve_policy(policy):
    return _resolve(policy)


def describe_choice(prompt, choice, player, self_player):
    who = "我方" if player == self_player else "对方"
    label = choice["label"]
    p = label.split(":", 1)[0]
    if p == "to_bp":
        return f"{who} 进入战斗阶段"
    if p == "to_ep":
        return f"{who} 结束回合/阶段"
    if p == "to_m2":
        return f"{who} 进入主要阶段2"
    if p == "attack":
        return f"{who} 宣言攻击 {label}"
    if p == "chain":
        return f"{who} 发动连锁 {label}"
    if p == "no_chain":
        return f"{who} 放弃连锁"
    if p == "activate":
        return f"{who} 发动效果 {label}"
    if p in ("summon", "spsummon", "mset", "sset", "reposition"):
        names = {"summon": "通常召唤", "spsummon": "特殊召唤",
                 "mset": "盖放怪兽", "sset": "盖放魔陷", "reposition": "变更表示形式"}
        return f"{who} {names[p]} {label}"
    if p in ("select", "tribute", "place", "position", "option", "unselect"):
        return f"{who} 选择 {label}"
    if p in ("yes", "no"):
        return f"{who} {'确认' if p == 'yes' else '拒绝'} {label}"
    return f"{who} {prompt['name']} 选择 {label}"


def render_log(actions, self_player):
    out = []
    for a in actions:
        text = a.get("label", "")
        if a.get("pt") == "SELECT_YESNO":
            text = "确认" if text.startswith("yes") else "拒绝"
        out.append(f"P{a.get('player')} {a.get('pt')}: {text}")
    return "\n".join(out)
