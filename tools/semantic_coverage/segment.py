# -*- coding: utf-8 -*-
"""segment — 卡面原文切分为 (前导, [①②③段])。

历史坑：无①编号的老格式卡曾返回空段列表，被下游"段空即跳过"丢掉，
导致 ~3300 张老卡被排除在测量外（工具盲区之一）。现在无编号时全文单段。
"""
import re

_NUM_RE = re.compile(r'[①②③④⑤⑥⑦⑧][：:]')


def segment_text(cdesc: str):
    """返回 (preamble, segments)。无编号卡：('', [全文])；前导=①之前的声明/素材句。"""
    t = cdesc or ''
    m = _NUM_RE.search(t)
    if not m:
        return '', ([s.strip() for s in [t] if s.strip()])
    pre = t[:m.start()].strip()
    segs = [s.strip() for s in _NUM_RE.split(t[m.start():]) if s.strip()]
    return pre, segs
