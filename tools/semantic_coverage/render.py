# -*- coding: utf-8 -*-
"""render — 原子→中文渲染器。

原则（对应"还原无语义差别"标准）：
- 只渲染原子/payload 真实承载的语义，绝不回抄原文（回抄会让缺口隐形）。
- 没有模板的类型原样输出类型名（"裸奔"）——裸奔即渲染器缺口清单，不是错误。
- 三条历史坑已固化：
  1. 文本入库前必须 sanitize()（换行符会锯断 TSV 行，曾污染 1/3 卡的评分）；
  2. 元数据原子按 payload 渲染成注记（（1回合1次）/（涉及：「X」）/（发动条件：…））；
  3. COSTS 的 payload 里是 cost 类型名，单独走 COST 表渲染成（代价：…）。
"""
import re

from .vocab import (R, COST, TRIG, SKIP, _VALUE, _CONSTRAINT_CN, _SCOPE_SUFFIX)

THIN_RE = re.compile(r'^(?:（[^）]*）[,，]?){1,3}$')  # 纯括号注记组（无动作内容）


def sanitize(s: str) -> str:
    """单字段入 TSV/分片前必须过这里：控制符会锯断行或打碎分片。"""
    for ch in ('\x01', '\x02', '\t', '\r', '\n'):
        s = s.replace(ch, ' ')
    return s


def scopes_of(atom) -> str:
    """scope 组 → '宝玉兽怪兽、怪兽' 形式的中文（scope_type 决定后缀）。"""
    try:
        vals = []
        for sg in (atom.scopes_groups or []):
            parts = []
            for s in sg:
                v = _VALUE.get(str(s.value), str(s.value))
                st = getattr(s.scope_type, 'name', str(s.scope_type))
                if not v or v in ('NONE', 'NONE_TYPE'):
                    continue
                parts.append(v + _SCOPE_SUFFIX.get(st, ''))
            if parts:
                vals.append('、'.join(parts))
        return '、'.join(vals[:3])
    except Exception:
        return ''


def trig_note(a) -> str:
    """触发原子的约束注记（payload 真实承载）。"""
    pl = a.declaration_payload
    tc = getattr(pl, 'trigger_constraint', None) if pl is not None else None
    if tc is not None:
        n = getattr(tc, 'constraint_type', '') or getattr(tc, 'name', '')
        if n:
            return f'（发动条件：{_CONSTRAINT_CN.get(n, n)}）'
    return ''


def render_meta(a):
    """元数据原子 → 括号注记。返回 '' 表示无注记。"""
    t = a.type
    pl = a.declaration_payload
    if t == 'FREQUENCY_RESTRICTION' and pl is not None:
        n = getattr(pl, 'name', str(pl))
        if 'ONE_TIME' in n or 'ONCE' in n:
            return '（1回合1次）'
        if 'CHOOSE_ONE' in n:
            return '（1回合选1次）'
        if 'TWICE' in n:
            return '（1回合2次）'
        return ''
    if t == 'FROM_HAND_ACTIVATION':
        return '（可从手卡发动）'
    if t == 'TARGETS_OPPONENT':
        return '（对象：对方的卡）'
    if t == 'GY_INVOLVED':
        return '（涉及墓地）'
    if t == 'GY_CONTENT_MENTION':
        return '（墓地有卡才可发动）'
    if t == 'MENTIONS_CARD_NAME' and isinstance(pl, dict):
        names = (pl.get('cond_or_effect') or [])[:4]
        if names:
            return '（涉及：' + '、'.join(f'「{n}」' for n in names) + '）'
        return ''
    if t == 'USE_RESTRICTION':
        txt = getattr(pl, 'text', '') if pl is not None else ''
        return f'（限制：{txt[:40]}）' if txt else '（有使用限制）'
    if t.startswith('TRIGGER_'):
        return TRIG.get(t, '') + trig_note(a)
    return ''


def render_atom(a) -> str:
    t = a.type
    if a.is_meta or t in SKIP:
        return ''
    if t in TRIG:
        txt = TRIG[t]
    else:
        tpl = R.get(t)
        if tpl is None:
            return t  # 裸奔：渲染器缺口探测器
        sc = scopes_of(a)
        try:
            q = a.quantity if a.quantity and a.quantity != 1.0 else 1
            v = abs(a.base_value) if a.base_value else 0
            txt = tpl.format(q=('' if q == 1 else f'{q:g}'), v=(f'{v:g}' if v else ''),
                             n=f'{q:g}', sc=(sc or '指定的'))
        except Exception:
            txt = tpl.replace('{q}', '').replace('{v}', '').replace('{sc}', sc or '')
    if t.startswith('TRIGGER_'):
        txt += trig_note(a)
    return txt


def render_group(full) -> str:
    """组内原子按 seq 排序渲染拼接；COSTS 展开为（代价：…），元数据为注记。"""
    atoms = sorted(full, key=lambda a: (a.seq if a.seq >= 0 else 0))
    parts = []
    for a in atoms:
        if a.type == 'COSTS' and a.declaration_payload:
            cost_txt = '、'.join(COST.get(getattr(ct, 'type', ''), getattr(ct, 'type', ''))
                                 for ct in a.declaration_payload)
            if cost_txt:
                parts.append('（代价：' + cost_txt + '）')
            continue
        if a.is_meta:
            m = render_meta(a)
            if m:
                parts.append(m)
            continue
        if a.type == 'FREQUENCY_RESTRICTION':
            m = render_meta(a)
            if m:
                parts.append(m)
            continue
        if a.type in SKIP:
            continue
        parts.append(render_atom(a))
    return '，'.join(sanitize(p) for p in parts if p)
