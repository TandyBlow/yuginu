"""Manual route-to-clause ownership reviews of two-candidate unresolved cards.

Each entry narrows one operation-path Duel.Destroy route to the text effect group
whose clause the reviewed source routine implements. Clause correspondence only:
generated handlers, selection bounds, eligibility and the eight field contracts
stay separately audited. Cards where both candidate groups plausibly derive from
one parser-split clause, or where one runtime branch serves two clauses, are
deliberately absent (SKIPPED) and stay unresolved.
"""
REVIEWS = '''
1764972 1.1 delayed
5861892 1.3 negate_effect
5973663 1.3 selected
6728559 1.4 filtered_mass
7852509 1.2 selected
10669138 1.1 opponent_field_mass
10875327 1.5 conditional_mass
12289247 2.1 self_destroy_then_pendulum
14553285 1.1 conditional_mass
18634367 1.1 self_destroy_then_revive
18897163 1.3 variable_targets
20281581 1.1 selected
22011689 1.3 selected
25072579 1.2 variable_targets
27015862 1.2 selected
28373620 1.2 selected
31241087 1.1 select2_destroy_then_self_ss
33212663 1.4 filtered_mass
33280639 1.1 delayed
33900648 1.4 selected
34379489 1.1 replace_self
34481518 1.2 selected
37115575 1.4 conditional_mass
40139997 1.1 conditional_mass
40634253 1.1 variable_targets
42427230 1.1 variable_targets
48736598 1.2 selected
49407319 1.2 self_trigger
58132856 1.1 selected
61374414 1.3 delayed
66518509 1.2 selected
67159705 1.3 selected
67745632 1.1 target_then_optional_other
69529567 1.1 conditional_self
76794549 2.1 self_destroy_then_pendulum
'''
OWNERSHIP = {int(cid): tuple(map(int, group.split('.')))
             for cid, group, _ in map(str.split, REVIEWS.strip().splitlines())}

# Round four onward: per-fact ownership for multi-route cards. Key is (card_id, fact_id) —
# unique per ledger row, so same-span branch pairs bind independently and (card_id, span) is
# provably non-injective (110 duplicate spans over 107 cards; 5133471's two facts share span 40).
# META keeps (span, function) for review traceability; the round verify cross-checks META against
# the ledger so stale entries fail loudly.
ROUTES = '''
35699 D35699.0 86 c35699.desop 1.1
35699 D35699.1 104 c35699.spop 1.2
1580833 D1580833.0 39 c1580833.repop 2.1
1580833 D1580833.1 59 c1580833.desop 1.1
1953925 D1953925.0 55 c1953925.disop 1.1
1953925 D1953925.1 81 c1953925.desop 1.3
2196767 D2196767.0 22 c2196767.desop 1.1
2196767 D2196767.1 29 c2196767.desop 1.3
2526224 D2526224.0 48 s.spsop 1.1
2526224 D2526224.1 73 s.spop 1.2
2572890 D2572890.0 41 c2572890.activate1 1.2
3611830 D3611830.0 88 c3611830.desop 2.1
3611830 D3611830.1 116 c3611830.negop 1.1
3743515 D3743515.0 47 s.desop 1.1
3743515 D3743515.1 76 s.atkop 1.2
8540986 D8540986.0 68 s.desop 1.1
8540986 D8540986.1 90 s.desop2 1.3
9888196 D9888196.0 63 c9888196.desop1 1.1
9888196 D9888196.1 83 c9888196.desop2 1.2
10266279 D10266279.0 60 s.drop 2.1
10266279 D10266279.1 92 s.spop 1.2
11232355 D11232355.0 44 c11232355.desop 1.1
11232355 D11232355.1 60 c11232355.sdop 1.2
12670770 D12670770.2 89 c12670770.sdesop 1.1
12670770 D12670770.1 134 c12670770.spop 1.3
13331639 D13331639.0 108 c13331639.ddop 2.2
13331639 D13331639.1 119 c13331639.desop 1.2
14756848 D14756848.0 87 c14756848.desop 1.2
14756848 D14756848.1 100 c14756848.desop 1.3
14934922 D14934922.0 71 c14934922.activate 1.1
14934922 D14934922.1 80 c14934922.activate 1.2
15308295 D15308295.0 72 c15308295.ctop 2.1
15308295 D15308295.1 101 c15308295.desop 1.3
16313112 D16313112.0 40 c16313112.desop 1.1
16313112 D16313112.2 92 c16313112.desop2 1.2
17151328 D17151328.0 67 s.desop 1.1
17151328 D17151328.1 72 s.desop 1.2
17473466 D17473466.0 53 s.negop 2.1
17473466 D17473466.1 77 s.spop 1.2
# round five: 3493058 re-judged by content (quantity is the discriminator; the third bullet's
# SELF_LP_DAMAGE atom pins eid3, so eid1/eid2 are the two destroy bullets in text order)
3493058 D3493058.0 30 c3493058.activate 1.2
3493058 D3493058.1 35 c3493058.activate 1.1
# round five tranche: same-shape two-route/two-group cards (closed_set residual), reviewed
# against frozen raw text + source functions; 19688343 is the first same-span pair bound via
# fact-level keys (call order within one effect); 30118200 skipped (shared handler, needs
# registration-order proof)
17760003 D17760003.2 113 c17760003.operation2 1.2
17760003 D17760003.3 130 c17760003.operation3 1.3
18621798 D18621798.0 47 c18621798.negop 1.1
18621798 D18621798.2 109 c18621798.desop 1.2
19025379 D19025379.0 49 c19025379.desop1 1.1
19025379 D19025379.1 55 c19025379.desop2 1.2
19688343 D19688343.0 39 c19688343.activate 1.2
19688343 D19688343.1 39 c19688343.activate 1.1
22866836 D22866836.0 50 c22866836.operation1 1.1
22866836 D22866836.1 77 c22866836.operation2 1.2
23213239 D23213239.0 50 c23213239.bdop 1.1
23213239 D23213239.1 70 c23213239.desop 1.2
24070330 D24070330.0 93 c24070330.pdop 2.2
24070330 D24070330.1 109 c24070330.desop 1.2
24487411 D24487411.0 35 c24487411.desop1 1.1
24487411 D24487411.1 57 c24487411.desop2 1.2
24878656 D24878656.0 66 s.desop 1.2
24878656 D24878656.1 91 s.dmop 1.3
25857977 D25857977.0 54 c25857977.spop 1.2
25857977 D25857977.2 133 c25857977.desop 2.1
27782503 D27782503.0 38 c27782503.desop 1.1
27782503 D27782503.1 60 c27782503.desrepop 1.2
28265983 D28265983.0 51 c28265983.desop1 1.1
28265983 D28265983.1 84 c28265983.desop2 1.2
28423537 D28423537.1 85 c28423537.desop 1.4
28423537 D28423537.2 64 c28423537.tgop 1.2
32442017 D32442017.0 58 s.thop 1.1
32442017 D32442017.1 103 s.desop 1.2
37491810 D37491810.0 59 c37491810.despop 2.1
37491810 D37491810.1 82 c37491810.desmop 1.1
'''
OWNERSHIP_ROUTES = {}
OWNERSHIP_ROUTE_META = {}
for _line in ROUTES.strip().splitlines():
    if _line.startswith('#'):
        continue
    _cid, _fid, _span, _fn, _group = _line.split()
    OWNERSHIP_ROUTES[(int(_cid), _fid)] = tuple(map(int, _group.split('.')))
    OWNERSHIP_ROUTE_META[(int(_cid), _fid)] = (int(_span), _fn)

SKIPPED = {
    31386180: 'parser_split_both_groups_from_clause_2',
    38007649: 'parser_split_identical_scopes_both_groups',
    70355994: 'parser_split_clause_2_fragments_with_clause_1_noise',
    72162751: 'parser_split_both_groups_empty_scopes',
    72427512: 'parser_split_action_fragments_across_same_effect_groups',
    62892347: 'runtime_coin_branch_serves_both_clauses',
    70488851: 'runtime_label_branch_serves_both_clauses',
    5133471: 'shared_handler_across_two_effects_shape_identical_groups',
    30118200: 'shared_handler_across_two_effects_needs_effect_attribution',
}
