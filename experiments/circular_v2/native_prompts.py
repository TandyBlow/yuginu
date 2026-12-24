"""Parse response-requesting engine messages into structured prompts."""
from .native_protocol import u32, info


def _entry7(p, o):
    return {"code": u32(p, o), "player": p[o + 4], "location": p[o + 5], "sequence": p[o + 6]}


def _entry_loc8(p, o):
    return {"code": u32(p, o), "info": info(u32(p, o + 4))}


def _entry_sum(p, o):
    return {"code": u32(p, o),
            "info": {"player": p[o + 4], "location": p[o + 5],
                     "sequence": p[o + 6], "position": 0},
            "param": u32(p, o + 7)}


def parse_prompt(m):
    t, p = m["type"], m["payload"]
    d = {"type": t, "name": m["name"], "raw": m["raw"].hex()}
    if t == 11:
        d["player"] = p[0]
        o = 1
        lists = []
        for _ in range(5):
            n = p[o]
            o += 1
            lists.append([_entry7(p, o + 7 * i) for i in range(n)])
            o += 7 * n
        n = p[o]
        o += 1
        act = []
        for i in range(n):
            e = {"code": u32(p, o + 11 * i), "player": p[o + 11 * i + 4],
                 "location": p[o + 11 * i + 5], "sequence": p[o + 11 * i + 6],
                 "desc": u32(p, o + 11 * i + 7)}
            act.append(e)
        o += 11 * n
        d.update(lists=lists, activate=act, to_bp=bool(p[o]), to_ep=bool(p[o + 1]),
                 can_shuffle=bool(p[o + 2]))
    elif t == 10:
        d["player"] = p[0]
        n = p[1]
        o = 2
        d["activate"] = [{"code": u32(p, o + 11 * i), "player": p[o + 11 * i + 4],
                          "location": p[o + 11 * i + 5], "sequence": p[o + 11 * i + 6],
                          "desc": u32(p, o + 11 * i + 7)} for i in range(n)]
        o += 11 * n
        n = p[o]
        o += 1
        d["attack"] = [{"code": u32(p, o + 8 * i), "player": p[o + 8 * i + 4],
                        "location": p[o + 8 * i + 5], "sequence": p[o + 8 * i + 6],
                        "direct": bool(p[o + 8 * i + 7])} for i in range(n)]
        o += 8 * n
        d["to_m2"], d["to_ep"] = bool(p[o]), bool(p[o + 1])
    elif t == 12:
        d.update(player=p[0], card={"code": u32(p, 1), "info": info(u32(p, 5))},
                 desc=u32(p, 9))
    elif t == 13:
        d.update(player=p[0], desc=u32(p, 1))
    elif t == 14:
        n = p[1]
        d.update(player=p[0], options=[u32(p, 2 + 4 * i) for i in range(n)])
    elif t in (15, 20):
        n = p[4]
        d.update(player=p[0], cancelable=bool(p[1]), min=p[2], max=p[3])
        if t == 15:
            d["cards"] = [_entry_loc8(p, 5 + 8 * i) for i in range(n)]
        else:
            d["cards"] = [{"code": u32(p, 5 + 8 * i), "player": p[5 + 8 * i + 4],
                           "location": p[5 + 8 * i + 5], "sequence": p[5 + 8 * i + 6],
                           "release_param": p[5 + 8 * i + 7]} for i in range(n)]
    elif t == 16:
        n = p[1]
        d.update(player=p[0], count=n, spe_count=p[2], forced=False,
                 hint_timing=[u32(p, 3), u32(p, 7)] if len(p) >= 11 else [])
        d["chains"] = [{
            "edesc": p[11 + 14 * i],
            "flag": p[12 + 14 * i],
            "code": u32(p, 13 + 14 * i),
            "info": info(u32(p, 17 + 14 * i)),
            "desc": u32(p, 21 + 14 * i),
        } for i in range(n) if len(p) >= 11 + 14 * (i + 1)]
    elif t in (18, 24):
        d.update(player=p[0], count=p[1], flag=u32(p, 2))
    elif t == 19:
        d.update(player=p[0], code=u32(p, 1), positions=p[5])
    elif t == 23:
        d["mode"] = p[0]
        d["max_mode"] = p[0] == 0
        d["player"] = p[1]
        d["acc"] = u32(p, 2)
        d["min"], d["max"] = p[6], p[7]
        o = 8
        n = p[o]
        o += 1
        d["must"] = [_entry_sum(p, o + 11 * i) for i in range(n)]
        o += 11 * n
        n = p[o]
        o += 1
        d["cards"] = [_entry_sum(p, o + 11 * i) for i in range(n)]
    elif t == 25:
        n = p[1]
        d["player"] = p[0]
        d["cards"] = [_entry7(p, 2 + 7 * i) for i in range(n)]
    elif t == 26:
        n = p[5]
        o = 6
        d.update(player=p[0], finishable=bool(p[1]), cancelable=bool(p[2]),
                 min=p[3], max=p[4])
        d["select"] = [_entry_loc8(p, o + 8 * i) for i in range(n)]
        o += 8 * n
        n = p[o]
        o += 1
        d["unselect"] = [_entry_loc8(p, o + 8 * i) for i in range(n)]
    elif t in (140, 141):
        d.update(player=p[0], count=p[1], available=u32(p, 2))
    elif t in (142, 143, 144):
        n = p[1]
        d.update(player=p[0], options=[u32(p, 2 + 4 * i) for i in range(n)])
    elif t == 132:
        d["player"] = p[0]
    else:
        raise ValueError(f"not a handled prompt type: {t}")
    return d
