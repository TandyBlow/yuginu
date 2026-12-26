"""Window checkpoint helpers for branch execution."""
from experiments.circular_v2.r258 import engine as E, routes as RT

TARGET_PROMPTS = ("SELECT_CARD", "SELECT_TARGET", "SELECT_UNSELECT_CARD")


def open_at_window(spec, actions, prefix_len):
    r = E.open_arena(spec)
    r.replay(list(actions[:int(prefix_len)]))
    if not r.at_prompt():
        r.close()
        raise RuntimeError("window prefix did not end at a prompt")
    return r


def offered_choices(r, cid):
    legal, _ = E.choices(r)
    return legal, [c for c in legal
                   if f"c{int(cid)}" in str(c.get("label"))]


def choose_target(r, legal, target_label=None):
    if target_label is not None:
        for c in legal:
            if str(c.get("label")) == str(target_label):
                return c
    for c in legal:
        lab = str(c.get("label"))
        if "cancel" not in lab and "none" not in lab:
            return c
    return None


def next_suffix_opp(suffix, ptr, player):
    for j in range(ptr, len(suffix)):
        ent = suffix[j]
        if ent.get("player") == player:
            return j, ent
    return None, None


def match_suffix(prompt_name, legal, suffix, ptr, player):
    j, ent = next_suffix_opp(suffix, ptr, player)
    if ent is None:
        return None, ptr, "exhausted"
    labels = {str(c.get("label")): c for c in legal}
    if ent.get("pt") == prompt_name:
        if str(ent.get("label")) in labels:
            return labels[str(ent.get("label"))], j + 1, "matched"
        return None, ptr, "interrupted"
    p = RT.pass_choice(legal)
    if p is not None:
        return p, ptr, "pass_extra"
    return None, ptr, "interrupted"
