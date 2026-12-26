"""R25.8 real-engine driver helpers over ArenaRunner checkpoints."""
from experiments.circular_v2.r17.arena import ArenaRunner
from experiments.circular_v2.r258 import owner_lua as OL, state_ext as SE

PASS_PREF = ("no_chain", "no:", "cancel", "finish", "no", "to_ep", "to_bp")


def open_arena(spec, extended=True, stop_gc=True):
    return ArenaRunner(spec, mode="v2", extended=extended,
                       stop_gc=stop_gc)


def choices(r):
    legal, meta = r.legal()
    return list(legal or ()), meta


def find(r, exact=None, prefix=None, contains=None, index=0):
    legal, _ = choices(r)
    if exact is not None:
        for c in legal:
            if c.get("label") == exact:
                return c
        return None
    if prefix is not None:
        cand = [c for c in legal if str(c.get("label")).startswith(prefix)]
    elif contains is not None:
        cand = [c for c in legal if contains in str(c.get("label"))]
    else:
        cand = legal
    return cand[index] if index < len(cand) else None


def auto_pick(r):
    legal, _ = choices(r)
    for pref in PASS_PREF:
        for c in legal:
            lab = str(c.get("label"))
            if lab == pref or lab.startswith(pref + ":"):
                return c
    return legal[0] if legal else None


def respond(r, choice):
    if choice is None:
        raise RuntimeError("no legal choice")
    ev = r.respond(choice)
    return ev


def step(r, exact=None, prefix=None, contains=None, index=0):
    c = find(r, exact=exact, prefix=prefix, contains=contains, index=index)
    if c is None:
        c = auto_pick(r)
    respond(r, c)
    return c.get("label") if c else None


def run_until(r, stop_on, max_steps=200, script=None):
    """Drive prompts; script entries match sequentially by prompt label."""
    pending = [dict(s) for s in (script or ())]
    trace = []
    for _ in range(int(max_steps)):
        if not r.at_prompt():
            break
        p = r.prompt() or {}
        name = p.get("name")
        if stop_on and stop_on(name, p, r,
                               {"trace_len": len(trace),
                                "pending": len(pending)}):
            break
        chosen = None
        if pending:
            head = pending[0]
            if head.get("name") in (None, name) and \
                    head.get("player") in (None, p.get("player")):
                chosen = find(r, exact=head.get("exact"),
                              prefix=head.get("prefix"),
                              contains=head.get("contains"),
                              index=int(head.get("index", 0)))
                if chosen is not None:
                    pending.pop(0)
        if chosen is None:
            chosen = auto_pick(r)
        if chosen is None:
            break
        trace.append((name, p.get("player"), chosen.get("label")))
        respond(r, chosen)
    return trace


def snapshot(r, owner_map=None):
    snap = r.snapshot2()
    owners = owner_map if owner_map is not None else \
        OL.capture_owners(r.session)
    return SE.from_snapshot(snap, owners), snap


def raw_events(r):
    return [dict(e) for e in r.session.events]


def owner_map_for_initial(snap):
    return SE.record_owners({}, snap)
