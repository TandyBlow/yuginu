"""Chinese human-readable rendering for R7 route replay."""
from .core import card_name


def _fmt_cards(snap, zone, with_pos=False, with_level=False):
    out = []
    for x in (snap or {}).get("self", {}).get(zone, []):
        parts = [str(x["sequence"]), f"c{x['code']}"]
        if with_level and x.get("level") is not None:
            parts.append(f"Lv{x['level']}")
        if with_pos:
            parts.append(f"pos{x.get('position')}")
        out.append("/".join(parts))
    return ",".join(out) or "-"


def _snap_line(snap):
    if not snap:
        return "(无)"
    return (f"场上[{_fmt_cards(snap, 'mzone', True, True)}] "
            f"魔陷[{_fmt_cards(snap, 'szone', True)}] "
            f"手牌[{_fmt_cards(snap, 'hand')}] "
            f"墓地[{_fmt_cards(snap, 'grave')}] "
            f"通召[{snap.get('normal_summon_activity')}]")


def _diff_line(before, after):
    if not before or not after:
        return ""
    out = []
    for label, key in (("场上", "mzone"), ("魔陷", "szone"), ("手牌", "hand"),
                       ("墓地", "grave"), ("除外", "removed")):
        a = _fmt_cards(before, key, key in ("mzone", "szone"),
                       key == "mzone")
        b = _fmt_cards(after, key, key in ("mzone", "szone"),
                       key == "mzone")
        if a != b:
            out.append(f"{label}: {a} → {b}")
    if before.get("normal_summon_activity") != after.get("normal_summon_activity"):
        out.append(f"通召: {before.get('normal_summon_activity')} → "
                   f"{after.get('normal_summon_activity')}")
    return "；".join(out)


def _effect_identity(label, cards):
    parts = (label or "").split(":")
    for p in parts:
        if p.startswith("c") and p[1:].isdigit():
            code = int(p[1:])
            return f"卡={code} {card_name(cards, code)}"
    for p in parts:
        if p.startswith("d") and p[1:].isdigit():
            desc = int(p[1:])
            code = desc >> 4
            idx = desc & 15
            return f"效果={code} {card_name(cards, code)} desc_idx={idx}"
    return ""


def _events_summary(events):
    out = []
    for e in events or []:
        k = e.get("kind")
        if k == "chain_activate":
            out.append(f"发动 c{e.get('code')}")
        elif k == "move":
            out.append(f"移动 c{e.get('code')} {e.get('from')}→{e.get('to')}")
        elif k in ("summoning", "spsummoning"):
            out.append(f"召唤 c{e.get('code')}")
        elif k == "chain_end":
            out.append("连锁结束")
        elif k == "chain_negated":
            out.append("发动无效")
        elif k == "chain_disabled":
            out.append("效果无效")
    return "；".join(out[:8])


def render_chinese_replay(out, cards):
    lines = []
    lines.append("# 小红单卡完整中文回放（R7 语义回放器）")
    lines.append("")
    lines.append(f"- 牌组：`{out['deck']}`，种子：{out.get('seed')}，"
                 f"脚本源：{out.get('script_source')}")
    lines.append(f"- 玩家路线来源：{out.get('source_replay')}")
    lines.append(f"- 语义步骤：{out.get('steps_completed')}/{out.get('steps_total')}，"
                 f"引擎提示记录：{out.get('prompt_records')}，"
                 f"耗时：{out.get('elapsed_sec')}s")
    lines.append(f"- 真实引擎合法性：{'通过' if out.get('legal') else '失败'}")
    if out.get("failures"):
        lines.append(f"- 首个失败：{out['failures'][0]}")
    lines.append("")
    lines.append("## 一、语义步骤总览")
    lines.append("")
    lines.append("| 步 | 语义操作 | 参数 | 执行结果 | 结束盘面 |")
    lines.append("|---:|---|---|---|---|")
    for sr in out.get("step_records", []):
        meta = sr.get("meta") or {}
        args = {k: v for k, v in meta.items() if k != "kind"}
        lines.append(
            f"| {sr['step']} | {sr['op'][0]} | {meta} | "
            f"{'通过' if sr.get('ok') else '失败'} | {_snap_line(sr.get('after'))} |")
    lines.append("")
    lines.append("## 二、逐步引擎提示与响应")
    lines.append("")
    for rec in out.get("records", []):
        labels = [c["label"] for c in rec.get("choices", [])]
        chosen = rec.get("chosen") or {}
        label = chosen.get("label", "")
        lines.append(
            f"### [{rec['step']}] 语义步 {rec.get('semantic_step')} "
            f"({rec.get('semantic_kind')}) — `{rec['prompt']}` "
            f"玩家={rec.get('player')}")
        lines.append(f"- 合法选项({len(labels)})：`{labels}`")
        lines.append(f"- 实际选项：`{label}` {_effect_identity(label, cards)}")
        lines.append(f"- 备注：{rec.get('note')}")
        diff = _diff_line(rec.get("before"), rec.get("after"))
        if diff:
            lines.append(f"- 盘面变化：{diff}")
        lines.append(f"- 当前盘面：{_snap_line(rec.get('after'))}")
        evs = _events_summary(rec.get("events"))
        if evs:
            lines.append(f"- 引擎事件：{evs}")
        lines.append(f"- 原始响应：kind={chosen.get('kind')} value={chosen.get('value')}，"
                     f"前缀长度={rec.get('prefix_len')}，"
                     f"prompt_hash={rec.get('prompt_hash')}")
        lines.append("")
    lines.append("## 三、检查项与终场")
    lines.append("")
    lines.append(f"- 终场盘面：{_snap_line(out.get('final'))}")
    lines.append(f"- 期望：{out.get('expected')}")
    for k, v in (out.get("checks") or {}).items():
        lines.append(f"- 检查 `{k}`：{v}")
    lines.append(f"- 引擎错误：{out.get('core_errors')}")
    return "\n".join(lines) + "\n"
