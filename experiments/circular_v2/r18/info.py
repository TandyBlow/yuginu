"""Public-info observation, dedup keys, and safety/audit helpers."""
import hashlib
import json

from ..r16.state_hash import public_snapshot, state_digest
from ..attack_rules import attack_summary

# Public observable fields: drop SM hook tables that can leak hidden cards.
PUBLIC_KEYS = (
    "turn_player", "turn_count", "phase", "lp", "deck_counts", "zones",
    "normal_summon_activity", "activity", "restrictions", "chain", "atkdef",
)


SM_KEYS = ("dyn_effects", "player_effects", "flags", "blocked_effects")


def _hidden_codes(snap, viewer):
    codes = set()
    for p in (0, 1):
        z = snap["zones"][str(p)]
        if p != viewer:
            for name in ("hand", "extra"):
                codes.update(c.get("code", 0) for c in z.get(name, []))
    for order in snap.get("deck_order") or []:
        for item in order or []:
            if isinstance(item, dict):
                codes.add(item.get("code", 0))
            elif isinstance(item, int):
                codes.add(item)
    codes.discard(0)
    return codes


def _clean_sm(obj, hidden):
    if isinstance(obj, dict):
        return {str(k): _clean_sm(v, hidden) for k, v in sorted(obj.items())}
    if isinstance(obj, list):
        return [_clean_sm(x, hidden) for x in obj]
    if isinstance(obj, int) and obj in hidden:
        return 0
    return obj


def public_sm_tables(snap, viewer):
    hidden = _hidden_codes(snap, viewer)
    return {k: _clean_sm(snap.get(k), hidden) for k in SM_KEYS}


def public_sm_digest(snap, viewer):
    blob = json.dumps(public_sm_tables(snap, viewer), sort_keys=True,
                      separators=(",", ":"), default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


def _card_code_list(items, keep_code):
    out = []
    for c in items:
        if keep_code:
            out.append({"code": c.get("code", 0), "sequence": c.get("sequence"),
                        "position": c.get("position"),
                        "disabled": bool(c.get("disabled"))})
        else:
            out.append({"code": 0, "sequence": c.get("sequence"),
                        "position": 10, "disabled": False})
    return out


def public_observation(snap, viewer):
    """Fair public-info view: own hand/extra known; hidden zones anonymous."""
    if not snap:
        return snap
    out = {
        "turn_player": snap.get("turn_player"),
        "turn_count": snap.get("turn_count"),
        "phase": snap.get("phase"),
        "lp": list(snap.get("lp", [0, 0])),
        "deck_counts": list(snap.get("deck_counts", [0, 0])),
        "normal_summon_activity": snap.get("normal_summon_activity"),
        "activity": snap.get("activity"),
        "restrictions": snap.get("restrictions"),
        "chain": snap.get("chain"),
        "atkdef": snap.get("atkdef"),
        "zones": {},
    }
    for p in (0, 1):
        z = snap["zones"][str(p)]
        nz = {}
        for name in ("hand", "mzone", "szone", "grave", "removed", "extra"):
            items = z.get(name, [])
            if name == "hand" and p != viewer:
                nz[name] = _card_code_list(items, False)
            elif name == "extra" and p != viewer:
                nz[name] = _card_code_list(items, False)
            else:
                nz[name] = _card_code_list(items, True)
        if "fzone" in z:
            nz["fzone"] = _card_code_list(z["fzone"], True)
        out["zones"][str(p)] = nz
    out["deck_order"] = [[], []]
    out["sm_digest"] = public_sm_digest(snap, viewer)
    out["attack_state"] = attack_summary(snap, viewer)
    return out


def public_digest(obs):
    if not obs:
        return "none"
    blob = json.dumps(obs, sort_keys=True, separators=(",", ":"),
                      default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


def _zero_hidden_codes(obj, viewer, loc=None):
    """Recursively zero card codes in hidden zones inside prompt payloads."""
    if isinstance(obj, dict):
        info = obj.get("info")
        hidden = False
        if isinstance(info, dict):
            p = info.get("player")
            l = info.get("location")
            if p != viewer and l in (1, 2, 64):  # deck, hand, extra
                hidden = True
            if l == 1 and p == viewer:  # own deck: keep code, hide sequence
                obj = dict(obj)
                obj["info"] = dict(info, sequence=-1)
        if hidden:
            obj = dict(obj)
            obj["code"] = 0
            if isinstance(obj.get("info"), dict):
                obj["info"] = dict(obj["info"], sequence=-1,
                                   position=0)
            if "param" in obj:
                obj["param"] = 0
        return {k: _zero_hidden_codes(v, viewer) for k, v in obj.items()
                if k not in ("raw", "raw_payload_hex")}
    if isinstance(obj, list):
        return [_zero_hidden_codes(x, viewer) for x in obj]
    return obj


def public_prompt_key(prompt, viewer):
    """Prompt identity that does not encode hidden opponent information."""
    safe = _zero_hidden_codes(prompt, viewer)
    blob = json.dumps(safe, sort_keys=True, separators=(",", ":"),
                      default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def state_key(obs, info_mode, viewer):
    if info_mode == "public_info":
        return public_digest(obs)
    return state_digest(obs)


class Visited:
    def __init__(self, enabled=True, limit=200000):
        self.enabled = enabled
        self.seen = {}
        self.limit = limit
        self.hits = 0
        self.pruned = 0

    def check(self, key):
        if not self.enabled or key in ("", "none"):
            return False
        if key in self.seen:
            self.hits += 1
            self.pruned += 1
            return True
        if len(self.seen) < self.limit:
            self.seen[key] = len(self.seen)
        return False


def sm_digest(snap):
    if not snap:
        return "none"
    key = {
        "dyn": snap.get("dyn_effects"), "pe": snap.get("player_effects"),
        "fl": snap.get("flags"), "be": snap.get("blocked_effects"),
    }
    blob = json.dumps(key, sort_keys=True, separators=(",", ":"),
                      default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


def native_plus_sm_digest(native_hex, snap):
    h = hashlib.sha1()
    h.update(bytes.fromhex(native_hex) if isinstance(native_hex, str)
             else bytes(native_hex or b""))
    h.update(sm_digest(snap).encode())
    return h.hexdigest()


def legacy_public_snapshot(snap, viewer):
    return public_snapshot(snap, viewer)
