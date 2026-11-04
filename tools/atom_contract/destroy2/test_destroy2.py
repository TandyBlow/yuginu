"""Negative tests for scoped binding claims and native registration observations."""
import unittest
from ..lua_evidence import walk
from .bindings import source_safe
from .flow import context, required_calls
from .observed import callback_matches, effects, schedule
from .reviews116 import REVIEWS


def call(api, args=()):
    return {'node': 'Call', 'callee': {'node': 'Field', 'obj': {'node': 'Name', 'id': 'Duel'},
                                    'name': api}, 'args': list(args)}


class TestDestroy2(unittest.TestCase):
    def test_or_does_not_prove_negation(self):
        negate = call('NegateEffect', [{'node': 'Name', 'id': 'ev'}])
        self.assertEqual(required_calls({'node': 'BinOp', 'op': 'or', 'lhs': negate, 'rhs': call('Other')}), [])
        self.assertEqual(required_calls({'node': 'BinOp', 'op': 'and', 'lhs': negate, 'rhs': call('Other')})[0][0], 'Duel.NegateEffect')

    def test_short_circuit_context(self):
        body = {'node': 'BinOp', 'op': 'or', 'lhs': call('Left'), 'rhs': call('Destroy')}
        ctx = context(body, '$.rhs')
        self.assertFalse(ctx['short_circuit_operands'][0]['required_truth'])

    def test_previous_exit_is_retained_not_solved(self):
        body = {'node': 'Block', 'body': [{'node': 'IfStep', 'branches': [
            {'cond': call('Blocked'), 'body': {'node': 'Block', 'body': [{'node': 'ReturnStep'}]}}]},
            {'node': 'ExprStep', 'expr': call('Destroy')}]}
        ctx = context(body, '$.body[1].expr')
        self.assertEqual(len(ctx['preceding_exit_candidates']), 1)
        self.assertEqual(ctx['early_return_semantics'], 'not_solved')

    def test_event_group_reassignment_rejects_binding(self):
        definition = {'params': ['e', 'tp', 'eg', 'ep', 'ev'], 'body': {'node': 'Assign',
            'targets': [{'node': 'Name', 'id': 'eg'}], 'values': [call('GetFieldGroup')]}}
        self.assertFalse(source_safe(definition))

    def test_mass_group_mutation_is_not_whole_population(self):
        definition = {'params': ['e', 'tp', 'eg', 'ep', 'ev'], 'body': {
            'node': 'Invoke', 'obj': {'node': 'Name', 'id': 'g'}, 'method': 'Sub', 'args': []}}
        self.assertFalse(source_safe(definition, mass=True))

    def test_mass_external_helper_may_mutate_group(self):
        definition = {'params': ['e', 'tp', 'eg', 'ep', 'ev'], 'body': {'node': 'Call',
            'callee': {'node': 'Name', 'id': 'mutate'}, 'args': [{'node': 'Name', 'id': 'g'}]}}
        self.assertFalse(source_safe(definition, mass=True))

    def test_cost_reason_in_operation_is_separate(self):
        f = {'mode': 'call', 'call_chain': [], 'slot': 'operation', 'api': 'Duel.Destroy',
             'args': [{'node': 'Name', 'id': 'g'}, {'node': 'ConstRef', 'name': 'REASON_COST'}]}
        self.assertEqual(schedule(f), 'operation_cost_reason')
        f['args'].reverse()
        self.assertEqual(schedule(f), 'operation_call_path')

    def test_reference_does_not_execute_operation(self):
        f = {'mode': 'call', 'call_chain': [{'edge_mode': 'reference'}], 'slot': 'operation'}
        self.assertEqual(schedule(f), 'deferred_callback_reference')
        self.assertEqual(callback_matches(f, [], 1), [])

    def test_created_effect_is_not_registered_effect(self):
        ref = {'kind': 'effect', 'ref': 1}
        row = {'events': [{'name': 'assembled.effect', 'args': [ref, None, None, 1, 2, 0, 0]},
                          {'name': 'assembled.callback', 'args': [ref, 'Operation', ['c1.op']]}]}
        observed = effects(row)
        self.assertEqual(observed[0]['registered_to'], [])

    def test_reused_callback_retains_all_candidates(self):
        f = {'root': 's.op', 'slot': 'operation', 'call_chain': []}
        observed = [{'callbacks': {'operation': ['c1.op']}, 'runtime_ref': i} for i in [1, 2]]
        self.assertEqual(len(callback_matches(f, observed, 1)), 2)

    def test_explicit_reviews_preserve_missing_and_special_clauses(self):
        self.assertEqual(len(REVIEWS), 116)
        self.assertEqual(REVIEWS[2254222], ('2.1', 'two_pendulum_cards'))
        self.assertEqual(REVIEWS[15545291][0], 'raw')
        self.assertEqual(REVIEWS[4266839][1], 'script_equip_failure')
        self.assertEqual(REVIEWS[67048711][1], 'rule_destruction')


if __name__ == '__main__':
    unittest.main()
