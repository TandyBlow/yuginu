"""Target selection and placement choices for the R13 engine policy."""
from .engine_labels import codes_in, card_type


def select(raw, st, player, step, failures, opp_mode="pass", idx=0):
    targets = [int(t.get("card")) for t in ((step or {}).get("target") or ())
               if t.get("card") is not None]
    if player != 0:
        if opp_mode == "any_choice" and raw:
            return raw[idx % len(raw)]
        return raw[0]
    if targets:
        want = set(targets)
        for c in raw:
            if set(codes_in(c.get("label"))) == want:
                return c
        for c in raw:
            if want <= set(codes_in(c.get("label"))):
                return c
        failures.append({
            "i": st.get("i"), "kind": "planned_target_not_found",
            "targets": targets,
            "labels": [str(x.get("label")) for x in raw][:20]})
    return raw[0]


def place(raw, player, step, opp_mode="pass", idx=0):
    if player != 0 or step is None:
        if player != 0 and opp_mode == "any_choice" and raw:
            return raw[idx % len(raw)]
        return raw[0]
    op = step.get("op")
    outs = step.get("outcomes") or ()
    to_opp = any(isinstance(o, dict) and
                 o.get("op") == "special_summon_to_opponent" for o in outs)
    want_pl = 1 if to_opp else 0
    is_mon = bool(card_type(step.get("card")) & 0x1) or op == "summon"
    want_loc = 8 if op == "set_trap" else (4 if is_mon else 8)
    cells_list = []
    for c in raw:
        lab = str(c.get("label"))
        if lab.startswith("place:"):
            cells = [tuple(int(v) for v in part.split("/"))
                     for part in lab[6:].split(",") if part]
            cells_list.append((c, cells))
    for c, cells in cells_list:
        if cells and all(x[0] == want_pl and x[1] == want_loc
                         for x in cells):
            return c
    for c, cells in cells_list:
        if cells and all(x[0] == want_pl for x in cells):
            return c
    return raw[0]
