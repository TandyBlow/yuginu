# -*- coding: utf-8 -*-
"""终点切片测试：合同读取、名字归类、口径边界、负控制真实性。

边界要固定清楚：本片比的是「源码调用点名字 vs 冻结合同登记名」，不是「生产认领的
依赖实例 vs 源码」；两者分母不同，报告里必须分开写。
"""
import pathlib
import sys
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import slice_endpoints as se  # noqa: E402
from slice_stage import endpoints_stage as stage  # noqa: E402

ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')

SRC = '''function s.op(e,tp)
\tlocal c=e:GetHandler()
\tc:SetCode(EFFECT_UPDATE_ATTACK)
\tDuel.SendtoGrave(c,REASON_EFFECT)
\taux.AddCodeList(c,1)
\tDuel.GetLocationCount(tp)
\tf(c)
end
'''


class EndpointExtractionTests(unittest.TestCase):
    def test_method_and_field_forms_are_listed(self):
        counts = se.counts(se.endpoints(SRC))['endpoints']
        self.assertEqual(counts['SetCode'], 1)
        self.assertEqual(counts['Duel.SendtoGrave'], 1)
        self.assertEqual(counts['GetHandler'], 1)
        self.assertEqual(counts['f'], 1)

    def test_receiver_shapes_are_distinguished(self):
        shapes = se.counts(se.endpoints(SRC))['by_shape']
        self.assertIn('SetCode|name', shapes)
        self.assertIn('Duel.SendtoGrave|name', shapes)
        self.assertIn('f|none', shapes)

    def test_summary_counts_sites_and_endpoints(self):
        summary = se.summarize(se.endpoints(SRC))
        self.assertEqual(summary['sites'], 6)
        self.assertEqual(summary['distinct_endpoints'], 6)


class ContractClassificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine, cls.libs, cls.entries = stage.contract_endpoints()

    def test_contract_file_is_read(self):
        self.assertGreater(self.entries, 0)
        self.assertIn('SetCode', self.engine)
        self.assertIn('Effect.CreateEffect', self.engine)

    def test_known_engine_and_library_names_are_in_contract(self):
        self.assertTrue(stage.in_contract('SetCode', self.engine, self.libs))
        self.assertTrue(stage.in_contract('Duel.SendtoGrave', self.engine,
                                          self.libs))
        self.assertTrue(stage.in_contract('aux.AddCodeList', self.engine,
                                          self.libs))

    def test_unregistered_names_are_out_of_contract(self):
        self.assertFalse(stage.in_contract('IsFaceup', self.engine, self.libs))
        self.assertFalse(stage.in_contract('Duel.NotAContractEndpoint',
                                           self.engine, self.libs))

    def test_method_name_collision_is_receiver_scoped(self):
        from ..closure_rules import receiver_ok
        entry = {'sig': 'Duel.ChangeBattleDamage()'}
        self.assertTrue(receiver_ok(entry, {'receiver_lexical': 'Duel'}))
        self.assertFalse(receiver_ok(entry, {'receiver_lexical': 'aux'}))
        colon = {'sig': 'e:SetType(t)'}
        self.assertTrue(receiver_ok(colon, {'receiver_lexical': 'e1'}))
        aux = {'sig': 'Auxiliary.X()'}
        self.assertTrue(receiver_ok(aux, {'receiver_lexical': 'aux'}))
        card = {'sig': 'Card.IsAbleToGrave(c)'}
        self.assertTrue(receiver_ok(card, {'receiver_lexical': 'c'}))

    def test_classify_splits_sites(self):
        result = stage.classify({'SetCode': 3, 'IsFaceup': 2, 'Duel.X': 1},
                                self.engine, self.libs)
        self.assertEqual(result['sites_in_contract'], 3)
        self.assertEqual(result['sites_out_of_contract'], 3)
        self.assertEqual(result['top_out_of_contract'][0][0], 'IsFaceup')

    def test_negatives_change_classification(self):
        cases = stage.run_negatives('SetCode')
        self.assertTrue(cases['rename_endpoint']['detected'])
        self.assertTrue(cases['break_contract_entry']['detected'])

    def test_real_script_has_both_kinds(self):
        archive = zipfile.ZipFile(str(ZIP))
        src = archive.read('script/c10000.lua').decode('utf-8')
        counts = se.counts(se.endpoints(src))['endpoints']
        result = stage.classify(counts, self.engine, self.libs)
        self.assertGreater(result['sites_in_contract'], 0)
        self.assertGreater(result['sites_out_of_contract'], 0)


if __name__ == '__main__':
    unittest.main()
