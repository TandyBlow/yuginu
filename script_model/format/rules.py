# -*- coding: utf-8 -*-
"""rules — check 的树遍历与引用解析（⑥⑦⑧⑨⑩ 道检查的实现）。

遍历纪律（二轮评审修正）：
- functions 之外的树（effects/shared_slots/top_body…）走一次 top 域，functions
  各走一次函数域——**每个节点恰好遍历一次**（原实现把 functions 遍历两遍，
  顶域多算出 top@行号 的假引用键）；
- unexplained/SharedSlot 等登记先于 FuncLit 特例，匿名函数节点的标记不漏；
- 语句行登记只认 STEP 组节点（排除容器 Block）——函数声明行不是步骤，
  `<函数>@<声明行>` 不再被当成步骤引用接受；#n 的序号上界=**已登记语句数**
  （带 span 的语句；三审裁决：手写样例允许分支体内语句省略 span，③转换器
  生成时全部语句带 span）；
- UNEXPLAINED 的引用键锚定 span：**无 span 的节点不可携带 UNEXPLAINED**
  （三审修正：`<函数>@None` 无定位意义，登记即 FAIL；EffectRecord/SharedSlot
  以 node_id/slot/<名> 定位，不在此限）；
- 步骤引用支持 `#n` 同行序号（spec §2：同行多语句 `#2` 起递增），n 必须落在
  该行语句数内；
- view↔handlers 一致性仅在 view 存在时双向校验（四阶段视图只适用发动型，
  持续型/被动型设 Condition 不该被要求四槽位）；
- LabelAction 按 target 做 one-of：self ⇒ value 必填且 obj_ref 缺席；
  label_object ⇒ obj_ref 必填且 value 缺席；
- Call 的 callee 非 Name/Field（间接调用）时必须 rt_det——目标绑定属运行时。
"""
import re

from .base import STEP

_STEP_REF = re.compile(r"^(.+)@(\d+)(?:#(\d+))?$")
_VIEW_ROLES = (("activation_check", "condition"), ("cost", "cost"),
               ("targets", "target"), ("resolution", "operation"))


def _refkey(d, scope):
    """可携带 unexplained 的节点的引用键（无 span 的普通节点返回 None=非法）。"""
    if d.get("node") == "EffectRecord":
        return d.get("node_id")
    if d.get("node") == "SharedSlot":
        return f"slot/{d.get('name')}"
    sp = d.get("span")
    return f"{scope}@{sp}" if isinstance(sp, int) and sp >= 1 else None


def _static_path(d):
    """静态调用路径：Name，或 Field 且 obj 递归静态（`a.b.c` / `tc.mat_filter`）；
    `g().x` 这类动态接收者不计——目标绑定属运行时，必须 rt_det（四审 P1）。"""
    if not isinstance(d, dict):
        return False
    k = d.get("node")
    if k == "Name":
        return True
    if k == "Field":
        return _static_path(d.get("obj"))
    if k == "Paren":  # (f)(x) 是静态调用——括号只做单值调整，不改变绑定
        return _static_path(d.get("expr"))
    return False


def _walk(d, scope, label_scope, chk):
    if isinstance(d, list):
        for x in d:
            _walk(x, scope, label_scope, chk)
        return
    if not isinstance(d, dict):
        return
    kind = d.get("node")
    sp = d.get("span")
    if kind in STEP and kind != "Block":
        if isinstance(sp, int):
            counts = chk.setdefault("step_counts", {}).setdefault(scope, {})
            counts[sp] = counts.get(sp, 0) + 1
    if isinstance(d.get("unexplained"), dict):
        key = _refkey(d, scope)
        if key is None:
            chk.setdefault("unexp_nospan", []).append(f"{scope}/{kind}")
        else:
            chk.setdefault("unexp", set()).add(key)
    if kind == "SharedSlot" and isinstance(d.get("unresolved_writer"), dict):
        chk.setdefault("unexp", set()).add(f"slot/{d.get('name')}")
    if kind == "LabelAction":
        t, v, o = d.get("target"), d.get("value"), d.get("obj_ref")
        if t == "self" and (v is None or o is not None):
            chk.setdefault("label_bad", []).append(f"{scope}@{sp}(self)")
        if t == "label_object" and (o is None or v is not None):
            chk.setdefault("label_bad", []).append(f"{scope}@{sp}(label_object)")
    if kind == "Call":
        if not _static_path(d.get("callee")) and d.get("rt_det") is not True:
            chk.setdefault("rt_det_missing", []).append(f"{scope}@{sp}")
    if kind == "EffectRecord":
        chk.setdefault("eff_ids", []).append(d.get("node_id"))
        hs = d.get("handlers")
        hs = hs if isinstance(hs, dict) else {}
        chk.setdefault("fn_refs", []).append((d.get("node_id"), list(hs.values())))
        view = d.get("view")
        if isinstance(view, dict):
            chk.setdefault("views", []).append(
                (d.get("node_id"), hs,
                 {k: view.get(k) for k, _ in _VIEW_ROLES}))
        for r in d.get("labels") or []:
            for c in (r.get("obj_ref") or {}).get("assoc_checks") or []:
                chk.setdefault("againsts", []).append(c.get("against"))
        if isinstance(d.get("label_object"), dict):
            for c in d["label_object"].get("assoc_checks") or []:
                chk.setdefault("againsts", []).append(c.get("against"))
    if kind == "AssocCheck" and d.get("against"):
        chk.setdefault("againsts", []).append(d.get("against"))
    for key in ("writers", "readers", "written_by", "read_by"):
        for r in d.get(key) or []:
            chk.setdefault("step_refs", []).append(r)
    if kind == "GotoStep":
        chk.setdefault("gotos", []).append((d.get("label"), label_scope))
    elif kind == "LabelStep":
        chk.setdefault("labels", {}).setdefault(label_scope, set()).add(
            d.get("label"))
    elif kind == "FuncLit":
        _walk(d.get("body"), scope, f"{scope}:lit@{id(d)}", chk)
        return
    for v in d.values():
        if isinstance(v, (dict, list)):
            _walk(v, scope, label_scope, chk)


def _check_refs(raw, chk):
    """每节点恰遍历一次：top 域走 functions 之外的部分，函数域各走各的。"""
    top = {k: v for k, v in raw.items() if k != "functions"}
    _walk(top, "top", "top", chk)
    fns = raw.get("functions")
    if isinstance(fns, dict):
        for fn, fd in fns.items():
            if isinstance(fd, dict):
                _walk(fd, fn, fn, chk)


def _resolve(chk, raw, errs, name):
    fns_raw = raw.get("functions")
    fns = set(fns_raw) if isinstance(fns_raw, dict) else set()
    step_counts = chk.get("step_counts", {})
    for lbl, lscope in chk.get("gotos", []):
        if lbl not in chk.get("labels", {}).get(lscope, set()):
            errs.append(f"{name}: goto {lbl!r} 无同作用域 Label 落点")
    ids = chk.get("eff_ids", [])
    if len(ids) != len(set(ids)):
        errs.append(f"{name}: effect node_id 重复")
    for eid, refs in chk.get("fn_refs", []):
        for r in refs:
            key = r[3:] if isinstance(r, str) and r.startswith("fn/") else r
            if key not in fns:
                errs.append(f"{name}: 效果 {eid} 引用不存在的函数 {r!r}")
    for eid, hs, view in chk.get("views", []):
        for vk, role in _VIEW_ROLES:
            if view.get(vk) and view[vk] != hs.get(role):
                errs.append(f"{name}: 效果 {eid} view.{vk}={view[vk]!r} "
                            f"与 handlers.{role}={hs.get(role)!r} 不一致")
            if hs.get(role) and view.get(vk) != hs[role]:
                errs.append(f"{name}: 效果 {eid} handlers.{role} 无对应 view.{vk}")
    for r in chk.get("step_refs", []):
        if r.startswith("ext:"):
            continue
        m = _STEP_REF.match(r or "")
        cnt = 0
        if m:
            fn, line, seq = m.group(1), int(m.group(2)), m.group(3)
            cnt = step_counts.get(fn, {}).get(line, 0)
            if cnt and seq and not (2 <= int(seq) <= cnt):
                errs.append(f"{name}: 步骤引用 {r!r} 的同行序号超界"
                            f"（该行 {cnt} 条语句）")
                cnt = 0
        if not m or not cnt:
            errs.append(f"{name}: 步骤引用 {r!r} 无法解析（须为已登记语句的"
                        f" <函数>@<行号>[#n]）")
    fkeys = fns | {f"fn/{f}" for f in fns} | set(ids)
    for a in chk.get("againsts", []):
        if a and a not in fkeys:
            errs.append(f"{name}: AssocCheck.against {a!r} 无法解析")
    unexp = chk.get("unexp", set())
    listed = set(raw.get("unexplained_ids") or [])
    if unexp != listed:
        errs.append(f"{name}: UNEXPLAINED 引用键不一致："
                    f"节点 {sorted(unexp)} vs 汇总 {sorted(listed)}")
    if bool(unexp) != (raw.get("status") == "partial"):
        errs.append(f"{name}: UNEXPLAINED({len(unexp)}) 与 status 不一致")
    for k in chk.get("unexp_nospan", []):
        errs.append(f"{name}: 节点 {k} 无 span 不可携带 UNEXPLAINED"
                    "（引用键须可定位）")
    for k in chk.get("label_bad", []):
        errs.append(f"{name}: LabelAction {k} 与 target 不匹配"
                    "（self⇒value；label_object⇒obj_ref）")
    for k in chk.get("rt_det_missing", []):
        errs.append(f"{name}: 间接调用 {k} 的 callee 非静态名，必须 rt_det")
