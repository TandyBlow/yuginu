# -*- coding: utf-8 -*-
"""人工分层抽审的机制：可复现抽样、盲目清单、人工签署校验。

这里的用例只证明**机制**正确，不证明「人工抽审已完成」——没有任何用例会写入
人类复核人的真实签署。
"""
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import sampling  # noqa: E402

SOURCE = (
    'local s={}\n'
    'function s.f(e,tp)\n'
    '\tlocal e1=Effect.CreateEffect(e:GetHandler())\n'
    '\te1:SetType(EFFECT_TYPE_SINGLE)\n'
    '\tc:RegisterEffect(e1)\n'
    'end\n'
    'return s\n')

INSTANCES = [
    {'path': 'script/a.lua', 'ptr': '/functions/s.f/body/body/0',
     'obligation': 'O-REG', 'status': 'gap', 'verdict': 'record_exact',
     'reason': None, 'gap_id': 'G-reg'},
    {'path': 'script/a.lua', 'ptr': '/functions/s.f/body/body/1',
     'obligation': 'O-REG', 'status': 'gap', 'verdict': 'record_exact',
     'reason': None, 'gap_id': 'G-reg'},
    {'path': 'script/a.lua', 'ptr': '/functions/s.f/body/body/2',
     'obligation': 'O-DEP', 'status': 'gap', 'verdict': 'record_same_ptr',
     'reason': 'other_obligation_same_ptr', 'gap_id': 'G-dep'},
    {'path': 'script/b.lua', 'ptr': '/source',
     'obligation': 'O-FIDELITY', 'status': 'gap', 'verdict': 'no_record',
     'reason': 'script_level_no_instance_record', 'gap_id': 'G-fidelity'},
]


def write_instances(tmp):
    target = pathlib.Path(tmp) / 'instances.jsonl'
    target.write_text('\n'.join(json.dumps(row) for row in INSTANCES) + '\n',
                      encoding='utf-8')
    return target


class FrameTests(unittest.TestCase):

    def test_frame_groups_by_gap_obligation_and_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_instances(tmp)
            frame = sampling.frame(path)
        self.assertEqual(frame['total'], 4)
        self.assertEqual(frame['strata']['G-reg|O-REG|record_exact'], 2)
        self.assertEqual(frame['strata']['G-dep|O-DEP|record_same_ptr'], 1)
        self.assertEqual(frame['strata']['G-fidelity|O-FIDELITY|no_record'], 1)


class DrawTests(unittest.TestCase):

    def test_draw_is_reproducible_and_covers_every_stratum(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_instances(tmp)
            first = pathlib.Path(tmp) / 'first.jsonl'
            second = pathlib.Path(tmp) / 'second.jsonl'
            sampling.draw(path, first, seed='fixed', fraction=0.5)
            sampling.draw(path, second, seed='fixed', fraction=0.5)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            rows = [json.loads(line) for line in
                    first.read_text(encoding='utf-8').splitlines() if line]
        strata = {(row['gap_id'], row['obligation'], row['verdict'])
                  for row in rows}
        self.assertEqual(strata, {('G-reg', 'O-REG', 'record_exact'),
                                  ('G-dep', 'O-DEP', 'record_same_ptr'),
                                  ('G-fidelity', 'O-FIDELITY', 'no_record')})
        self.assertEqual(len(rows), 3)          # 每层至少 1 条

    def test_draw_fraction_is_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_instances(tmp)
            out = pathlib.Path(tmp) / 'sample.jsonl'
            result = sampling.draw(path, out, seed='fixed', fraction=0.5)
        self.assertEqual(result['population'], 4)
        self.assertEqual(result['sampled'], 3)


class SheetTests(unittest.TestCase):

    def _fixture(self, tmp):
        delivery = pathlib.Path(tmp) / 'delivery' / 'records'
        delivery.mkdir(parents=True)
        record = {'id': 'script/a.lua#/functions/s.f/body/body/0#O-REPR-STRUCT',
                  'obligation': 'O-REPR-STRUCT',
                  'representations': [{'payload': {'kind': 'struct_slot'}}],
                  'evidence': {'source_ptr': '/functions/s.f/body/body/0'}}
        (delivery / 'a.lua.jsonl').write_text(json.dumps(record) + '\n',
                                             encoding='utf-8')
        archive = pathlib.Path(tmp) / 'scripts.zip'
        with zipfile.ZipFile(archive, 'w') as sink:
            sink.writestr('script/a.lua', SOURCE)
        sample = pathlib.Path(tmp) / 'sample.jsonl'
        sample.write_text(json.dumps({
            'path': 'script/a.lua', 'ptr': '/functions/s.f/body/body/0',
            'obligation': 'O-REPR-STRUCT', 'status': 'gap',
            'verdict': 'record_exact', 'reason': None,
            'gap_id': 'G-structure'}) + '\n', encoding='utf-8')
        return sample, pathlib.Path(tmp) / 'delivery', archive

    def test_sheet_is_blind_and_has_answer_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample, delivery, archive = self._fixture(tmp)
            out = pathlib.Path(tmp) / 'sheets'
            sampling.sheets(sample, delivery, out, archive, chunk=10)
            sheet = (out / 'review-0001.md').read_text(encoding='utf-8')
            answers = (out / 'review-0001.answers.jsonl').read_text(
                encoding='utf-8').splitlines()
        self.assertIn('源码片段', sheet)
        self.assertIn('目标行', sheet)
        self.assertIn('记录原文', sheet)
        for token in ('agrees', 'receiver_grounded_only', '受检字段一致'):
            self.assertNotIn(token, sheet)     # 盲目：不泄露独立核验结论
        self.assertEqual(json.loads(answers[0])['verdict'], '')
        self.assertEqual(json.loads(answers[0])['reviewer'], '')


class SignoffTests(unittest.TestCase):

    def _sample(self, tmp):
        sample = pathlib.Path(tmp) / 'sample.jsonl'
        sample.write_text('\n'.join(json.dumps(row) for row in INSTANCES) + '\n',
                          encoding='utf-8')
        return sample

    def _answers(self, tmp, verdicts, reviewer='reviewer-a',
                 reviewed_at='2026-11-17'):
        target = pathlib.Path(tmp) / 'answers.jsonl'
        rows = []
        for row, verdict in zip(INSTANCES, verdicts):
            rows.append({'key': f"{row['path']}#{row['ptr']}#{row['obligation']}",
                         'verdict': verdict, 'note': '',
                         'reviewer': reviewer, 'reviewed_at': reviewed_at})
        target.write_text('\n'.join(json.dumps(row) for row in rows) + '\n',
                          encoding='utf-8')
        return target

    def test_agent_signoff_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = self._sample(tmp)
            answers = self._answers(tmp, ['ok', 'ok', 'ok', 'ok'],
                                    reviewer='pi-agent')
            with self.assertRaises(ValueError) as ctx:
                sampling.signoff(sample, answers, pathlib.Path(tmp) / 'out.json',
                                 reviewer='pi-agent', reviewed_at='2026-11-17')
        self.assertIn('reviewer_must_be_human_identity', str(ctx.exception))

    def test_missing_timestamp_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = self._sample(tmp)
            answers = self._answers(tmp, ['ok', 'ok', 'ok', 'ok'])
            with self.assertRaises(ValueError):
                sampling.signoff(sample, answers, pathlib.Path(tmp) / 'out.json',
                                 reviewer='reviewer-a', reviewed_at='')

    def test_wrong_verdict_marks_family_recheck(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = self._sample(tmp)
            answers = self._answers(tmp, ['wrong', 'ok', 'ok', 'ok'])
            payload = sampling.signoff(sample, answers,
                                       pathlib.Path(tmp) / 'out.json',
                                       reviewer='reviewer-a',
                                       reviewed_at='2026-11-17')
        self.assertEqual(payload['reviewed'], 4)
        self.assertEqual(payload['errors'][0]['family'], 'G-reg')
        self.assertEqual(payload['family_recheck_required'], ['G-reg'])
        self.assertEqual(
            payload['strata']['G-reg|O-REG|record_exact']['wrong'], 1)

    def test_unreviewed_entries_are_counted_not_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = self._sample(tmp)
            answers = self._answers(tmp, ['ok', 'ok'])
            payload = sampling.signoff(sample, answers,
                                       pathlib.Path(tmp) / 'out.json',
                                       reviewer='reviewer-a',
                                       reviewed_at='2026-11-17')
        self.assertEqual(payload['missing'], 2)


if __name__ == '__main__':
    unittest.main()
