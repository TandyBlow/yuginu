"""Generic attack-capability rules over engine snapshots (no card specifics)."""

# ocgcore effect codes (ocgcore-arena/effect.h)
CANNOT_DIRECT_ATTACK = 73
DIRECT_ATTACK = 74
CANNOT_ATTACK = 85
CANNOT_ATTACK_ANNOUNCE = 86
EXTRA_ATTACK = 194
EXTRA_ATTACK_MONSTER = 346


def _codes(rows):
    out = []
    for row in rows or ():
        if isinstance(row, (list, tuple)) and row:
            out.append(int(row[0]))
        elif isinstance(row, dict):
            for key in ("code", "effect_code"):
                if key in row:
                    out.append(int(row[key]))
                    break
    return out


def _player_effect_codes(obs, player):
    pe = (obs or {}).get("player_effects") or {}
    rows = pe.get(str(player), pe.get(player, []))
    return _codes(rows)


def _monster_effect_codes(obs, fid):
    de = (obs or {}).get("dyn_effects") or {}
    rows = de.get(str(fid), de.get(fid, []))
    return _codes(rows)


def _zone_by_seq(obs, player):
    out = {}
    for c in ((obs or {}).get("zones", {}).get(str(player), {})
              .get("mzone") or []):
        seq = c.get("sequence")
        if seq is not None:
            out[int(seq)] = c
    return out


def attack_summary(obs, player):
    """Return per-monster eligibility plus safe/optimistic damage caps.

    safe: guaranteed lower bound for direct battle damage.
    cap: ordering/optimistic cap honoring clear attack restrictions.
    """
    player = int(player)
    pre = (obs or {}).get("attack_state") if isinstance(obs, dict) else None
    if isinstance(pre, dict) and pre.get("player") == player:
        return pre
    rows = ((obs or {}).get("atkdef") or {}).get(str(player), [])
    zones = _zone_by_seq(obs, player)
    pe_codes = set(_player_effect_codes(obs, player))
    player_blocked = CANNOT_ATTACK in pe_codes
    player_announce = CANNOT_ATTACK_ANNOUNCE in pe_codes
    attackers = []
    for r in rows:
        pos = int(r.get("position") or 0)
        if not (pos & 0x1) or (pos & 0x8):
            continue
        seq = r.get("sequence")
        card = zones.get(int(seq), {}) if seq is not None else {}
        fid = card.get("fid")
        codes = set(_monster_effect_codes(obs, fid)) if fid is not None else set()
        reasons = []
        can_attack = True
        if player_blocked or CANNOT_ATTACK in codes:
            can_attack = False
            reasons.append("cannot_attack")
        if CANNOT_ATTACK_ANNOUNCE in codes:
            can_attack = False
            reasons.append("cannot_attack_announce")
        can_direct = can_attack and CANNOT_DIRECT_ATTACK not in codes
        if not can_direct and can_attack:
            reasons.append("cannot_direct_attack")
        extra = 1 if (codes & {EXTRA_ATTACK, EXTRA_ATTACK_MONSTER}) else 0
        atk = max(0, int(r.get("atk") or 0))
        attackers.append({
            "code": int(card.get("code") or 0), "sequence": seq, "fid": fid,
            "atk": atk, "can_attack": can_attack, "can_direct": can_direct,
            "extra_attack": extra, "reasons": reasons,
        })
    playable = [a for a in attackers if a["can_attack"]]
    direct = [a for a in playable if a["can_direct"]]
    if player_blocked:
        cap = safe = 0
    elif player_announce:
        vals = [a["atk"] * (1 + a["extra_attack"]) for a in playable]
        cap = max(vals) if vals else 0
        safe = 0  # conditional announce restriction cannot prove an attack.
    else:
        cap = sum(a["atk"] * (1 + a["extra_attack"]) for a in direct)
        safe = sum(a["atk"] for a in direct)
    return {
        "player": player, "attackers": attackers, "cap": int(cap),
        "safe": int(safe), "player_blocked": player_blocked,
        "player_announce": player_announce, "n_attackers": len(playable),
    }


def field_attack_cap(obs, player):
    s = attack_summary(obs, player)
    return s["cap"], s["n_attackers"]


def field_safe_attack(obs, player):
    return attack_summary(obs, player)["safe"]
