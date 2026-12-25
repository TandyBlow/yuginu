"""R25.7 observation views: known/unknown information per observer."""
from collections import Counter

from .state import is_facedown_position, HAND, MZONE, SZONE, GRAVE, REMOVED, EXTRA, DECK

OBS_SCHEMA = "r257_observation_v1"


def _hidden_count(entries):
    return sum(1 for e in entries if is_facedown_position(e.get("position")))


def observe(state, observer):
    """Return an observation view for observer 0/1, 'public' or 'omniscient'."""
    omni = observer == "omniscient"
    out = {"schema": OBS_SCHEMA, "observer": observer,
           "turn": state.get("turn"), "phase": state.get("phase"),
           "active": state.get("active"),
           "chain": [dict(x) for x in (state.get("chain") or ())],
           "players": {}, "constraints": dict(state.get("constraints") or {})}
    for p in ("0", "1"):
        pl = state["players"][p]
        own = omni or str(observer) == p
        hand = list(pl["hand"]) if own else None

        def vis_zone(entries):
            rows = []
            for e in entries:
                faceup = not is_facedown_position(e.get("position"))
                code = e.get("code") if (own or faceup) else None
                rows.append({"code": code, "position": e.get("position"),
                             "faceup": faceup, "disabled": e.get("disabled"),
                             "overlays": list(e.get("overlays") or ())
                             if (own or faceup) else None})
            return rows

        bpos = pl.get("banished_positions") or [1] * len(pl["banished"])
        b_up, b_down = [], 0
        for c, pos in zip(pl["banished"], bpos):
            if is_facedown_position(pos):
                b_down += 1
            else:
                b_up.append(c)  # face-up banished is public information
        out["players"][p] = {
            "lp": pl["lp"], "deck_count": int(pl["deck_count"]),
            "hand": hand, "hand_count": len(pl["hand"]),
            "mzone": vis_zone(pl["mzone"]), "szone": vis_zone(pl["szone"]),
            "grave": list(pl["grave"]),
            "banished_faceup": b_up,
            "banished_facedown_count": b_down,
            "extra_count": len(pl["extra"]),
            "extra_faceup": list(pl["extra_faceup"]),
        }
    return out


def observation_digest(obs):
    """Hashable summary; equal digests mean indistinguishable observations."""
    def z(rows):
        return tuple((r["code"], r["faceup"], r["position"], r["disabled"])
                     for r in rows)
    return tuple((p, obs["players"][p]["lp"], obs["players"][p]["deck_count"],
                  tuple(obs["players"][p]["hand"])
                  if obs["players"][p]["hand"] is not None else None,
                  obs["players"][p]["hand_count"],
                  z(obs["players"][p]["mzone"]), z(obs["players"][p]["szone"]),
                  tuple(obs["players"][p]["grave"]),
                  tuple(obs["players"][p]["banished_faceup"]),
                  obs["players"][p]["banished_facedown_count"],
                  obs["players"][p]["extra_count"],
                  tuple(obs["players"][p]["extra_faceup"]))
                 for p in ("0", "1"))


def card_multiset(state, player):
    pl = state["players"][str(player)]
    c = Counter(pl["hand"] + pl["grave"] + pl["banished"] + pl["extra"]
                + pl["extra_faceup"])
    c.update(e["code"] for e in pl["mzone"] + pl["szone"])
    for e in pl["mzone"] + pl["szone"]:
        c.update(e.get("overlays") or ())
    return c
