# -*- coding: utf-8 -*-
"""wire.map — V2 函数体 → 五类动作原子记录：LP_RECOVER / DESTROY / SEARCH /
DRAW / LP_DAMAGE。

- Duel 调用恒为 Call(Field(Name "Duel", 方法), 实参)；span 取自外围步骤，
  步骤表达式全遍历（walk.visit：实参列表/分支与循环条件不漏检）；
- LP_RECOVER ← Duel.Recover(玩家, 数量, reason)，数量仅字面量时记录；
- DESTROY ← Duel.Destroy(组, reason)，目标表达式保真，数量不可知记 None；
- SEARCH ← SendtoHand 组实参的**赋值时点冻结来源**（provenance：名字别名
  立即解引用，后续重绑定不影响先前调用与别名）：LOCATION_DECK 选卡→确认；
  显式其他 LOCATION_*→可证明非检索无记录；来源非选卡/未知→unresolved 留
  via；分支写入按 walk 合并规则回流（字面量真生效，开放条件降 UNKNOWN）；
  同源=同一来源节点——来源节点经本卡级驻留（跨函数共享），LOCATION_*
  集合相同即共享对象，节点本身只用于读 LOCATION_*（键的"是否选卡"分量
  系前向防御恒 True；将来来源要读节点自身信息须收到函数级）；
- 不携带 base_value/权重；局限：绑定表不区分遮蔽，跨函数视为未解析。
"""
from . import walk
from .walk import UNKNOWN

WIRED_TYPES = ("LP_RECOVER", "DESTROY", "SEARCH", "DRAW", "LP_DAMAGE")
# ⑤wire-report 文本对齐仍限前三类探针；DRAW/LP_DAMAGE 目前仅导出层消费


def _walk_calls(expr, out, span):
    """收集 expr 树内全部 Duel.X 调用为 (方法名, 节点, 外围步骤 span)。"""
    if isinstance(expr, list):
        for v in expr:
            _walk_calls(v, out, span)
        return
    if not isinstance(expr, dict):
        return
    if (expr.get("node") == "Call"
            and (expr.get("callee") or {}).get("node") == "Field"
            and (expr["callee"].get("obj") or {}).get("id") == "Duel"):
        out.append((expr["callee"].get("name"), expr, span))
    for v in expr.values():
        _walk_calls(v, out, span)


def _find_callee(expr, name):
    found = []
    _walk_calls(expr, found, None)
    return next((_e for n, _e, _s in found if n == name), None)


def _has_const(expr, const):
    return const in _const_names(expr)


def _const_names(expr):
    out = []

    def walk_(x):
        if isinstance(x, dict):
            if x.get("node") == "ConstRef":
                out.append(x.get("name"))
            for v in x.values():
                walk_(v)
        elif isinstance(x, list):
            for v in x:
                walk_(v)

    walk_(expr)
    return out


def _lit(args, i):
    if len(args) > i and args[i].get("node") == "Lit":
        return args[i].get("value")
    return None


def _literal_nonpositive(args, i=1):
    """字面量张数/数值≤0：可证明无抽卡/无伤害（mapper 与分类镜像同一判据）。"""
    value = _lit(args, i)
    return isinstance(value, (int, float)) and value <= 0


def _src(e):
    if not isinstance(e, dict):
        return None
    if e["node"] == "Name":
        return e["id"]
    if e["node"] == "Lit":
        return repr(e.get("value"))
    if e["node"] == "ConstRef":
        return e["name"]
    return f"<{e['node']}>"


def _provenance(value, bindings):
    """赋值时点的来源：名字别名立即解引用（限深），非名字表达式取树内的
    SelectMatchingCard 节点；都不成立 → UNKNOWN。"""
    seen = 0
    while isinstance(value, dict) and value.get("node") == "Name":
        if seen >= 8:
            return UNKNOWN
        nxt = bindings.get(value.get("id"), UNKNOWN)
        if nxt is UNKNOWN:
            return UNKNOWN
        value, seen = nxt, seen + 1
    if isinstance(value, dict):
        return _find_callee(value, "SelectMatchingCard") or UNKNOWN
    return UNKNOWN


def _search_record(send, span, bindings, records, ctx):
    arg0 = (send.get("args") or [{}])[0]
    via = _src(arg0)
    cid, path, fname = ctx
    base = {"card_id": cid, "path": path, "function": fname, "span": span,
            "atom_type": "SEARCH", "sub_type": "", "quantity": None,
            "via": via}
    prov = bindings.get(arg0.get("id"), UNKNOWN) \
        if arg0.get("node") == "Name" else UNKNOWN
    if prov is not UNKNOWN and isinstance(prov, dict):
        if _has_const(prov, "LOCATION_DECK"):
            records.append({**base, "source_locations": ["DECK"],
                            "linkage": "confirmed"})
            return
        if _explicit_nondeck(prov):
            return  # 可证明非 DECK 选卡：不是检索
    records.append({**base, "source_locations": [], "linkage": "unresolved"})


def _explicit_nondeck(sel):
    """选卡调用的区域实参全为显式非 DECK 的 LOCATION_* → 可证明非检索。"""
    consts = [c for c in _const_names(sel) if c.startswith("LOCATION_")]
    return bool(consts) and "LOCATION_DECK" not in consts


def _scan(expr, span, bindings, records, ctx):
    found = []
    _walk_calls(expr, found, span)
    cid, path, fname = ctx
    for name, node, sp in found:
        args = node.get("args") or []
        if name == "Recover":
            records.append({
                "card_id": cid, "path": path, "function": fname,
                "span": sp, "atom_type": "LP_RECOVER",
                "amount": _lit(args, 1), "quantity": None,
                "player_arg": _src(args[0] if args else None)})
        elif name == "Destroy":
            records.append({
                "card_id": cid, "path": path, "function": fname,
                "span": sp, "atom_type": "DESTROY",
                "target": _src(args[0] if args else None), "quantity": None})
        elif name == "SendtoHand":
            _search_record(node, sp, bindings, records, ctx)
        elif name in ("Draw", "Damage"):
            # DRAW/LP_DAMAGE 候选：player/张数(数值)/reason 三参数双轨保留——
            # 摘要（_src）+ 参数级表达式指针（expr_args：导出层结合 site 展开为
            # <site>/args/<i>，可解析回原 AST 子树）；字面量可解析、动态记 None。
            # 不默认 DRAW_PURE/对方伤害——文本侧细分需后继行为与语境，本层不证。
            if _literal_nonpositive(args):
                continue  # 字面量张数/数值≤0：可证明无抽卡/无伤害，规则排除
            records.append({
                "card_id": cid, "path": path, "function": fname,
                "span": sp, "atom_type": "DRAW" if name == "Draw"
                else "LP_DAMAGE", "sub_type": "", "quantity": None,
                "player_arg": _src(args[0] if args else None),
                "amount": _lit(args, 1),
                "amount_src": _src(args[1] if len(args) > 1 else None),
                "reason": _src(args[2] if len(args) > 2 else None),
                # 缺参参数位记 None（不生成悬空 Pointer），字段本身恒在
                "expr_args": {field: (idx if len(args) > idx else None)
                              for field, idx in
                              (("player_expr", 0), ("amount_expr", 1),
                               ("reason_expr", 2))}})


def _prov_key(sel):
    """来源键：LOCATION_* 集合是今日实际判据；"是否选卡"系前向防御
    （provenance 现只产选卡节点，该分量恒 True）——语义同源与节点身份解耦。"""
    return (tuple(sorted(c for c in _const_names(sel)
                         if c.startswith("LOCATION_"))),
            bool(_find_callee(sel, "SelectMatchingCard")))


def map_script(script):
    """一张 CardScript 的函数体 → 接线记录列表（不携带评分参数）。"""
    records = []
    path = (script.get("source") or {}).get("path", "")
    interned = {}  # 来源键 → 驻留节点：walk 同对象=同源，语义同源须先驻留

    def _prov(value, bindings):
        p = _provenance(value, bindings)
        if not isinstance(p, dict):
            return p
        return interned.setdefault(_prov_key(p), p)

    for fname, fndef in (script.get("functions") or {}).items():
        ctx = (script.get("card_id"), path, fname)
        walk.visit(fndef.get("body"), {},
                   lambda e, sp, b: _scan(e, sp, b, records, ctx),
                   _prov)
    return records
