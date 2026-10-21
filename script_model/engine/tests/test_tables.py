"""表元素语义加固的负例回归：动态写、序列追加/截短、unpack 与 live 转码。"""
import unittest

from script_model.consume.native import call as native_call
from script_model.consume.tables import TableValue
from script_model.engine.adapter import Adapter, Unavailable


def built(entries):
    t = TableValue([], {})
    for k, v in entries:
        t.set(k, v)
    return t


class TestTableSequence(unittest.TestCase):
    def test_dynamic_writes_reach_array_part(self):
        # t[1]=11; t[2]=22：逐位追加必须进序列部（缺口2负例）
        t = built([(1, 11), (2, 22)])
        self.assertEqual(t.get(1), 11)
        self.assertEqual(t.get(2), 22)
        self.assertEqual(native_call("table.unpack", [t]), [11, 22])

    def test_unpack_explicit_range_and_hash_reads(self):
        t = built([(1, 11), (2, 22), (4, 44)])
        self.assertEqual(native_call("table.unpack", [t]), [11, 22])
        self.assertEqual(native_call("table.unpack", [t, 2, 2]), [22])
        self.assertEqual(t.get(4), 44)          # 稀疏位 hash 可读
        self.assertEqual(native_call("table.unpack", [t, 4, 4]), [44])

    def test_nil_truncates_and_ipairs_stops(self):
        t = built([(1, 11), (2, 22)])
        t.set(2, None)
        self.assertIsNone(t.get(2))
        self.assertEqual(native_call("table.unpack", [t]), [11])
        t2 = built([(1, 11), (2, None), (3, 33)])  # 字面量中途 nil：ipairs 停
        rows = list(native_call("ipairs", [t2])[0].rows())
        self.assertEqual(rows, [[1, 11]])

    def test_literal_shape_unchanged(self):
        t = built([(1, 5), ("k", 7)])
        self.assertEqual(t.get(1), 5)
        self.assertEqual(t.get("k"), 7)


class TestLiveTableTranscode(unittest.TestCase):
    def setUp(self):
        self.adapter = Adapter(None)  # lua() 不触会话

    def test_array_and_hash_both_emitted(self):
        # live 转码不再丢元素：序列部+哈希部齐全（缺口2负例）
        t = built([(1, 11), (2, 22)])
        self.assertEqual(self.adapter.lua(t), "{11,22}")
        t2 = built([(1, 11), ("k", 7), (3, 13)])
        self.assertEqual(self.adapter.lua(t2), '{11,["k"]=7,[3]=13}')

    def test_pending_member_refused(self):
        from script_model.consume.values import PendingValue
        t = TableValue([], {})
        t.hash_["k"] = PendingValue({"node": "Lit"}, None, "x")
        with self.assertRaises(Unavailable):
            self.adapter.lua(t)


if __name__ == "__main__":
    unittest.main()
