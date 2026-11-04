# -*- coding: utf-8 -*-
"""Frozen-input gate for the wire test suite.

The pool artefacts (`script_model/_out/*`, `script_model/docs/wire/export_v8/*`,
`review_outputs/*`) are produced on the data machine and are gitignored, so a
clean checkout cannot run the tests that assert against them. Those tests used
to fail/error on a clean checkout, which made a merged master look red for a
reason that has nothing to do with the code.

Here they are skipped with an explicit reason instead. When the artefacts are
present nothing is skipped: the acceptance matrix in
`script_model/docs/wire/closure-pilot-delivery.md` §五 stays the only way to
claim the pilot is verified.

「存在」按可用性判：`v2.sqlite3` 必须是带 `v2_script` 表的 sqlite。此前只判
`.exists()`，任何一次跑到依赖真库的用例都会留下 0 字节空库，之后本应 skip 的
用例全翻成 failed（实测 9 failed），使干净 checkout 的绿灯不可重现。
"""
import pathlib
import sqlite3

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]

DB = ROOT / 'script_model/_out/v2.sqlite3'
LEDGER = ROOT / 'script_model/_out/completeness_fix_f40264b/node_ledger.jsonl'
V8 = ROOT / 'script_model/docs/wire/export_v8'

# module -> (required artefacts, what they are for)
GATED = {
    'test_closure_records.py': ((DB, LEDGER), '建库+冻结总账'),
    'test_closure_mutations.py': ((DB, LEDGER), '建库+冻结总账'),
    'test_closure_review.py': ((DB, LEDGER), '建库+冻结总账'),
    'test_closure_source_review.py': ((DB, LEDGER), '建库+冻结总账'),
    'test_closure_isolation.py': ((DB, LEDGER), '建库+冻结总账'),
    'test_closure_fidelity.py': ((DB, LEDGER), '建库+冻结总账'),
    'test_closure_failure_contract.py': ((DB, LEDGER), '建库+冻结总账'),
    'test_completeness.py': ((DB, LEDGER), '冻结总账'),
    'test_completeness_gates.py': ((DB, LEDGER), '冻结总账'),
    'test_completeness_mutations.py': ((DB, LEDGER), '冻结总账'),
    'test_completeness_review_contract.py': ((DB, LEDGER), '冻结总账'),
    'test_completeness_review_dependencies.py': ((DB, LEDGER, V8),
                                                 '冻结总账+v8 导出'),
    'test_cli_wire.py': ((DB, LEDGER), '建库+冻结总账'),
    'test_wire.py': ((DB,), '真库'),
    'test_wire_negative.py': ((DB,), '真库'),
    'test_wire_export_gates.py': ((DB,), '真库'),
    'test_export_v8_verifier.py': ((V8,), 'v8 导出'),
}


def _db_usable(path):
    """库文件存在且是带 v2_script 表的 sqlite（0 字节/半成品不算，见 gh 污染）。

    之前只判 .exists()：任何一次跑到依赖 _DB 的用例都会留下 0 字节空库，
    之后所有本应 skip 的用例翻成 failed，使「干净 checkout 绿灯」不可重现。
    只读打开，不在本机造出文件。
    """
    if not path.exists():
        return False
    try:
        conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    except sqlite3.Error:
        return False
    try:
        conn.execute('select 1 from v2_script limit 1').fetchall()
        return True
    except sqlite3.Error:
        return False
    finally:
        conn.close()


def _present(path):
    return _db_usable(path) if path == DB else path.exists()


def pytest_collection_modifyitems(config, items):
    for item in items:
        module = pathlib.Path(str(item.fspath)).name
        gate = GATED.get(module)
        if gate is None:
            continue
        missing = [str(p.relative_to(ROOT)) for p in gate[0] if not _present(p)]
        if not missing:
            continue
        item.add_marker(pytest.mark.skip(
            reason=f"冻结件不在本机（{gate[1]}）: {', '.join(missing)}; "
                   "复跑见 closure-pilot-delivery.md §五"))
