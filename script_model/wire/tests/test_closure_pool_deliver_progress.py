# -*- coding: utf-8 -*-
"""交付心跳与检查点测试：长跑时进度必须可见，且能判断「跑到哪」。

`deliver` 以前每 500 张卡才打印一次，单卡如果很慢就会长时间静默；现在按时间心跳
（默认 10 秒）打印，并写 `progress.json` 记录已完成的卡数与记录数。
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from script_model.wire import closure_pool_deliver  # noqa: E402


@pytest.fixture(scope='module')
def delivered(tmp_path_factory):
    out = tmp_path_factory.mktemp('deliver_progress')
    closure_pool_deliver.deliver(out, wanted=['script/c10000.lua'],
                                 progress=1000, heartbeat=0.0001)
    return out


def test_checkpoint_records_progress(delivered):
    checkpoint = json.loads((delivered / 'progress.json').read_text('utf-8'))
    assert checkpoint['cards'] == 1
    assert checkpoint['records'] > 0
    assert checkpoint['elapsed_s'] >= 0


def test_summary_matches_checkpoint(delivered):
    summary = json.loads((delivered / 'summary.json').read_text('utf-8'))
    checkpoint = json.loads((delivered / 'progress.json').read_text('utf-8'))
    assert summary['cards'] == checkpoint['cards']
    assert summary['totals']['records'] == checkpoint['records']


def test_records_and_manifest_written(delivered):
    assert (delivered / 'records' / 'c10000.lua.jsonl').exists()
    manifest = (delivered / 'manifest.jsonl').read_text('utf-8').splitlines()
    assert len(manifest) == 1
    line = json.loads(manifest[0])
    assert line['path'] == 'script/c10000.lua'
    assert line['records'] > 0
