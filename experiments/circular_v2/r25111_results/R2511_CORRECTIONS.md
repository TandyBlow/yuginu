# R25.11.1 修正与审计记录

- 冻结验收目录 `experiments/circular_v2/r25111_acceptance/`：`acceptance_cases.json` sha256=c3df662a...；`README.md` sha256=f00795f6...；正式搜索模块未导入该目录。
- P0: `expand` 判据已审计并降级为调试统计；定义与单卡孤立正负例见 EXPAND_DEFINITION_AUDIT.md。
- P1: 185条件已导出与分类、死条件集合、等价关系、蕴含计数见 capability_predicates.json；未采用人工分类赋分。
- P3: 11条引擎失败重新分组并捕获代表 trace；根因假设为模型缺少同名1回合1次特殊召唤限制，导致 46640168 e1 revive 分支非法；尚未提交语义修复，保留失败结果。
- 本轮没有为了得到漂亮比例而修改概率定义；旧 R25.11 计算结果保留为基线。
