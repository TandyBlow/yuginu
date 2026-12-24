"""R19 public-information masking, online policy, semantic replay helpers."""
import copy

from ..r16.policy import policy_decline, pass_choice
from ..r16.search_core import lite_entry, _do
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from ..r18 import info as I
from ..r18 import ordering as O
from . import paths

HIDDEN_LOCS = (1, 2, 64)  # deck, hand, extra


def _mask_card(card, viewer, is_choice=False):
    if not isinstance(card, dict):
        return card
    info = card.get("info") or {}
    player = info.get("player", card.get("player"))
    loc = info.get("location", card.get("location"))
    pos = info.get("position", card.get("position"))
    if player != viewer and (loc in HIDDEN_LOCS or
                             (loc in (4, 8) and isinstance(pos, int) and pos & 0x8)):
        card = dict(card)
        card["code"] = 0
        if "info" in card and isinstance(card["info"], dict):
            card["info"] = dict(card["info"], sequence=-1, position=0)
        return card
    if player == viewer and loc == 1 and isinstance(card.get("info"), dict):
        card = dict(card)
        card["info"] = dict(card["info"], sequence=-1)
    return card


def _mask_label(label, viewer, prompt_cards):
    parts = label.split(":")
    if not parts or parts[0] not in ("select", "select_sum", "activate",
                                     "chain", "summon", "spsummon",
                                     "reposition", "mset", "sset"):
        return label
    out = list(parts)
    for i, tok in enumerate(out):
        if tok.startswith("c") and tok[1:].isdigit():
            code = int(tok[1:])
            hidden = False
            for c in prompt_cards:
                if c.get("code") == code:
                    info = c.get("info") or {}
                    p = info.get("player")
                    loc = info.get("location")
                    pos = info.get("position")
                    if p != viewer and (loc in HIDDEN_LOCS or
                                        (loc in (4, 8) and isinstance(pos, int)
                                         and pos & 0x8)):
                        hidden = True
                    break
            if hidden:
                out[i] = "c0"
            elif i == len(out) - 1 and len(out) >= 4 and out[2].startswith("p") \
                    and out[2][1:] == str(viewer) and out[3].isdigit() \
                    and len(out) == 4:
                # own deck search: sequence is hidden order
                pass
    return _CARD_TOKEN.sub(
        lambda m: (f"c{m.group(1)}@p{m.group(2)}:{m.group(3)}:*"
                   if m.group(2) is not None and int(m.group(1)) in
                   _hidden_codes_for_viewer(prompt_cards, viewer)
                   and int(m.group(2)) == viewer and int(m.group(3)) in (1, 64)
                   else m.group(0)), ":".join(out))


def _hidden_codes_for_viewer(prompt_cards, viewer):
    codes = set()
    for c in prompt_cards:
        info = c.get("info") or {}
        p = info.get("player", c.get("player"))
        loc = info.get("location", c.get("location"))
        if p == viewer and loc in (1, 64):
            codes.add(c.get("code"))
    return codes


def sanitize_prompt_legal(prompt, legal, viewer):
    """Return policy-safe prompt and legal views plus original index map."""
    pcards = [c for c in (prompt.get("cards") or []) if isinstance(c, dict)]
    sp = copy.deepcopy(prompt)
    sp["cards"] = [_mask_card(c, viewer, True) for c in pcards]
    if isinstance(sp.get("chains"), list):
        sp["chains"] = [
            dict(x, code=0) if x.get("info", {}).get("player") not in
            (None, viewer) and x.get("info", {}).get("location") in HIDDEN_LOCS
            else x for x in sp["chains"]]
    views, orig = [], []
    for idx, c in enumerate(legal):
        vc = dict(c)
        vc["label"] = _mask_label(c.get("label", ""), viewer, pcards)
        vc["cards"] = [_mask_card(x, viewer, True)
                       for x in (c.get("cards") or [])]
        views.append(vc)
        orig.append(idx)
    return sp, views, orig


def public_observation_strict(snap, viewer):
    """R18 public view plus masking of face-down opponent field cards."""
    obs = I.public_observation(snap, viewer)
    if not obs or not snap:
        return obs
    for p in (0, 1):
        if p == viewer:
            continue
        for zone in ("mzone", "szone", "fzone"):
            src = snap["zones"][str(p)].get(zone, [])
            for i, item in enumerate(obs["zones"][str(p)].get(zone, [])):
                pos = (src[i].get("position") if i < len(src) else 0) or 0
                if pos & 0x8:
                    item["code"] = 0
                    item["position"] = 0
        if obs.get("atkdef") and str(p) in obs["atkdef"]:
            rows = obs["atkdef"][str(p)]
            for i, row in enumerate(rows):
                if isinstance(row.get("position"), int) and row["position"] & 0x8:
                    rows[i] = dict(row, atk=0, def_=0)
    # canonicalize script-model effect tables: list order can depend on deck order
    import hashlib
    import json as _json
    def norm(x):
        if isinstance(x, dict):
            return {str(k): norm(v) for k, v in sorted(x.items())}
        if isinstance(x, list):
            return sorted((norm(v) for v in x),
                          key=lambda v: _json.dumps(v, sort_keys=True,
                                                    default=str))
        return x
    tbl = norm(I.public_sm_tables(snap, viewer))
    obs["sm_digest"] = hashlib.sha1(
        _json.dumps(tbl, sort_keys=True, default=str).encode()).hexdigest()
    return obs


def public_digest_strict(obs):
    return I.public_digest(obs)


def run_public_online_policy(spec, prefix=(), viewer=1, max_steps=500,
                             corpus=None, max_prompts=600,
                             record_trace=False):
    """Leak-free deterministic online policy: only public obs + masked legal."""
    corpus = corpus or shared_corpus_instance()
    runner = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                         prefix=prefix, stop_gc=True)
    trace = []
    status = "PROMPT_LIMIT"
    actions = 0
    try:
        start_t = runner.state["turn_count"]
        start_p = runner.state["turn_player"]
        if runner.win_info():
            return _pol_result(runner, "ALREADY_ENDED", actions, trace)
        for step in range(max_steps):
            if runner.win_info():
                status = ("WIN_SELF" if runner.win_info()["winner"] == viewer
                          else "WIN_OPP")
                break
            if runner.ev["kind"] == "end":
                status = "ENGINE_END"
                break
            if (runner.state["turn_count"] != start_t or
                    runner.state["turn_player"] != start_p):
                status = "TURN_CHANGED"
                break
            p = runner.prompt()
            legal, meta = runner.legal(p)
            if meta.get("blocked"):
                status = "UNSUPPORTED"
                break
            if not legal:
                status = "NO_LEGAL"
                break
            if p.get("player") != viewer:
                ch = policy_decline(runner, p, legal)
                if ch is None:
                    status = "OPP_STUCK"
                    break
                runner.respond(ch, record=True)
                actions += 1
                continue
            obs = public_observation_strict(runner.snapshot2(), viewer)
            sp, views, orig = sanitize_prompt_legal(p, legal, viewer)
            ordered = O.order_choices(sp, views, obs, viewer, None)
            id_to_idx = {id(v): i for i, v in enumerate(views)}
            picked = None
            picked_mask = None
            for vc in ordered:
                oi = orig[id_to_idx[id(vc)]]
                ch = legal[oi]
                entry, retry = _do(runner, ch, p)
                if retry:
                    status = "RETRY"
                    picked = None
                    break
                picked = (ch, entry)
                picked_mask = vc.get("label")
                break
            if picked is None:
                status = status if status == "RETRY" else "ALL_RETRY"
                break
            ch, entry = picked
            actions += 1
            if record_trace:
                trace.append({"step": step, "pt": p["name"],
                              "label": ch["label"],
                              "masked": picked_mask,
                              "player": viewer})
            if runner.win_info():
                status = ("WIN_SELF" if runner.win_info()["winner"] == viewer
                          else "WIN_OPP")
                break
    except Exception as exc:
        status = "ERROR"
        trace.append({"error": f"{type(exc).__name__}: {exc}"})
    finally:
        res = _pol_result(runner, status, actions, trace)
        runner.close()
    return res


def _pol_result(runner, status, actions, trace):
    win = runner.win_info()
    return {"status": status, "win": win, "actions": actions,
            "turn_state": dict(runner.state), "trace": trace}


def semantic_replay(spec, route, viewer=1, corpus=None, mode="v2",
                    flexible_hand=False, exact=False, return_prefix=False):
    """Match route actions by public semantic label, not prompt hash/sequence."""
    corpus = corpus or shared_corpus_instance()
    from ..r16.search_core import prompt_hash
    runner = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                         prefix=(), stop_gc=True)
    chosen_prefix = []
    def _fail(idx, reason, **extra):
        out = {"ok": False, "diverged_at": idx, "reason": reason, **extra}
        if return_prefix:
            out["prefix"] = chosen_prefix
        return out
    try:
        for idx, ent in enumerate(route):
            if runner.win_info():
                break
            if runner.ev["kind"] != "prompt":
                return _fail(idx, "duel_ended_before_route")
            p = runner.prompt()
            legal, meta = runner.legal(p)
            if meta.get("blocked") or not legal:
                return _fail(idx, "blocked_or_no_legal")
            want_pt, want_lab = ent.get("pt"), ent.get("label", "")
            if p["name"] != want_pt:
                return _fail(idx, f"prompt {p['name']} != {want_pt}")
            if exact and ent.get("ph") and prompt_hash(p) != ent.get("ph"):
                return _fail(idx, "prompt_hash_changed")
            if exact:
                ch = next((c for c in legal if c["label"] == want_lab), None)
            else:
                ch = _match_choice(legal, want_lab)
                if ch is None and flexible_hand:
                    ch = _match_hand_flexible(legal, want_lab, viewer,
                                              p["name"])
            if ch is None:
                return _fail(idx, f"no match for {want_lab}",
                             legal=[c["label"] for c in legal][:8])
            entry, retry = _do(runner, ch, p)
            if retry:
                return _fail(idx, "retry")
            if return_prefix:
                chosen_prefix.append(entry)
        win = runner.win_info()
        ok = bool(win and win["winner"] == viewer)
        evs = runner.session.events
        rand = [e for e in evs if e["kind"] in ("random_selected", "rng")]
        out = {"ok": ok, "win": win, "final_state": dict(runner.state),
               "random_events": len(rand), "diverged_at": None}
        if return_prefix:
            out["prefix"] = chosen_prefix
        return out
    except Exception as exc:
        out = {"ok": False, "reason": f"{type(exc).__name__}: {exc}",
               "diverged_at": None}
        if return_prefix:
            out["prefix"] = chosen_prefix
        return out
    finally:
        runner.close()


def _strip_seq(label):
    return canonical_label(label)


import re as _re
_CARD_TOKEN = _re.compile(r"c(\d+)@(?:p(\d+))?:(\d+):(-?\d+)")


def canonical_label(label):
    """Canonical action identity dropping prompt enumeration/sequence tokens."""
    parts = label.split(":")
    if not parts:
        return label
    pref = parts[0]
    if pref in ("select", "select_sum"):
        return _CARD_TOKEN.sub(
            lambda m: (f"c{m.group(1)}@p{m.group(2)}:{m.group(3)}"
                       if m.group(2) is not None
                       else f"c{m.group(1)}@{m.group(3)}"), label)
    if pref == "chain":
        # chain:<chain_index>:c<code>:d<desc>:<loc>:<seq>
        if len(parts) >= 6:
            return ":".join([parts[0]] + parts[2:])
        return label
    if pref in ("activate", "summon", "spsummon", "sset", "mset",
                "reposition", "set"):
        out = list(parts)
        if len(out) >= 4 and out[2].isdigit() and out[2] == "2":
            out[3] = "*"
        return ":".join(out)
    return label


def _match_choice(legal, want):
    for c in legal:
        if c["label"] == want:
            return c
    cw = canonical_label(want)
    for c in legal:
        if canonical_label(c["label"]) == cw:
            return c
    return None


def _cards_loc_profile(cards):
    prof = []
    for c in cards or []:
        info = c.get("info") or {}
        p = c.get("player", info.get("player"))
        loc = c.get("location", info.get("location"))
        prof.append((f"p{p}", str(loc)))
    return sorted(prof)


def _match_hand_flexible(legal, want, viewer, prompt_name):
    """Allow own-hand cost selections to substitute another legal hand card."""
    if prompt_name not in ("SELECT_CARD", "SELECT_UNSELECT_CARD",
                           "SELECT_TRIBUTE", "SELECT_RELEASE"):
        return None
    ms = list(_CARD_TOKEN.finditer(want))
    if not ms:
        return None
    n = len(ms)
    for m in ms:
        if m.group(2) != str(viewer) or m.group(3) != "2":
            return None
    for c in legal:
        cards = [x for x in (c.get("cards") or []) if x]
        if len(cards) != n:
            continue
        if all(_card_field(x, "player") == viewer and
               _card_field(x, "location") == 2 for x in cards):
            return c
    return None


def _card_field(card, key):
    info = card.get("info") or {}
    return info.get(key, card.get(key))


def swap_unseen_spec(spec, i, j):
    s2 = copy.deepcopy(spec)
    s2["deck"][i], s2["deck"][j] = s2["deck"][j], s2["deck"][i]
    return s2


def swap_opp_hand_spec(spec, i=0, j=4):
    s2 = copy.deepcopy(spec)
    d = s2["opp_deck"]
    d[i], d[j] = d[j], d[i]
    return s2
