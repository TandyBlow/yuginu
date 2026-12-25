"""Card rationale text helpers for R25.6 explanations."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r253 import tactic as T

KEYS = ("target", "theme", "startup", "handtrap", "robust", "routes",
        "caps", "extra_used", "any")


def _sig(cid, tactics):
    return tuple(bool(T.slot_matches(s, cid))
                 for t in tactics for z in ("H", "D", "E")
                 for s in t.get(z) or ())


def _delta(a, b):
    return {k: round(b.get(k, 0.0) - a.get(k, 0.0), 4) for k in KEYS
            if abs(b.get(k, 0.0) - a.get(k, 0.0)) > 1e-9}


def _delta_zh(d):
    if not d:
        return "无变化"
    return "，".join("%s%+.4f" % (k, v) for k, v in d.items())


def _purpose(cid, roles, sem, theme_codes):
    fl = sem.get(cid) or {}
    startup_roles = [r for r in roles if r["startup"] and r["zone"] == "H"
                     and r["k"] == "named"]
    deck_roles = [r for r in roles if r["zone"] == "D"]
    cost_roles = [r for r in roles if r.get("role") in
                  ("generic_cost", "generic_deck_cost")]
    parts = []
    if startup_roles:
        parts.append("启动组件（作为有名称的起手牌参与 %d 条已验证启动路线）"
                     % len(startup_roles))
    elif any(r["startup"] and r["zone"] == "H" for r in roles):
        parts.append("泛用启动素材（可由满足筛选条件的任意卡承担）")
    if deck_roles:
        parts.append("卡组资源/目标（参与 %d 条路线的卡组需求）" % len(deck_roles))
    if cost_roles:
        parts.append("可作为通用代价（丢弃/送墓）支付")
    if fl.get("hand_trap"):
        parts.append("手牌干扰（按对方动作发动，不计入先手展开）")
    if not parts:
        if fl.get("brick"):
            parts.append("未发现已验证战术使用，且语义模型判定为无动作/不可通召的废件，仅用于凑满40张")
        elif not fl.get("has_actions"):
            parts.append("当前已验证战术库未使用此卡，语义模型也未识别到动作；仅作为卡位填充")
        else:
            parts.append("语义模型识别到动作 %s，但当前已验证战术库无战术使用此卡；可能作用未被求解器覆盖"
                         % ",".join(fl.get("move_ops") or []))
    if theme_codes and set(C.setcodes(cid)) & set(theme_codes):
        parts.append("与本家/主题同 setcode")
    return "；".join(parts)


