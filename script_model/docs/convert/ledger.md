# ③ 完成率台账（ledger）

- zip 哈希：`daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef`；wall_seconds：22.19；workers：16

## 数字卡（kind=card）

- 文件数：13221（complete 10913 = 82.54%，partial 2308 = 17.46%，fail 0）
- unexplained 合计：2986；rt_det 合计：286811

## 公共库（kind=lib）

- 文件数：3（complete 3 = 100.0%，partial 0 = 0.0%，fail 0）
- unexplained 合计：0；rt_det 合计：941

## 汇总（card+lib）

- 文件数：13224（complete 10916 = 82.55%，partial 2308 = 17.45%，fail 0）
- unexplained 合计：2986；rt_det 合计：287752

## unexplained 分类

- register：2910（顶层 1983 / 处理函数 927）
- 处理函数槽位分布：activate 209 / operation 162 / spop 105 / atkop 75 / cost 28 / scop 23 / thop 22 / indop 21 / adop 21 / disop 18 / limop 13 / eqop 11 / regop 10 / ctop 10 / desop 9 / sumop 9 / tkop 9 / negop 8 / tgop 7 / lvop 7 / sucop 5 / effop 5 / tokenop 5 / spcop 4 / ntop 4 / damop 4 / cdop 4 / rmop 3 / posop 3 / atop 3 / retreg 3 / RegisterMergedEvent_ToSingleCard_AddOperation 3 / sumsuc 3 / xyzop 3 / valcheck 3 / drop 3 / nsop 3 / spcost 3 / reg 3 / mvop 2 / spop2 2 / efop 2 / rmcost 2 / op 2 / setop 2 / spfilter2 2 / tdop 2 / sptg 2 / cpop 2 / hlpop 2 / swop 2 / gspop 2 / thop1 2 / dop 2 / tknop 2 / eqsop 1 / cedop 1 / lkop 1 / coinop1 1 / summon 1 / operation2 1 / repop 1 / adchange 1 / actop1 1 / ddop 1 / immop 1 / zaop 1 / counterop 1 / sunthfilter 1 / chop 1 / daop 1 / dectg 1 / epop 1 / adop1 1 / adop2 1 / cgop 1 / valop 1 / atkop1 1 / atkop2 1 / reop1 1 / btop 1 / fsop 1 / rdop 1 / actop 1 / protop 1 / disop1 1 / statop 1 / thcost 1 / op1 1 / coinop 1 / pnop 1 / rsop 1 / matcheck 1 / zsop 1 / counter 1 / inop 1 / opetation 1 / cnop 1 / gsop 1 / addown 1 / indesop 1 / checkop 1 / pop 1 / lsop 1 / copyop 1 / raatop 1
- effect_var：74
- other：2
  - `script/c30312361.lua`：`e1@operation`
  - `script/c58153103.lua`：`e1@regop`

## partial 卡完成度（按 unexplained 数分桶）

- 1：1817 / 2：378 / 3-5：103 / >5：10

## rt_det 密度（card）

- 合计 286811；均值 21.69；中位 20
- 0：248 / 1-20：6654 / 21-100：6319 / 101-500：0 / >500：0
