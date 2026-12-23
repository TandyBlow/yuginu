"""Executor choice and wanted-card patches for R10 semantics."""

_ORIG_CHOOSE = None
_ORIG_WANTED_GUIDE = None
_ORIG_WANTED_SELECT = None

STEP_ACTIONS = {
    "special_summon": {"special_summon"}, "self_summon": {"special_summon"},
    "search": {"to_hand"}, "recover": {"to_hand"},
    "send_to_grave": {"send_to_grave"},
    "place_zone": {"place_zone", "set"}, "set_szone": {"set"},
    "activate_szone": {"place_zone", "set"},
}


def set_originals(orig_choose, orig_guide, orig_select):
    global _ORIG_CHOOSE, _ORIG_WANTED_GUIDE, _ORIG_WANTED_SELECT
    _ORIG_CHOOSE = orig_choose
    _ORIG_WANTED_GUIDE = orig_guide
    _ORIG_WANTED_SELECT = orig_select


def wanted_r10(step):
    out = list(_ORIG_WANTED_GUIDE(step) if _ORIG_WANTED_GUIDE else ())
    if step.get("add_target") is not None:
        out.append(int(step["add_target"]))
    return out


def wanted_select_r10(step):
    out = list(_ORIG_WANTED_SELECT(step) if _ORIG_WANTED_SELECT else ())
    if step.get("add_target") is not None:
        out.append(int(step["add_target"]))
    return out


def choose_r10(self, p, legal, raw):
    name = p.get("name")
    step = (self.pending or {}).get("step") or {}
    if name == "SELECT_IDLECMD":
        return _ORIG_CHOOSE(self, p, legal, raw)
    if name in ("SELECT_CARD", "SELECT_SUM") and \
            step.get("op") == "activate_szone":
        for i in range(self.cursor, len(self.plan)):
            st = self.plan[i]
            if int(st.get("actor", 0) or 0) == int(step.get("actor", 0) or 0):
                old = (self.pending or {}).get("step_index")
                if old is not None:
                    self.done_steps.add(old)
                self.cursor = i + 1
                self.pending = {"step": st, "step_index": i}
                step = st
                break
    if name == "SELECT_YESNO" and step.get("add_target") is not None:
        yes = [c for c in legal if c.get("label", "").startswith("yes")]
        if yes:
            return yes[0], "yes_for_add_target", None, step
    if name == "SELECT_OPTION":
        fact = (self.facts or {}).get(int(step.get("actor", 0) or 0)) or {}
        eff = next((e for e in fact.get("effects", ())
                    if e.get("id") == step.get("effect_id")), None)
        mapping = (eff or {}).get("option_actions") or {}
        wanted = STEP_ACTIONS.get(step.get("op"), set())
        if mapping and wanted:
            for c in legal:
                lab = c.get("label", "")
                if not lab.startswith("option:"):
                    continue
                tail = lab.split(":", 1)[1]
                if tail.isdigit() and mapping.get(int(tail)) in wanted:
                    return c, f"option_match:{lab}", None, step
    return _ORIG_CHOOSE(self, p, legal, raw)
