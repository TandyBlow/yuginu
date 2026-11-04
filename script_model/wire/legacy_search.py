# -*- coding: utf-8 -*-
"""wire.legacy_search — map.py SEARCH 判据的独立复算（S2 契约第 3 点）。

别名≤8 跟随→树内首个 SelectMatchingCard→LOCATION_DECK 判定；区域同源
驻留键 (LOCATION_* 集合, 是否选卡) 与 map._prov_key 同构；显式非 DECK
选卡不落 SEARCH（同 map._search_record 的 return 分支）。判定逻辑重写、
不 import map.py（树遍历助手与 targets 共用 treewalk——仅无语义遍历）；
与冻结 atoms 的逐条一致由 verify_semantics_targets 硬闸承保。
"""
from .arguments import summary as _src
from .treewalk import consts, duel_calls, find_duel
from .walk import UNKNOWN


class LegacySearch:
    """单卡 legacy SEARCH 判定复算：id(SendtoHand) → (linkage, locs, via)。"""

    def __init__(self):
        self.out, self.interned = {}, {}

    def _prov(self, value, bindings):
        seen = 0
        while isinstance(value, dict) and value.get("node") == "Name":
            if seen >= 8:
                return UNKNOWN
            nxt = bindings.get(value.get("id"), UNKNOWN)
            if nxt is UNKNOWN:
                return UNKNOWN
            value, seen = nxt, seen + 1
        if isinstance(value, dict):
            sel = find_duel(value, "SelectMatchingCard")
            if sel is not None:
                key = (tuple(sorted(c for c in consts(sel)
                                    if c.startswith("LOCATION_"))), True)
                return self.interned.setdefault(key, sel)
        return UNKNOWN

    def scan(self, script, fname):
        from . import walk

        def cb(expr, span, bindings):
            found = []
            duel_calls(expr, found)
            for name, node in found:
                if name != "SendtoHand":
                    continue
                arg0 = (node.get("args") or [{}])[0]
                via = _src(arg0)
                prov = bindings.get(arg0.get("id"), UNKNOWN) \
                    if isinstance(arg0, dict) and arg0.get("node") == "Name" \
                    else UNKNOWN
                if prov is not UNKNOWN and isinstance(prov, dict):
                    locs = [c for c in consts(prov)
                            if c.startswith("LOCATION_")]
                    if "LOCATION_DECK" in locs:
                        self.out[id(node)] = ("confirmed", ["DECK"], via)
                        continue
                    if locs:
                        continue  # 显式非 DECK 选卡：不落 SEARCH（同 map.py）
                self.out[id(node)] = ("unresolved", [], via)

        walk.visit((script.get("functions") or {})[fname].get("body"),
                   {}, cb, self._prov)
