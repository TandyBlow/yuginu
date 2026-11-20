# ③ 完成率台账（ledger）

- zip 哈希：`daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef`；wall_seconds：98.75；workers：8

## 数字卡（kind=card）

- 文件数：13221（complete 13145 = 99.43%，partial 76 = 0.57%，fail 0）
- unexplained 合计：76；rt_det 合计：286906

## 公共库（kind=lib）

- 文件数：3（complete 3 = 100.0%，partial 0 = 0.0%，fail 0）
- unexplained 合计：0；rt_det 合计：941

## 汇总（card+lib）

- 文件数：13224（complete 13148 = 99.43%，partial 76 = 0.57%，fail 0）
- unexplained 合计：76；rt_det 合计：287847

## unexplained 分类（JSON unexplained.code）

- lib_created_effect：76
- unresolved_register：0
- TSV 的 code 与 unexplained_ids 逐项对应，以分号分隔。
- 定位：@handler 后缀结合 functions 表；无后缀是 initial_effect 体，不是顶层 chunk。

- 缺口所在函数：s.initial_effect 33 / c10928224.initial_effect 1 / c14735698.initial_effect 1 / c16310544.initial_effect 1 / c20665527.initial_effect 1 / c22420202.initial_effect 1 / c23160024.initial_effect 1 / c23732205.initial_effect 1 / c24269961.initial_effect 1 / c25726386.initial_effect 1 / c28715905.initial_effect 1 / c29537493.initial_effect 1 / c30312361.operation 1 / c33543890.initial_effect 1 / c35871958.initial_effect 1 / c43266605.initial_effect 1 / c43534808.initial_effect 1 / c49352945.initial_effect 1 / c5205146.initial_effect 1 / c53309998.initial_effect 1 / c54700519.initial_effect 1 / c55936191.initial_effect 1 / c58153103.regop 1 / c60037599.initial_effect 1 / c60921537.initial_effect 1 / c63233638.initial_effect 1 / c77202120.initial_effect 1 / c7850740.initial_effect 1 / c78512663.initial_effect 1 / c78990927.initial_effect 1 / c81108658.initial_effect 1 / c81321206.initial_effect 1 / c84388461.initial_effect 1 / c8571567.initial_effect 1 / c86758915.initial_effect 1 / c8736823.initial_effect 1 / c93454062.initial_effect 1 / c94142993.initial_effect 1 / c94693857.initial_effect 1 / c95612049.initial_effect 1 / c96026108.initial_effect 1 / c97148796.initial_effect 1 / c97211663.initial_effect 1 / c99628747.initial_effect 1

## partial 卡完成度（按 unexplained 数分桶）

- 1：76 / 2：0 / 3-5：0 / >5：0

## rt_det 密度（card）

- 合计 286906；均值 21.7；中位 20
- 0：248 / 1-20：6653 / 21-100：6320 / 101-500：0 / >500：0
