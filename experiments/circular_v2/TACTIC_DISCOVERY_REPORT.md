# TACTIC_DISCOVERY_REPORT —— 自动战术发现与反事实验证

共分析 3 条真实胜利路线，耗时 0.66s。


## D1_A_zhanji_vs_yaosheng_seed7

- 路线步数=144；胜利事件=None；路线起手覆盖概率=0.4271
- [T1] normal_summon：`summon:c36521307:2:0`（斩机 圆武），反事实验证=True，替代胜出数=0/2，起手覆盖概率=0.3376
  - 替代 `summon:c20455229:2:2` → horizon
  - 替代 `summon:c86605184:2:4` → horizon
- [T2] extra_summon：`spsummon:c30342076:64:1`（连接解码员），反事实验证=True，替代胜出数=0/2，起手覆盖概率=0.0
  - 替代 `spsummon:c24842059:64:9` → horizon
  - 替代 `sset:c10045474:2:0` → horizon
- [T3] search：`activate:c79015062:8:1:d1264240992`（相连相系-协“艾”-），反事实验证=True，替代胜出数=0/2，起手覆盖概率=0.125
  - 替代 `activate:c57160136:8:2:d0` → horizon
  - 替代 `to_bp` → horizon
- [T4] deck_search：`select:c74652966@p1:1:0`（炽魂代码人），反事实验证=True，替代胜出数=0/2，起手覆盖概率=0.125
  - 替代 `select:c30118811@p1:1:1` → horizon
  - 替代 `select:c30118811@p1:1:2` → horizon

## D2_B_yaosheng_vs_zhanji_seed7

- 路线步数=125；胜利事件=None；路线起手覆盖概率=0.2372
- [T1] normal_summon：`summon:c12375297:2:4`（耀圣诗之狱神精），反事实验证=True，替代胜出数=0/2，起手覆盖概率=0.2372
  - 替代 `summon:c94145021:2:5` → horizon
  - 替代 `spsummon:c59581480:2:0` → horizon

## D3_C_r10_vs_zhanji_seed7

- 路线步数=95；胜利事件=None；路线起手覆盖概率=0.7418
- [T1] deck_search：`select:c13597785@p1:1:6`（耀圣之花诗 卢西娜），反事实验证=True，替代胜出数=0/2，起手覆盖概率=0.3376
  - 替代 `select:c12375297@p1:1:0` → horizon
  - 替代 `select:c12375297@p1:1:1` → horizon
- [T2] normal_summon：`summon:c42141493:2:1`（欢聚友伴·茸茸长尾山雀），反事实验证=True，替代胜出数=0/2，起手覆盖概率=0.3376
  - 替代 `reposition:c56651978:4:1` → horizon
  - 替代 `reposition:c13597785:4:2` → horizon
- [T3] search：`activate:c25661743:8:0:d410587888`（绝解的狱神门-忒耳弥努斯），反事实验证=True，替代胜出数=0/2，起手覆盖概率=0.3376
  - 替代 `activate:c13597785:4:2:d217564560` → horizon
  - 替代 `activate:c70488851:2:0:d1160` → horizon

## 覆盖概率演示

`coverage_opening_prob` 用组合数计算随机 5 张起手牌命中该战术关键卡至少 1 张的概率，用于后续卡组优化覆盖估计的演示；数据字段可在 `tactic_discovery.csv` 中消费。
