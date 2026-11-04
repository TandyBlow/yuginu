"""Explicit source-routine/clause reviews of the 116 residual operation cards.

These are local correspondences; generated handlers, bounds and eligibility stay separate.
The IDs and clause choices below were reviewed against frozen raw text and source functions.
"""
from ..common import dumps

REVIEW = '''
41546 1.1 selected
613013 1.2 negate_effect
847915 1.1 self_trigger
2254222 2.1 two_pendulum_cards
2547033 1.2 negate_effect
3574681 1.1 linked_leave
3682106 1.1 selected
4081825 1.1 delayed
4266839 1.1 script_equip_failure
5255013 1.3 self_trigger
5703682 1.1 delayed_mass
6733059 1.1 selected
7782069 1.1 variable_targets
8505920 1.1 negate_effect
11961740 1.1 timed_self
12157563 1.1 delayed
13662809 1.1 variable_targets
15155568 1.2 negate_effect
15286412 1.1 selected
15317640 1.1 self_trigger
15545291 raw prefix_lost
16516630 1.1 battle_other
16556849 1.1 selected
16780318 1.1 conditional_mass
17449108 1.1 destroy_to_removed
17810268 1.1 selected
17954937 1.1 negate_effect
18378582 raw prefix_lost
18444733 1.2 selected
18585765 1.1 iterative_mass
19406822 1.1 adjust_duplicates
21570001 1.1 selected
21887179 1.1 battle_other
22211622 1.1 handler_and_target
23689697 1.1 variable_targets
24696097 1.2 negate_effect
25231813 1.1 replace_self
26585784 1.1 delayed
29401950 1.1 destroy_to_removed
29616929 1.1 negate_effect
30303854 1.2 selected
30539496 1.1 two_hand_field
31222701 1.1 pendulum_mass
32298781 1.1 delayed_mass
33302589 1.2 negate_effect
33875961 1.1 variable_targets
37007105 1.1 target_then_optional_other
38049934 1.1 variable_selection
38265153 raw prefix_lost
38296564 1.1 linked_leave_both_directions
38572779 1.2 delayed
39980304 1.1 delayed
41493640 raw prefix_lost
42868711 1.1 script_negate_destroy
43011492 1.1 conditional_destroy_destination
43318266 1.1 selected
45464587 1.1 variable_targets
46708514 1.2 negate_effect
47195442 1.2 conditional_mass
47295267 1.1 delayed_handler_context
47404795 raw prefix_lost
48183890 1.4 split_optional_clause
49158617 raw prefix_lost
50427388 1.1 filtered_mass
50546029 1.3 negate_effect
52904476 1.1 hand_destruction_then_revive
53569894 1.1 named_destroy_to_removed
53829527 1.2 variable_targets
54175023 1.1 self_trigger
54289683 1.1 delegated_option
54399598 raw prefix_lost
55125728 1.3 negate_effect
55878038 1.3 attribute_branch_selection
56920308 1.1 battle_other
58374502 1.1 negate_effect
58884063 1.1 target_then_optional_adjacent
59258334 1.1 self_trigger
59374259 1.1 destruction_or_banish
60621361 1.1 self_trigger
65959844 1.3 selected
67030233 1.1 battle_mass
67038874 1.1 selected
67048711 1.1 rule_destruction
67322708 1.2 selected
67949763 1.1 linked_token_mass
70284332 1.1 self_trigger
71340250 1.2 delayed
71344451 1.1 conditional_mass
71459017 1.3 conditional_self
72029628 1.1 delayed
75294187 1.1 selected
79718768 1.1 self_trigger
79965360 1.1 battle_other
81128478 1.1 selected
81794107 1.1 conditional_self
82321037 1.1 two_hand_field
84054556 1.2 equip_target_then_revive
85684223 1.1 self_trigger
86289475 1.1 hand_field_then_revive
86361354 1.1 filtered_mass
87669904 raw prefix_lost
88307361 1.2 negate_effect
89792713 1.1 selected
90452877 1.1 selected
90642597 1.1 selected
91148083 1.1 delayed
92565383 1.3 negate_effect
93353691 1.1 battle_other
94113093 raw suffix_lost
94160895 1.1 two_hand_field
95095116 1.1 negate_effect
95245571 1.1 conditional_destroy_destination
95937545 1.3 selected
96004535 raw optional_suffix_lost
96746083 1.1 two_hand_field
99162522 1.1 selected
'''
REVIEWS = {int(cid): (group, kind) for cid, group, kind in map(str.split, REVIEW.strip().splitlines())}


def review(card, evidence):
    cid = card['card_id']
    group, kind = REVIEWS[cid]
    trace = evidence['text_trace']['effects']
    selected = [e for e in trace if f'{e["row"]}.{e["effect_id"]}' == group]
    assert group == 'raw' or len(selected) == 1, cid
    status = ('raw_clause_correspondence_parsed_ownership_missing' if group == 'raw' else
              'script_branch_not_explicit_in_text' if kind.startswith('script_') else
              'delegated_option_not_ordinary_destroy_clause' if kind == 'delegated_option' else
              'local_clause_correspondence_reviewed')
    return {'card_id': cid, 'card_name': card['raw']['card_name'], 'review_kind': kind,
            'text_group': group, 'text_context': dumps(selected), 'raw_text': card['text']['raw_text'],
            'status': status, 'grade': 'A', 'grade_scope': 'direct_source_destroy_fact_only',
            'source_functions': dumps(sorted({f['function'] for f in evidence['lua_facts']})),
            'source_facts': dumps([f['fact_id'] for f in evidence['lua_facts']]),
            'source_sha256': card['script_sha256'], 'instance_sha256': card['instance_sha256'],
            'ownership_limit': 'Clause/routine correspondence only; callbacks registered inside operations, grants, labels and clones require causal registration proof.',
            'field_limit': 'Event eligibility, count keys, nested filters and execution multiplicity are not certified by this review.',
            'whole_effect_equivalent': None}
