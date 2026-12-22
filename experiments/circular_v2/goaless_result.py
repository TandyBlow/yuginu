"""Result assembly for the goal-less search."""


def close_and_result(stats, rec, edges, frontier, initial, root_h,
                     all_hashes, goal_hit, meta, corpus, owns_corpus):
    meta.close()
    if owns_corpus:
        corpus.close()
    for item in rec.list_terminals():
        for t in item["terminations"]:
            stats["terminations"][t] = stats["terminations"].get(t, 0) + 1
    out = {"stats": stats, "terminals": rec.list_terminals(), "edges": edges,
           "node_info": rec.node_info, "frontier": frontier,
           "initial": initial["snap"], "root_hash": root_h,
           "all_hashes": sorted(all_hashes)}
    if goal_hit[0] is not None:
        out["goal_hit"] = goal_hit[0]
    return out
