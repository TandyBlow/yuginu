# -*- coding: utf-8 -*-
"""Q-§7 B/C/D：库内装配/注册、空装配、无直接注册、Clone 自库返回。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import records_reg as rr  # noqa: E402
from verify_closure_contract_nested import check_payload  # noqa: E402

PATH = 'script/c10928224.lua'
CALL = '/functions/c10928224.initial_effect/body/body/0/values/0'
LIB = ('script/utility.lua#/functions/Auxiliary.'
       'AddThisCardInGraveAlreadyCheck/body/body/0/values/0')
ASM = [f'script/utility.lua#/functions/Auxiliary.'
       f'AddThisCardInGraveAlreadyCheck/body/body/{i}/expr#O-DECL-ATTR'
       for i in (1, 2, 3)]
REG = ('script/utility.lua#/functions/Auxiliary.'
       'AddThisCardInGraveAlreadyCheck/body/body/4/expr')


def record(creation, assembly, registration, owner, lib_owner=None,
           grant_refs=(), origin='local_create', lib=None):
    return {'id': 'script/x.lua#/effects/0#O-REG', 'obligation': 'O-REG',
            'representations': [{'payload': {
                'creation': {
                    'call_ptr': creation, 'owner_kind': 'Card',
                    'origin': origin, 'lib_creation_ptr': lib,
                    'source_candidates': [{'ptr': creation, 'verdict': 'used',
                                           'reason': 'x'}]},
                'assembly': assembly,
                'registration': registration,
                'runtime_context': {
                    'owner': owner, 'range': None, 'lib_owner': lib_owner,
                    'grant_refs': list(grant_refs)},
                'source_ledger_refs': [{'ledger_ptr': '/effects/0'}]}}],
            'evidence': {'source_ptr': '/effects/0'}}


class LifecycleFormTests(unittest.TestCase):

    def test_library_owned_record_agrees(self):
        view = fpc.load_view('function c10928224.initial_effect(c)\n'
                             ' local e0=aux.AddThisCardInGraveAlreadyCheck(c)\n'
                             'end\n')
        payload = record(CALL, ASM, {
            'call_ptr': REG, 'receiver_kind': 'Card',
            'arg_ptr': REG + '/args/0'}, 'e0', lib_owner='e1',
            origin='library_return', lib=LIB)
        self.assertIsNone(check_payload('lifecycle_record', payload[
            'representations'][0]['payload']))
        row = rr.check_registration(PATH, payload, view['index'], {})
        self.assertEqual(row['status'], 'agrees', row)

    def test_null_registration_is_proved_absent(self):
        source = ('function s.f(c)\n'
                  ' local e1=Effect.CreateEffect(c)\n'
                  ' e1:SetType(EFFECT_TYPE_SINGLE)\n'
                  'end\n')
        view = fpc.load_view(source)
        creation = '/functions/s.f/body/body/0/values/0'
        assembly = ['script/x.lua#/functions/s.f/body/body/1/expr#O-DECL-ATTR']
        by_id = {assembly[0]: {'id': assembly[0],
                               'obligation': 'O-DECL-ATTR',
                               'representations': [{'payload': {
                                   'effect_binding': creation}}]}}
        row = rr.check_registration(
            'script/x.lua', record(creation, assembly, None, 'e1'),
            view['index'], by_id)
        self.assertEqual(row['status'], 'agrees', row)

    def test_missing_registration_is_rejected(self):
        source = ('function s.f(c)\n'
                  ' local e1=Effect.CreateEffect(c)\n'
                  ' e1:SetType(EFFECT_TYPE_SINGLE)\n'
                  ' c:RegisterEffect(e1)\n'
                  'end\n')
        view = fpc.load_view(source)
        creation = '/functions/s.f/body/body/0/values/0'
        assembly = ['script/x.lua#/functions/s.f/body/body/1/expr#O-DECL-ATTR']
        by_id = {assembly[0]: {'id': assembly[0],
                               'obligation': 'O-DECL-ATTR',
                               'representations': [{'payload': {
                                   'effect_binding': creation}}]}}
        row = rr.check_registration(
            'script/x.lua', record(creation, assembly, None, 'e1'),
            view['index'], by_id)
        self.assertEqual(row['status'], 'registration_missing_in_record')

    def test_clone_without_assembly_agrees(self):
        source = ('function s.f(c)\n'
                  ' local e1=Effect.CreateEffect(c)\n'
                  ' c:RegisterEffect(e1)\n'
                  ' local e2=e1:Clone()\n'
                  ' c:RegisterEffect(e2)\n'
                  'end\n')
        view = fpc.load_view(source)
        creation = '/functions/s.f/body/body/2/values/0'
        reg = '/functions/s.f/body/body/3/expr'
        row = rr.check_registration(
            'script/x.lua', record(creation, [], {
                'call_ptr': reg, 'receiver_kind': 'Card',
                'arg_ptr': reg + '/args/0'}, 'e2'),
            view['index'], {})
        self.assertEqual(row['status'], 'agrees', row)

    def test_grant_refs_are_checked(self):
        source = ('function s.f(c)\n'
                  ' local e1=Effect.CreateEffect(c)\n'
                  ' e1:SetType(EFFECT_TYPE_SINGLE)\n'
                  ' local e3=Effect.CreateEffect(c)\n'
                  ' e3:SetLabelObject(e1)\n'
                  ' c:RegisterEffect(e3)\n'
                  'end\n')
        view = fpc.load_view(source)
        creation = '/functions/s.f/body/body/0/values/0'
        assembly = ['script/x.lua#/functions/s.f/body/body/1/expr#O-DECL-ATTR']
        grant = '/functions/s.f/body/body/3/expr'
        by_id = {assembly[0]: {'id': assembly[0],
                               'obligation': 'O-DECL-ATTR',
                               'representations': [{'payload': {
                                   'effect_binding': creation}}]}}
        row = rr.check_registration(
            'script/x.lua', record(creation, assembly, None, 'e1',
                                   grant_refs=[grant]),
            view['index'], by_id)
        self.assertEqual(row['status'], 'agrees', row)
        bad = rr.check_registration(
            'script/x.lua', record(creation, assembly, None, 'e1',
                                   grant_refs=['/functions/s.f/body/body/0/expr']),
            view['index'], by_id)
        self.assertEqual(bad['status'], 'grant_ref_unresolved')


if __name__ == '__main__':
    unittest.main()
