# -*- coding: utf-8 -*-
"""v8 导出夹具：同一合成库过 v7/v8 导出器与两个旁路层（冻结投影对照基准）。

scripts() 复用 REASON 夹具的两卡合成脚本：覆盖四种 applicable 交叉
（SEND_TO_DECK/BANISH=TT、SS/SSS=TF、九 REASON 族=FT、COMPLETE=FF）、
六种动作族×维、composition/missing/const/non_literal、同 site
SEARCH+SEND_TO_HAND；卡 2 含协议组/Invoke 贡献（守卫链在合成直调脚本上
恒空，非空链由全池 guards 逐字节与冻结件承重），供原子性负例用。
"""
import contextlib
import io
import json
import sqlite3
from pathlib import Path

from .actions_fixtures import read_jsonl
from .export_fixtures import _make_db
from .reasons_fixtures import scripts

ATM, GPS, GDS = "atoms.jsonl", "gaps.jsonl", "guards.jsonl"
COV, RUN = "coverage.json", "run.json"


class Env:
    """构建 DB → actions/reasons 旁路（冻结对照）→ v7 → v8 双跑全零错误。"""

    def __init__(self, root, cards=None):
        from ..actions_run import run_actions
        from ..export import run_export
        from ..export_v8 import run_export_v8
        from ..reasons_run import run_reasons
        self.root = Path(root)
        self.db = self.root / "v2.sqlite3"
        self.v7 = self.root / "v7"
        self.art, self.repeat = self.root / "art", self.root / "repeat"
        self.acts, self.reas = self.root / "acts", self.root / "reas"
        self.cards = cards if cards is not None else scripts()
        _make_db(self.db, [(s["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(s)) for s in self.cards])
        hush = contextlib.redirect_stdout(io.StringIO())
        with hush:
            assert run_actions(self.db, self.acts) == (0, None)
            assert run_reasons(self.db, self.reas) == (0, None)
            assert run_export(self.db, self.v7, sem=True) == (0, None)
            for out in (self.art, self.repeat):
                assert run_export_v8(self.db, out) == (0, None)

    def rows(self, base=ATM, folder="art"):
        return read_jsonl(self.root / folder / base)

    def raw(self, name, folder="art"):
        return (self.root / folder / name).read_bytes()

    def rerun(self, folder="art"):
        """当前 DB 状态重跑 v8 到指定目录（负例后调用），返回 (code, reason)。"""
        from ..export_v8 import run_export_v8
        with contextlib.redirect_stdout(io.StringIO()):
            code, reason = run_export_v8(self.db, self.root / folder)
        return code, reason

    def tamper_card(self, cid, mutate):
        """定点改一张卡的源 JSON（bump sha 前先记旧值不动——闸门只查 zip hash）。"""
        conn = sqlite3.connect(self.db)
        try:
            path = f"script/c{cid}.lua"
            blob = conn.execute("SELECT json FROM v2_script WHERE path=?",
                                (path,)).fetchone()[0]
            doc = json.loads(blob)
            mutate(doc)
            conn.execute("UPDATE v2_script SET json=? WHERE path=?",
                         (json.dumps(doc), path))
            conn.commit()
        finally:
            conn.close()

    def committed(self, folder):
        """该目录已提交 atoms 的 (path,site,atom_type)→行 与 guards path 集。"""
        rows = read_jsonl(self.root / folder / ATM)
        guard_paths = {r["path"] for r in
                       read_jsonl(self.root / folder / GDS)}
        return rows, guard_paths
