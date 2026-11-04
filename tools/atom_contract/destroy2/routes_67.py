"""ROUTES 表按轮次分文件：round-6 行（同形批首批 16 卡）。后续轮次行续加在本文件。"""
ENTRIES_RAW = '''
# round six tranche: 17 cards / 34 routes of the same-shape cohort (closed_set residual);
# 38275183 and 39109382 skipped (shared handler across two bullet options / effects,
# registration-order proof required)
37818794 D37818794.0 82 c37818794.desop 1.2 $.body[2].branches[0].body.body[3].branches[0].cond.lhs
37818794 D37818794.1 105 c37818794.disop 1.3 $.body[1].branches[0].cond.lhs.lhs.rhs.lhs
38459905 D38459905.0 45 c38459905.activate 1.1 $.body[1].branches[0].body.body[5].expr
38459905 D38459905.1 65 c38459905.spop 1.2 $.body[1].branches[0].cond.rhs.lhs
39853199 D39853199.0 54 c39853199.desop1 1.1 $.body[1].branches[0].body.body[0].expr
39853199 D39853199.1 70 c39853199.desop2 1.2 $.body[1].branches[0].body.body[0].expr
42776855 D42776855.0 75 c42776855.atkop 1.2 $.body[5].branches[0].cond.lhs.rhs.lhs
42776855 D42776855.1 89 c42776855.desop2 1.3 $.body[0].expr
44052074 D44052074.0 46 c44052074.spop 1.1 $.body[1].branches[0].cond.rhs.lhs
44052074 D44052074.1 74 c44052074.tkop 1.2 $.body[1].branches[0].cond.rhs.lhs
44822037 D44822037.0 66 c44822037.disop 1.2 $.body[1].expr
44822037 D44822037.1 76 c44822037.desop 1.3 $.body[1].branches[0].body.body[0].expr
45533023 D45533023.0 51 c45533023.desop1 1.2 $.body[1].branches[0].body.body[0].expr
45533023 D45533023.1 69 c45533023.desop2 1.3 $.body[1].values[0]
# 47363932 锚为完整选择链：spop1 选 (LOCATION_ONFIELD, 0)、spop2 选双方 LOCATION_ONFIELD，
# 再由墓地复活/卡组特召辅助区分；旧组 (1,2) 另有一条触发条件误发的 DESTROY 原子——绑定只证
# 破坏动作子句对应，不连带认可组内全部原子。
47363932 D47363932.0 55 c47363932.spop1 1.1 $.body[1].branches[0].body.body[2].branches[0].body.body[2].expr
47363932 D47363932.1 82 c47363932.spop2 1.2 $.body[3].branches[0].body.body[2].branches[0].body.body[2].expr
47766694 D47766694.0 36 c47766694.activate 1.1 $.body[1].branches[0].cond.rhs.lhs
47766694 D47766694.1 65 c47766694.desop 1.2 $.body[1].branches[0].body.body[0].expr
48461764 D48461764.0 52 c48461764.atkop 2.1 $.body[4].branches[0].body.body[7].expr
48461764 D48461764.1 68 c48461764.desop 1.1 $.body[1].branches[0].body.body[0].expr
49181828 D49181828.0 45 s.spop 1.1 $.body[2].branches[0].cond.rhs.lhs
49181828 D49181828.1 71 s.desop 1.2 $.body[1].branches[0].cond.lhs.lhs.lhs.lhs.lhs.rhs.lhs
51028231 D51028231.0 60 c51028231.repop 2.1 $.body[0].expr
51028231 D51028231.1 102 c51028231.desop 1.3 $.body[1].branches[0].body.body[0].expr
51497409 D51497409.0 45 c51497409.ddop 1.1 $.body[1].branches[0].cond.rhs.lhs
51497409 D51497409.2 74 c51497409.desop 1.2 $.body[2].branches[0].cond.rhs.lhs
51782995 D51782995.0 49 c51782995.spop 1.1 $.body[3].branches[0].cond.lhs
51782995 D51782995.1 87 c51782995.desop 1.2 $.body[2].branches[0].body.body[0].expr
52711246 D52711246.0 56 c52711246.operation 1.3 $.body[7].branches[0].body.body[4].branches[0].body.body[4].expr
52711246 D52711246.1 63 c52711246.operation 1.4 $.body[7].branches[0].body.body[5].branches[0].body.body[4].expr
55749927 D55749927.0 67 c55749927.activate 1.1 $.body[1].branches[0].body.body[4].branches[0].body.body[4].expr
55749927 D55749927.1 75 c55749927.activate 1.2 $.body[1].orelse.body[3].branches[0].body.body[1].branches[0].cond.lhs
# round seven tranche: 17 cards / 34 routes (closed_set residual continuation);
# 68077936 skipped (shared handler across two effects, registration-order proof required)
56322832 D56322832.0 73 s.negop 2.2 $.body[0].branches[0].body.body[2].branches[0].body.body[1].expr
56322832 D56322832.1 104 s.desop 1.2 $.body[1].branches[0].body.body[0].expr
57624336 D57624336.0 42 c57624336.desop1 2.1 $.body[1].branches[0].body.body[0].expr
57624336 D57624336.1 59 c57624336.desop2 1.1 $.body[1].branches[0].body.body[0].expr
57793869 D57793869.0 74 c57793869.erasop 1.4 $.body[1].expr
57793869 D57793869.1 81 c57793869.desop 1.3 $.body[0].expr
58153103 D58153103.2 87 c58153103.desop 1.4 $.body[2].branches[0].cond.lhs.lhs.rhs.lhs
58153103 D58153103.3 104 c58153103.desop2 1.5 $.body[1].expr
58672736 D58672736.0 64 c58672736.desop 1.3 $.body[1].branches[0].body.body[0].expr
58672736 D58672736.1 85 c58672736.repop 1.4 $.body[2].expr
59712426 D59712426.0 75 s.odesop 1.2 $.body[1].branches[0].cond.rhs.lhs
59712426 D59712426.1 88 s.fdesop 1.3 $.body[1].expr
61465001 D61465001.0 91 c61465001.desop1 1.3 $.body[3].branches[0].body.body[0].branches[0].cond.lhs.lhs.lhs.lhs
61465001 D61465001.1 124 c61465001.desop2 1.4 $.body[1].branches[0].body.body[0].expr
# 61529473 边界：组 (1,1) 的唯一去除原子即 ordinal5 的 DESTROY_MASS（源自减半子句），
# 不视为该 MASS 原子已对应——绑定只证①「那张卡破坏」的原文子句对应。
61529473 D61529473.0 70 c61529473.atkop 1.1 $.body[2].branches[0].cond.rhs.lhs
61529473 D61529473.1 120 c61529473.desop 1.3 $.body[1].branches[0].body.body[0].expr
64182380 D64182380.0 54 s.dmop 1.1 $.body[1].expr
64182380 D64182380.1 71 s.dsop 1.2 $.body[2].branches[0].cond.lhs.lhs.rhs.lhs
64398890 D64398890.0 55 c64398890.desop 1.1 $.body[2].branches[0].body.body[0].expr
64398890 D64398890.1 77 c64398890.desrepop 1.2 $.body[2].expr
64867422 D64867422.0 89 c64867422.exop 1.1 $.body[1].branches[0].body.body[16].expr
64867422 D64867422.1 109 c64867422.desop 1.2 $.body[1].branches[0].body.body[0].expr
70117791 D70117791.0 39 s.desop 1.1 $.body[1].expr
70117791 D70117791.1 53 s.desop2 1.2 $.body[1].branches[0].cond.rhs.lhs
70569684 D70569684.0 39 c70569684.activate 1.1 $.body[5].values[0]
70569684 D70569684.1 60 c70569684.setop 1.2 $.body[2].branches[0].cond.lhs.lhs.rhs.lhs
70771599 D70771599.0 53 c70771599.desop 1.1 $.body[1].branches[0].body.body[0].expr
70771599 D70771599.1 72 c70771599.ddop 1.2 $.body[3].branches[0].cond.rhs.lhs
# 71801447 边界：组 (1,2) 实为 DESTROY_MASS + NEGATE_EFFECT_AND_DESTROY +
# NEGATE_ACTIVATION_AND_DESTROY 三种旧原子；局部绑定不代表三者全部语义成立。
71801447 D71801447.0 94 s.desop 2.2 $.body[1].branches[0].body.body[0].expr
71801447 D71801447.1 187 s.negop 1.2 $.body[2].expr
73193552 D73193552.0 92 c73193552.atkop 1.2 $.body[1].branches[0].body.body[0].expr
73193552 D73193552.1 114 c73193552.desrepop 1.3 $.body[2].expr
75180828 D75180828.0 79 c75180828.desop 1.1 $.body[3].expr
75180828 D75180828.2 119 c75180828.desop2 1.2 $.body[1].branches[0].body.body[0].expr
# round eight (同形收官): 17 cards / 34 routes;
# 99940363 skipped (shared handler across two effects with identical set-card targets,
# registration-order proof required)——同形双候选批至此残差归零
75775867 D75775867.0 47 c75775867.desop 1.1 $.body[1].branches[0].body.body[0].expr
75775867 D75775867.1 69 c75775867.repop 1.2 $.body[2].expr
76895648 D76895648.0 41 c76895648.operation 1.5 $.body[1].branches[4].body.body[2].expr
76895648 D76895648.1 43 c76895648.operation 1.6 $.body[1].branches[5].body.body[0].expr
78744660 D78744660.0 62 s.thop 1.1 $.body[2].branches[0].cond.lhs.lhs.rhs.lhs
78744660 D78744660.1 85 s.desop 2.1 $.body[2].branches[0].cond.lhs.lhs.lhs.lhs.lhs
78783557 D78783557.0 52 s.spop 1.1 $.body[1].branches[0].body.body[1].branches[0].cond.rhs.lhs
78783557 D78783557.1 83 s.desop 1.2 $.body[1].expr
82466274 D82466274.0 76 c82466274.desop1 1.2 $.body[1].branches[0].body.body[0].expr
82466274 D82466274.1 94 c82466274.desop2 1.3 $.body[1].branches[0].body.body[3].expr
87468732 D87468732.0 97 c87468732.desop 1.1 $.body[0].expr
87468732 D87468732.1 116 c87468732.tpop 1.3 $.body[2].branches[0].cond.rhs.lhs
88176533 D88176533.1 70 c88176533.spop2 1.2 $.body[3].branches[0].cond.lhs.rhs.lhs
88176533 D88176533.2 56 c88176533.desop 1.1 $.body[0].expr
89477759 D89477759.0 57 c89477759.desop1 1.1 $.body[2].branches[0].body.body[1].expr
89477759 D89477759.1 70 c89477759.desop2 1.2 $.body[1].branches[0].cond.lhs.lhs
89544521 D89544521.0 70 c89544521.spop 1.2 $.body[1].branches[0].cond.rhs.lhs
89544521 D89544521.1 99 c89544521.desop 1.3 $.body[1].branches[0].body.body[0].expr
89824842 D89824842.0 45 s.desop 1.1 $.body[1].branches[0].body.body[0].expr
89824842 D89824842.1 66 s.desop2 1.2 $.body[1].branches[0].body.body[0].expr
90397998 D90397998.0 55 c90397998.desop 1.1 $.body[2].branches[0].body.body[0].expr
90397998 D90397998.1 77 c90397998.desrepop 1.2 $.body[2].expr
# 92359409 边界：组 (1,3) 实为 DESTROY + NEGATE_EFFECT_AND_DESTROY 多原子组（沿 71801447 口径），
# 局部绑定不代表两者全部语义成立；(1,4) 为自破组。
92359409 D92359409.0 55 s.disop 1.3 $.body[0].branches[0].cond.rhs.lhs
92359409 D92359409.1 69 s.rmop 1.4 $.body[1].orelse.body[0].expr
92487128 D92487128.0 53 s.thop 1.2 $.body[3].branches[0].body.body[2].branches[0].body.body[1].expr
92487128 D92487128.1 102 s.spop 2.1 $.body[3].branches[0].body.body[1].branches[0].body.body[4].values[0]
# 93130021 边界：组 (1,3) 为多原子组（SS_TOKEN + SS_SELF_FROM_GY + DESTROY），SS_SELF_FROM_GY 系
# 衍生物特召误发；tokendesop 绑定（e6 由 XX03 创建并注册至衍生物，IsRelateToCard 断链即 REASON_RULE
# 状态性自坏）只证破坏子句对应，不代表组内特召原子成立。
93130021 D93130021.0 60 c93130021.operation 1.2 $.body[1].branches[0].body.body[1].branches[0].body.body[0].expr
93130021 D93130021.2 142 c93130021.tokendesop 1.3 $.body[0].expr
95519486 D95519486.0 37 c95519486.desop 1.1 $.body[1].branches[0].body.body[0].expr
95519486 D95519486.1 59 c95519486.desrepop 1.2 $.body[2].expr
97417863 D97417863.1 112 c97417863.spop 1.1 $.body[5].branches[0].cond.lhs.lhs
97417863 D97417863.2 85 c97417863.desop 2.1 $.body[1].expr
98462037 D98462037.0 46 c98462037.desop1 1.1 $.body[2].branches[0].cond.lhs.lhs.rhs.lhs
98462037 D98462037.1 70 c98462037.desop2 1.2 $.body[1].branches[0].body.body[0].expr
'''


def entries():
    out = []
    for _line in ENTRIES_RAW.strip().splitlines():
        if _line.startswith('#'):
            continue
        _cid, _fid, _span, _fn, _group, _jp = _line.split()
        out.append((int(_cid), _fid, int(_span), _fn, tuple(map(int, _group.split('.'))), _jp))
    return out
