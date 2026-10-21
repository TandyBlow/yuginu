"""有界枚举条件装配的候选快照；各路径为独立结构推导，非引擎执行。

根结果仍保留 pending；重放路径的事件与实例放入 alternatives，不混入根
轨迹或 rt_det 基线。达到路径上限的候选保留 pending，不报告确定结果。
"""


MAX_PATHS = 16


def expand_paths(root):
    if root.halted != "branch_cond_pending":
        return
    queue = [(True,), (False,)]
    attempts = 0
    while queue and attempts < MAX_PATHS:
        decisions = queue.pop(0)
        branch = type(root)(root.script, root.registry, root.card_id)
        branch.decisions = decisions
        branch.run(explore=False)
        attempts += 1
        if branch.halted == "branch_cond_pending" and attempts + len(queue) + 2 <= MAX_PATHS:
            queue.extend([(*decisions, True), (*decisions, False)])
        else:
            root.alternatives.append(branch)
    root.path_limit_reached = bool(queue) or any(
        b.halted == "branch_cond_pending" for b in root.alternatives)
