# ①-2 结构统计（解析成功 13222 文件）

> 生成命令：`python -m script_model.cli inventory --zip D:/software/MDPro3/Data/script.zip --db D:\others\yuginu\script_model\_out\inventory.sqlite3 && python -m script_model.cli report --db D:\others\yuginu\script_model\_out\inventory.sqlite3`

> 运行元数据：{'files': '13222', 'parse_ok': '13222', 'parse_seconds': '594.18', 'analyze_seconds': '53.84', 'wall_seconds': '82.43', 'workers': '8'}

## 命名空间调用面（calls，Top 40 / 全部见 sqlite）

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

## 方法调用面（methods，Top 40）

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

## Set* 三类分类（接收者=效果变量）

- attr_set：24930
- func_arg_other：96654
- handler_slot：58086
- unknown：44464

### SetValue 首参参数类型

- expression：470
- integer：2878
- name_ref：5201
- other：779

### 处理函数槽位（SetCondition/SetCost/SetTarget/SetOperation）

- SetCondition：12705
- SetCost：5188
- SetOperation：21072
- SetTarget：19121

## Effect 对象生命周期

- clone：2
- create：35476
- global_effect：0
- register：35544

## 函数与 chk 形态

- chk0_if：21233
- chkc_if：5840
- funcs_with_chk：21700
- anon：57
- defs：93309
- vararg_defs：0

## 控制流与表达式形态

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

## 关键结构出现文件数（files_affected）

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
- vararg_defs：0
- vararg_use：7

## 状态读写相关调用（calls 静态 + methods 方法两口径）

- Duel.GetChainInfo：2342
- Duel.SetTargetPlayer：976
- Duel.SetTargetParam：928
- Duel.GetFirstTarget：5125
- Duel.SetOperationInfo：16648
- Duel.RegisterEffect：2839
- GetFirstTarget：1
- IsRelateToEffect：10142
- GetLabel：2514
- SetLabel：2870
- GetLabelObject：2566
- SetLabelObject：2009
- SetReset：8271
- SetHintTiming：1976
- SetDescription：13936

### SetValue 三参数类型备注

- 本语料卡片脚本中 SetValue(function)/SetValue(boolean) 为 0 次；函数与布尔形态由公共库内部使用（如 SetValue(function)），V2 仍须支持三态。

