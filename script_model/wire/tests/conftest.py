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
"""
import pathlib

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


def pytest_collection_modifyitems(config, items):
    for item in items:
        module = pathlib.Path(str(item.fspath)).name
        gate = GATED.get(module)
        if gate is None:
            continue
        missing = [str(p.relative_to(ROOT)) for p in gate[0] if not p.exists()]
        if not missing:
            continue
        item.add_marker(pytest.mark.skip(
            reason=f"冻结件不在本机（{gate[1]}）: {', '.join(missing)}; "
                   "复跑见 closure-pilot-delivery.md §五"))
