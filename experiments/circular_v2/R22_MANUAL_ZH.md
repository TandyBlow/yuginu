# R22 中文操作手册

## 1. 这套东西做什么

从任意卡组 YDK + 规则/卡牌数据库出发，在封闭冷启动环境中：
1. 用真实 ocgcore 探索若干种子起手，收集获胜/失败轨迹；
2. 从轨迹稳定窗口自动抽局部战术 `t=(P,C,O,R,B,A)` 并去重；
3. 建资源约束超图；
4. 用资源超图规划致死/资源目标，交由真实引擎逐步执行，失败则分类反馈修复；
5. 输出 JSON/CSV 指标、中文报告与静态 HTML。

不读取 R7–R21 历史路线/手册/答案库；不修改 MDPro3 与冻结产物。

## 2. 目录与关键文件

- 代码：`experiments/circular_v2/r22/`
- 结果：`experiments/circular_v2/r22_results/`
- 冷启动缓存与 manifest：`experiments/circular_v2/r22_cache/coldstart/<deck_sha12>/`
- 第三卡组：`experiments/circular_v2/r22/decks/hero_third.ydk`
- 报告：`ROUND22_REPORT.md` 等（在 `experiments/circular_v2/`）
- 可视化：`r22_results/visual_zhanji.html`、`visual_yaosheng.html`、`visual_hero.html`（直接用浏览器打开，无需服务器/外网）

## 3. 命令行（在项目 worktree 根目录）

```bash
# 冷启动发现（20 个开发种子，每种子 250 节点/3.5s/4 workers）
python -m experiments.circular_v2.r22.run_r22 discover --deck zhanji --seeds 15001-15020 --mode E2 --budget 250 --time 3.5 --branch 4 --workers 4 --max-keep 2

# 重建超图并保存统计
python -m experiments.circular_v2.r22.run_r22 graph --deck zhanji

# 在指定种子规划、修复、原引擎执行（可 --out 保存结果）
python -m experiments.circular_v2.r22.run_r22 plan --deck zhanji --seed 14003 --opp-lp 8000 --attempts 12 --depth 12 --nodes 5000 --time 4 --route --out experiments/circular_v2/r22_results/plan_seed14003.json

# 正式/调试评估（resume 会跳过已有记录；4 workers）
python -m experiments.circular_v2.r22.run_r22 eval --deck all --seeds 14201-14300 --methods empty,h1,r21_p2,r21_p5,single,win_only,failure_only,balanced,cross,hyper,repair --workers 4 --hyper-time 0.8 --hyper-nodes 800 --repair-attempts 5 --out experiments/circular_v2/r22_results/eval_official_all.json

# 生成三卡组静态 HTML / 单卡两卡起手 / 等价类+构筑分析+代码审计
python -m experiments.circular_v2.r22.run_r22 visualize --deck all
python -m experiments.circular_v2.r22.run_r22 openings --deck all
python -m experiments.circular_v2.r22.run_r22 analyze --deck all

# 失败轨迹 A/B/C/D 独立实验（默认使用 15001–15020 DB；传 zhanji_abcd.json 见脚本）
python -m experiments.circular_v2.r22.failed_traj

# E0–E7 同预算探索对照
python -m experiments.circular_v2.r22.explore_compare zhanji
```

库接口也可直接对任意 YDK 使用：`discover_seeds(deck_path, opp_path, seeds, mode=..., node_budget=..., time_limit=..., branch=..., workers=..., cfg_extra=...)`、`build_resource_graph(tactics, deck_tag)`、`plan_to_goal(state, goal, graph)`、`execute_plan(spec, root, plan)`、`repair_plan(deck_path, opp_path, seed, db, goal=...)`。CLI 的 `--deck` 目前预置三副标准卡组；其他 YDK 可直接使用这些库函数与 `evaluate._run_method` 的通用方法构造。

## 4. 结果怎么读

- `db/<tag>.json`：局部战术库、meta/config/seeds/isolation/attack_profile；`stats` 含去重率、节点/秒、tactics/s。
- `graph_<tag>.json`：超图 stats/nodes/edges；平衡守恒是提示不是合法性证明。
- `equivalence_<tag>.json`：功能等价类、单向替代、仅素材、反事实规划替换测试。
- `deck_analysis_<tag>.json`：构筑角色/补全/通争/重叠/桥接/稀缺/候选 must-stay（含不确定说明）。
- `openings_<tag>.json`：单卡/两卡/链式结构候选。
- `eval_official_all.json` / `eval_official_summary.csv`：100 种子配对评估（每方法收率、Wilson CI、精确 McNemar）。注意正式评估 R22 方法 0/100，H1/R21 有非零胜率。
- `failed_trajectory_abcd.json`：开发种子 14003 的 A/B/C/D 诊断（D 并集获胜、使用失败专属战术、跨轨迹支持）。
- `visual_<tag>.html`：卡牌邻域/资源层级切换、搜索、输入/消耗/产物/自肃/替代码/上下游/来源种子/验证证据。
- 玩家路线：`zhanji_route_player_zh.md`；机器回放：`replay_seed14003_machine.json` 与 `zhanji_composed_win.json`。
- 性能：`performance_metrics.json`；代码审计：`code_audit.json`；第三卡组来源：`third_deck_provenance.json`。

## 5. 如何复现关键实验

1. 先复制/确认卡组 YDK、`cards.cdb`、v2 数据库与 arena `ocgcore.dll` 存在（哈希见 manifest）。
2. 删除/保留 `r22_cache/coldstart/<deck_sha12>/seeds/...` 可控制是否复用发现缓存；冷启动缓存键包含 explorer 版本/模式/预算/branch/max_keep/bank hash。
3. 运行 discover 生成 DB；再运行 eval / failed_traj / openings / analyze / visualize。
4. 运行回归测试：

```bash
python -m pytest -q experiments/circular_v2/tests/test_r22_p0.py experiments/circular_v2/tests/test_r22_core.py
```

## 6. 限制与注意事项

- 规划规划结果只是候选；最终必须经 `executor.py` 在原 ocgcore 回放 `verified=true` 才算胜。
- 局部战术抽自窗口，可能缺少跨窗口前置；`unmodeled` 素材限制会被拒绝。
- `hero_third.ydk` 被 `.gitignore` 的 `*.ydk` 规则忽略时需 `git add -f` 提交。
- 正式 100 种子 R22 为负结果；不要引用开发种子 14003 单例当作泛化胜率。
- 更大的 300 种子正式比较、完整执行提示语义、预算分层搜索是后续工作。
