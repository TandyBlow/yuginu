# -*- coding: utf-8 -*-
"""独立 v8 核验（run 与输入契约面）：零生产导入。

run 契约（计划 §四.8/§二.5）：两份 run 各自严验固定 15 键、精确 JSON
类型（bool 独立于 int）、版本标记 schema=v8/parameters/sem 全真；
rows/atoms/gaps/guards 与本目录实际产物行数对账；稳定字段双跑互比、
与 v7 同参数字段另核。环境字段（started_at/wall_seconds/db/out）按
契约只查存在与类型，不要求跨次相等。
输入契约（计划 §四.4）：DB build_complete=1、meta.build_zip_hash=
run/coverage 三方一致；per_card 请求 path 去重数=run.rows 且 ⊆ DB
实际脚本集（含零原子卡，全池时=DB 全集）；杜绝缺源静默跳过。
"""
import json
import pathlib
import sqlite3

RUN_KEYS = ["started_at", "wall_seconds", "db", "out", "cards",
            "expect_build_zip_hash", "evidence", "rows", "atoms", "gaps",
            "exit_code", "schema", "sem", "guards", "parameters"]


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def check_run(art, repeat, v7_dir):
    runs = [json.loads((pathlib.Path(folder) / "run.json")
                       .read_text(encoding="utf-8"))
            for folder in (art, repeat, v7_dir)]
    for run, label in ((runs[0], "art"), (runs[1], "repeat")):
        assert list(run) == RUN_KEYS, f"{label} run key set"
        assert run["schema"] == "v8" and run["parameters"] is True \
            and run["sem"] is True, f"{label} run version marks"
        for key in ("rows", "atoms", "gaps", "guards", "exit_code"):
            assert _is_int(run[key]), f"{label} run {key} type"
        assert isinstance(run["started_at"], str) and run["started_at"]
        assert isinstance(run["wall_seconds"], (int, float)) \
            and not isinstance(run["wall_seconds"], bool), \
            f"{label} wall_seconds type"
        assert isinstance(run["db"], str) and isinstance(run["out"], str)
        assert run["cards"] is None or (
            isinstance(run["cards"], list)
            and all(_is_int(c) for c in run["cards"])), f"{label} cards"
        assert run["expect_build_zip_hash"] is None or \
            isinstance(run["expect_build_zip_hash"], str)
        assert run["evidence"] is None or isinstance(run["evidence"], str)
    for run, folder in ((runs[0], art), (runs[1], repeat)):
        for key, name in (("atoms", "atoms.jsonl"), ("gaps", "gaps.jsonl"),
                          ("guards", "guards.jsonl")):
            actual = len((pathlib.Path(folder) / name)
                         .read_text(encoding="utf-8").splitlines())
            assert run[key] == actual, f"{label} run {key} vs artifact"
    stable = ("cards", "expect_build_zip_hash", "evidence", "rows", "atoms",
              "gaps", "exit_code", "sem", "guards", "parameters")
    assert {k: runs[0][k] for k in stable} == \
        {k: runs[1][k] for k in stable}, "run stable fields vs repeat"
    assert {k: runs[0][k] for k in ("sem", "expect_build_zip_hash",
                                    "evidence", "cards")} == \
        {k: runs[2][k] for k in ("sem", "expect_build_zip_hash",
                                 "evidence", "cards")}, \
        "run parameters vs v7"
    return runs[0]


def check_input_contract(cov, run, db_path):
    """DB 元数据、请求脚本集与实际输入对账（含零原子卡）。"""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"meta", "v2_script"} <= tables, "db tables"
        meta = dict(conn.execute("SELECT key, value FROM meta"))
        db_paths = {r[0] for r in conn.execute("SELECT path FROM v2_script")}
    finally:
        conn.close()
    assert str(meta.get("build_complete")) == "1", "db build_complete"
    assert meta.get("build_zip_hash") == run["expect_build_zip_hash"], \
        "db build_zip_hash vs run"
    assert cov["meta"]["build_zip_hash"] == run["expect_build_zip_hash"], \
        "coverage build_zip_hash vs run"
    requested = [r["path"] for r in cov["per_card"]]
    assert len(requested) == len(set(requested)) == run["rows"], \
        "per_card paths vs run.rows"
    assert set(requested) <= db_paths, "requested path missing from db"
    if run["cards"] is None:
        assert set(requested) == db_paths, "full-pool request != db paths"
