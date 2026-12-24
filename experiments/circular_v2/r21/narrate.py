"""Human-readable Chinese narration of verified engine routes."""
from ..r16 import decks
from ..r17.backend import shared_corpus_instance
from ..r18 import routes_text as RT
from ..r19 import tactic_trace as TT

LOC_ZH = {2: "手卡", 4: "场上", 8: "魔法陷阱区", 16: "墓地", 32: "除外",
          64: "额外卡组", 128: "卡组"}
HIGH = {"activate", "chain", "spsummon", "summon", "sset", "mset", "attack",
        "direct", "to_bp", "to_m2", "to_ep"}
LOW = {"select", "select_sum", "unselect_pick", "finish", "place",
       "position", "reposition", "option", "yes", "no"}
PROMPT_MAIN = {"SELECT_IDLECMD", "SELECT_BATTLECMD", "SELECT_CHAIN"}


def _card_zh(code):
    nm = decks.card_name(int(code))
    return f"{nm}({int(code)})" if nm else str(int(code))


def _loc(code):
    try:
        return LOC_ZH.get(int(code), str(code))
    except Exception:
        return str(code)


def decode_label_zh(label):
    if not label:
        return ""
    parts = label.split(":")
    pref = parts[0]
    try:
        if pref == "activate" and len(parts) >= 2 and parts[1].startswith("c"):
            loc = parts[2] if len(parts) > 2 else None
            return f"发动效果：{_card_zh(int(parts[1][1:]))}" + (
                f"（{_loc(loc)}）" if loc else "")
        if pref == "chain" and len(parts) >= 3 and parts[2].startswith("c"):
            nums = [x for x in parts[3:] if x.isdigit()]
            loc = nums[-2] if len(nums) >= 2 else None
            return f"连锁发动：{_card_zh(int(parts[2][1:]))}" + (
                f"（{_loc(loc)}）" if loc else "")
        if pref in ("spsummon", "summon", "mset", "sset", "position",
                    "reposition") and len(parts) >= 2 and \
                parts[1].startswith("c"):
            loc = parts[2] if len(parts) > 2 else None
            verb = RT.PREFIX_ZH.get(pref, pref)
            extra = f"（从{_loc(loc)}）" if loc and pref in (
                "spsummon", "summon") else ""
            return f"{verb}：{_card_zh(int(parts[1][1:]))}{extra}"
        if pref == "place" and len(parts) > 1:
            nums = [int(x) for x in parts[1].split("/") if x.isdigit()]
            if len(nums) >= 3:
                return f"放置到 玩家{nums[0]} {_loc(nums[1])} 序列{nums[2]}"
            return "放置卡片"
        if pref in ("select", "select_sum", "unselect_pick") and \
                len(parts) >= 2:
            tok = parts[1]
            if tok.startswith("c"):
                if "@" in tok:
                    code, cell = tok[1:].split("@", 1)
                    seq = None
                    rest = parts[2:]
                    if ":" in cell:
                        pieces = cell.split(":")
                        cell = pieces[0]
                        seq = pieces[1] if len(pieces) > 1 else None
                    elif rest and rest[0].isdigit():
                        seq = rest[1] if len(rest) > 1 else None
                    extra = f"（{_loc(cell)}" + (f"序列{seq}" if seq else "") + "）"
                    return f"{RT.PREFIX_ZH.get(pref, pref)}：{_card_zh(int(code))}{extra}"
                return f"{RT.PREFIX_ZH.get(pref, pref)}：{_card_zh(int(tok[1:]))}"
        if pref == "position":
            return "变更表示形式"
        if pref in ("attack", "direct"):
            return RT.PREFIX_ZH.get(pref, pref) + "：" + ":".join(
                _card_zh(int(x[1:])) for x in parts[1:]
                if x.startswith("c") and x[1:].isdigit())
    except Exception:
        pass
    return RT.PREFIX_ZH.get(pref, pref)


def _short_detail(st):
    """Compact detail text for low-level prompts."""
    lab = st.get("label") or ""
    pref = lab.split(":")[0]
    pt = st.get("pt") or ""
    if pref in ("select", "select_sum", "unselect_pick"):
        codes = [int(c.get("code", 0)) for c in (st.get("chosen_cards") or [])
                 if c.get("code")]
        base = decode_label_zh(lab)
        if codes and base.count("(") == 0:
            base += " → " + "、".join(_card_zh(c) for c in codes[:4])
        return base
    if pref in ("place", "position", "reposition"):
        if pref == "position":
            return "切换表示形式"
        return decode_label_zh(lab)
    if pref in ("yes", "no"):
        codes = [int(c.get("code", 0)) for c in (st.get("chosen_cards") or [])
                 if c.get("code")]
        return ("确认发动" if pref == "yes" else "不发动") + (
            "：" + _card_zh(codes[0]) if codes else "")
    if pref == "finish":
        return "完成选择"
    if pref == "option":
        return "选择效果选项"
    return decode_label_zh(lab)


def narrate_route(spec, route, viewer=1, corpus=None, max_lines=400):
    """Replay a route with the real engine and render grouped Chinese steps."""
    corpus = corpus or shared_corpus_instance()
    tr = TT.trace_route(spec, route, viewer=viewer, corpus=corpus)
    if not tr.get("ok"):
        return {"ok": False, "error": tr.get("error"), "lines": [],
                "events": [], "n_steps": 0}
    blocks, events_note = [], []
    cur = None

    def add_block(text, detail=None):
        nonlocal cur
        cur = {"main": text, "details": []}
        blocks.append(cur)
        if detail:
            cur["details"].append(detail)

    for st in tr.get("steps") or []:
        if len(blocks) >= max_lines:
            break
        lab = st.get("label") or ""
        pref = lab.split(":")[0]
        if pref in ("no_chain", "none", "cancel"):
            continue
        who_viewer = st.get("player") == viewer
        if pref in HIGH:
            if not who_viewer and pref not in ("activate", "chain",
                                               "spsummon", "summon"):
                continue
            pt = "连锁" if pref == "chain" else RT.PROMPT_ZH.get(
                st.get("pt", ""), st.get("pt", ""))
            text = f"[{'我方' if who_viewer else '对方'}·{pt}] " + \
                decode_label_zh(lab)
            add_block(text)
        elif pref in LOW and who_viewer:
            d = _short_detail(st)
            if pref in ("place", "position", "reposition", "yes", "no"):
                if cur is not None:
                    # avoid duplicate consecutive same detail
                    if not cur["details"] or cur["details"][-1] != d:
                        cur["details"].append(d)
                else:
                    add_block(RT.PROMPT_ZH.get(st.get("pt", ""), ""), d)
            else:
                if cur is not None and len(cur["details"]) < 8:
                    if not cur["details"] or cur["details"][-1] != d:
                        cur["details"].append(d)
                else:
                    add_block(RT.PROMPT_ZH.get(st.get("pt", ""), ""), d)
        for ev in st.get("events") or []:
            k = ev.get("kind")
            if k == "damage":
                amt = int(ev.get("amount") or 0)
                tgt = "对方" if ev.get("player") != viewer else "我方"
                events_note.append(f"造成伤害 {amt}（{tgt}）")
                if cur is not None:
                    cur["details"].append(f"{tgt}受到{amt}点伤害")
            elif k == "win":
                if cur is not None:
                    cur["details"].append("决斗胜利")
    lines = []
    for b in blocks:
        s = b["main"]
        if b["details"]:
            s += "；" + "；".join(b["details"])
        lines.append(s)
    return {"ok": True, "lines": lines, "events": events_note,
            "n_steps": len(tr.get("steps") or [])}


def format_lines(lines):
    return "\n".join(f"{i + 1}. {l}" for i, l in enumerate(lines))
