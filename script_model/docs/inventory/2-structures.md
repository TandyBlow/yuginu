# ①-2 结构统计（卡片脚本 13221 + 公共库 3）

> 生成命令：`python -m script_model.cli inventory --zip D:/software/MDPro3/Data/script.zip --db D:\others\yuginu\script_model\_out\inventory.sqlite3 && python -m script_model.cli report --zip D:/software/MDPro3/Data/script.zip --db D:\others\yuginu\script_model\_out\inventory.sqlite3`

> 运行元数据：{'build_zip_hash': 'daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef', 'files': '13224', 'card_files': '13221', 'lib_files': '3', 'parse_ok': '13224', 'parse_seconds': '782.87', 'analyze_seconds': '44.59', 'wall_seconds': '108.26', 'workers': '8', 'zip_hash_short': 'daeb84794eb19d31', 'build_complete': '1', 'schema_version': '2'}

> 计时口径：parse_seconds/analyze_seconds 为各 worker 分段耗时的跨进程累加（累计值，大于墙钟）；wall_seconds 为清点段（并行 parse+分类+入库）墙钟，不含 zip 读取与构建清空、报告生成、作业排队与启动；作业总耗时以调度器 Elapsed 为准。各轮同口径数值可不同，以本库元数据为准。
> 术语：Goto/Label=Lua 跳转语法；SetLabel/GetLabel=Effect 数值标签，两者无关。

## A. 卡片脚本（kind=card）

### 调用面（calls，Top 40）

| 名称 | 次数 |
|---|---|
| Effect.CreateEffect | 35476 |
| aux.Stringid | 17120 |
| Duel.SetOperationInfo | 16648 |
| Duel.Hint | 16489 |
| Duel.IsExistingMatchingCard | 11553 |
| Duel.GetLocationCount | 8537 |
| Duel.SelectMatchingCard | 6885 |
| Duel.SelectTarget | 5801 |
| Duel.IsExistingTarget | 5670 |
| Duel.GetMatchingGroup | 5444 |
| Duel.GetFirstTarget | 5125 |
| Duel.SpecialSummon | 5043 |
| Duel.SendtoHand | 3182 |
| Duel.Destroy | 2935 |
| Duel.RegisterEffect | 2839 |
| Duel.ConfirmCards | 2829 |
| Duel.SendtoGrave | 2534 |
| Duel.GetChainInfo | 2342 |
| Duel.BreakEffect | 2092 |
| GetID | 1965 |
| Duel.Remove | 1770 |
| aux.NecroValleyFilter | 1458 |
| Duel.GetFieldGroupCount | 1441 |
| Duel.GetTurnPlayer | 1380 |
| Duel.SelectYesNo | 1365 |
| Duel.GetAttacker | 1179 |
| Duel.IsPlayerAffectedByEffect | 1159 |
| bit.band | 1150 |
| Duel.Release | 1090 |
| Duel.GetCurrentPhase | 1083 |
| Duel.SetTargetPlayer | 976 |
| Duel.SendtoDeck | 950 |
| aux.AddCodeList | 938 |
| Duel.SetTargetParam | 928 |
| aux.FilterBoolFunction | 916 |
| Duel.GetAttackTarget | 916 |
| Duel.Damage | 909 |
| Duel.Draw | 891 |
| Duel.SelectOption | 859 |
| Duel.SpecialSummonStep | 857 |

### 方法调用面（methods，Top 40）

| 名称 | 次数 |
|---|---|
| SetType | 35565 |
| RegisterEffect | 35544 |
| SetCode | 33525 |
| GetHandler | 31320 |
| SetOperation | 21203 |
| SetTarget | 19639 |
| SetProperty | 18312 |
| SetCategory | 16186 |
| SetRange | 14521 |
| SetDescription | 13936 |
| SetCondition | 12909 |
| SetCountLimit | 11724 |
| IsRelateToEffect | 10142 |
| IsFaceup | 9760 |
| SetValue | 9669 |
| GetCount | 8580 |
| IsSetCard | 8487 |
| SetReset | 8271 |
| IsType | 7764 |
| IsLocation | 7638 |
| IsControler | 6269 |
| IsCanBeSpecialSummoned | 5666 |
| GetFirst | 5233 |
| SetCost | 5205 |
| SetTargetRange | 3604 |
| IsRace | 3604 |
| IsCode | 3352 |
| Clone | 3152 |
| IsAbleToHand | 3100 |
| IsExists | 2939 |
| SetLabel | 2870 |
| GetLabelObject | 2566 |
| EnableReviveLimit | 2558 |
| GetLabel | 2514 |
| Filter | 2186 |
| IsReason | 2080 |
| SetLabelObject | 2009 |
| SetHintTiming | 1976 |
| GetControler | 1833 |
| IsAttribute | 1726 |

### Set* 三类（接口含义口径，接收者=效果变量）

- attr_set：114707
- handler_slot：58404
- setvalue：9655
- unknown：44597

#### SetValue 首参参数类型（当次聚合实测，动态输出）

- expression：988
- integer：3264
- name_ref：5402
- other：1

#### 处理函数槽位

- SetCondition：12900
- SetCost：5192
- SetOperation：21128
- SetTarget：19184

### 未知接收者的 Set*（receiver_unknown，保留记录）

| 名称 | 次数 |
|---|---|
| SetLabel | 2069 |
| SetLabelObject | 871 |
| SetCategory | 543 |
| SetMaterial | 475 |
| SetProperty | 167 |
| SetUniqueOnField | 164 |
| SetCardTarget | 122 |
| SetStatus | 118 |
| SetTurnCounter | 86 |
| SetSPSummonOnce | 75 |
| SetOperation | 68 |
| SetCounterLimit | 35 |
| SetCountLimit | 31 |
| SetDescription | 22 |
| SetHint | 20 |
| SetFlagEffectLabel | 19 |
| SetType | 17 |
| SetValue | 14 |
| SetRange | 13 |
| SetCode | 12 |

### Effect 对象生命周期

- alias：51
- clone：2903
- create：35472
- global_effect：0
- register：35544

### 函数与 chk

- chk0_if：21237
- chkc_if：5846
- funcs_with_chk：21700
- anon：57
- defs：93309
- vararg_defs：7

### 控制流

- Break：41
- ElseIf：940
- Forin：374
- Fornum：253
- Goto：74
- If：63492
- Label：55
- Repeat：13
- While：772
- multi_assign：98
- multi_local：3227
- multi_return：61
- vararg_use：9

### 特殊结构出现文件数

- Break：31
- Forin：294
- Fornum：214
- Goto：54
- Label：54
- Repeat：13
- While：706
- anon：50
- multi_assign：83
- multi_local：2945
- multi_return：45
- vararg_defs：7
- vararg_use：7

### 状态读写相关调用（calls+methods 两口径合计）

- Duel.GetChainInfo：2342
- Duel.SetTargetPlayer：976
- Duel.SetTargetParam：928
- Duel.GetFirstTarget：5125
- Duel.SetOperationInfo：16648
- Duel.RegisterEffect：2839
- IsRelateToEffect：10142
- GetLabel：2514
- SetLabel：2870
- GetLabelObject：2566
- SetLabelObject：2009
- SetReset：8271
- SetHintTiming：1976
- SetDescription：13936
- Clone：3152

## B. 公共库（kind=lib，utility.lua+procedure.lua）

### 调用面（Top 20）

| 名称 | 次数 |
|---|---|
| Effect.CreateEffect | 47 |
| f | 41 |
| table.unpack | 36 |
| Duel.Hint | 31 |
| Group.CreateGroup | 25 |
| ipairs | 23 |
| Duel.GetMatchingGroup | 18 |
| type | 18 |
| Duel.SetOperationInfo | 18 |
| Duel.IsPlayerAffectedByEffect | 17 |
| Duel.RegisterEffect | 15 |
| Auxiliary.Next | 12 |
| Duel.GetLocationCountFromEx | 12 |
| Group.FromCards | 10 |
| Duel.SetSelectedCard | 10 |
| Auxiliary.AddCodeList | 10 |
| Duel.SendtoGrave | 9 |
| pairs | 9 |
| getmetatable | 9 |
| Auxiliary.MustMaterialCheck | 8 |

### 控制流与函数形态

- Break：8
- ElseIf：23
- Forin：44
- Fornum：11
- Goto：8
- If：536
- Label：3
- While：13
- multi_assign：3
- multi_local：15
- multi_return：6
- vararg_use：59
- anon：68
- defs：441
- vararg_defs：44

### aux 定义面

- 定义名总数：381（明细见 detail 导出）

## 汇总口径说明

- 缺口表（①-4）使用 card+lib 合并聚合；本文件 A/B 分列满足
  「分别输出卡片脚本和公共库统计」要求。

