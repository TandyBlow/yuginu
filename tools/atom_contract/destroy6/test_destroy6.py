"""Round-six table integrity: same-shape tranche continuation."""
import json
import tempfile
import unittest
from pathlib import Path
from ..destroy2.closed_set import archive_sources, assert_scanner_matches_previous_manifest
from ..destroy2.ownership import OWNERSHIP, OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED
from ..destroy2.reviews116 import REVIEWS

# 本轮定稿：路由级表 103 条（五轮 71 + 本轮 32），卡级 35 不变，跳过 11
ROUND6_ROUTE_TOTAL = 103
ROUND6_SKIP_TOTAL = 11
ROUND6_NEW_ROUTE_CARDS = ['37818794', '38459905', '39853199', '42776855', '44052074', '44822037',
    '45533023', '47363932', '47766694', '48461764', '49181828', '51028231', '51497409', '51782995',
    '52711246', '55749927']


class TestRoundSixTable(unittest.TestCase):
    def test_table_shape(self):
        # 表随轮次增长；六轮定稿值 103 由当轮 verify 字面量钉，本测试锁六轮成员与下界
        self.assertGreaterEqual(len(OWNERSHIP_ROUTES), ROUND6_ROUTE_TOTAL)
        self.assertEqual(set(OWNERSHIP_ROUTES), set(OWNERSHIP_ROUTE_META))
        self.assertEqual(len(OWNERSHIP), 35)

    def test_new_tranche_cards_each_have_two_routes(self):
        for cid in ROUND6_NEW_ROUTE_CARDS:
            routes = [k for k in OWNERSHIP_ROUTES if k[0] == int(cid)]
            self.assertEqual(len(routes), 2, cid)
            self.assertEqual(len({OWNERSHIP_ROUTES[k] for k in routes}), 2, f'{cid} two distinct groups')

    def test_skip_accounting(self):
        self.assertGreaterEqual(len(SKIPPED), ROUND6_SKIP_TOTAL)
        self.assertIn(38275183, SKIPPED)
        self.assertIn(39109382, SKIPPED)
        route_cards = {cid for cid, _ in OWNERSHIP_ROUTES}
        self.assertFalse(route_cards & set(SKIPPED))
        self.assertFalse(route_cards & set(REVIEWS))
        self.assertFalse(route_cards & set(OWNERSHIP))


class TestArchivePreservation(unittest.TestCase):
    def test_two_consecutive_archives_preserve_frozen_scanner(self):
        # 复核者场景回归：活表增长后连续两次复验，scanner 冻结归档必须原样保留、哈希不变
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            live = Path(tmp) / 'live'
            live.mkdir(parents=True)
            rel_dir = out / 'scanner' / 'tools' / 'x'
            rel_dir.mkdir(parents=True)
            (rel_dir / 'ownership.py').write_bytes(b'FROZEN_71_KEYS')
            (live / 'ownership.py').write_bytes(b'GROWN_103_KEYS')
            entries = [('tools/x/ownership.py', live / 'ownership.py')]
            s1 = archive_sources(out, entries)
            (live / 'ownership.py').write_bytes(b'GROWN_MORE_KEYS')
            s2 = archive_sources(out, entries)
            self.assertEqual(s1, s2)
            self.assertEqual((rel_dir / 'ownership.py').read_bytes(), b'FROZEN_71_KEYS')
            assert_scanner_matches_previous_manifest(out, s1 + s1)

    def test_assert_scanner_detects_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            live = Path(tmp) / 'live'
            live.mkdir(parents=True)
            (live / 'm.py').write_bytes(b'CODE')
            entries = [('tools/x/m.py', live / 'm.py')]
            s = archive_sources(out, entries)
            (out / 'manifest.json').write_text(json.dumps(
                {'runtime_and_audit_sources': [{'path': 'tools/x/m.py', 'sha256': '0' * 64}]}), encoding='utf-8')
            with self.assertRaises(AssertionError):
                assert_scanner_matches_previous_manifest(out, s)

    def test_removed_live_source_keeps_archive_and_manifest_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            live = out / 'removed.py'
            live.write_bytes(b'ORIGINAL')
            original = archive_sources(out, [('tools/removed.py', live)])
            manifest = out / 'manifest.json'
            manifest.write_text(json.dumps({'runtime_and_audit_sources': original}), encoding='utf-8')
            live.unlink()
            for _ in range(2):
                sources = archive_sources(out, [])
                self.assertEqual(sources, original)
                assert_scanner_matches_previous_manifest(out, sources)
                manifest.write_text(json.dumps({'runtime_and_audit_sources': sources}), encoding='utf-8')
            self.assertEqual((out / original[0]['archive']).read_bytes(), b'ORIGINAL')
            with self.assertRaises(AssertionError):
                assert_scanner_matches_previous_manifest(out, [])

    def test_removed_live_source_cannot_hide_archive_drift_or_loss(self):
        for missing in [False, True]:
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                live = out / 'removed.py'
                live.write_bytes(b'ORIGINAL')
                sources = archive_sources(out, [('tools/removed.py', live)])
                (out / 'manifest.json').write_text(json.dumps(
                    {'runtime_and_audit_sources': sources}), encoding='utf-8')
                live.unlink()
                archived = out / sources[0]['archive']
                if missing:
                    archived.unlink()
                else:
                    archived.write_bytes(b'CHANGED')
                with self.assertRaises(AssertionError):
                    archive_sources(out, [])
                with self.assertRaises(AssertionError):
                    assert_scanner_matches_previous_manifest(out, sources)


if __name__ == '__main__':
    unittest.main()
