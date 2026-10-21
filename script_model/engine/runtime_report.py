"""76 个创建点的 live 装配与运行时需求消费；清单外未完成项不清零。"""
from collections import Counter
import copy

from script_model.consume.helpers import LibRegistry
from script_model.consume.interp import Interp
from script_model.consume.runner import classify, load_rows
from .adapter import Adapter
from .session import Session


def runtime_report(corpus):
    registry = LibRegistry(corpus.document, corpus.baseline["libs_sha256"])
    rows = load_rows(corpus.root / "script_model/docs/consume/lib-created-effects.tsv")
    results, resolved = [], Counter()
    for row in rows:
        cid = int(row["card_id"])
        session = Session(corpus, cid)
        try:
            adapter = Adapter(session)
            d = corpus.document(row["path"])
            before = copy.deepcopy(d)
            it = Interp(d, registry, adapter=adapter).run()
            run = {"records": it.records, "functions": it.functions,
                   "owned": it.executed_functions, "interp": it}
            status, detail, trace = classify(run, row["node_id"])
            resolved.update(item["note"] for item in adapter.resolved)
            results.append({"path": row["path"], "node_id": row["node_id"],
                            "status": status, "detail": detail, "trace": trace,
                            "input_unchanged": d == before, "resolved": adapter.resolved,
                            "native_actions_pending": adapter.failures,
                            "pending": [e for e in it.events if e["kind"] in
                                        ("runtime_pending", "side_effect_pending", "helper_pending",
                                         "native_action_pending", "native_register_pending")],
                            "native_events": session.observations()})
        finally:
            session.close()
    expected = {"card_method:EnableReviveLimit": 18, "helper:AddCodeList": 16,
                "engine_call:Duel.AddCustomActivityCounter": 7, "card_method:GetLink": 3,
                "card_method:GetOriginalType": 2, "card_method:SetSPSummonOnce": 1}
    pending = sum(e["kind"] in ("runtime_pending", "side_effect_pending")
                  for r in results for e in r["pending"])
    counts = dict(Counter(r["status"] for r in results))
    keys_ok = len({(r["path"], r["node_id"]) for r in results}) == len(results) == 76
    return {"rows": results, "counts": counts,
            "resolved": dict(resolved), "resolved_total": sum(resolved.values()),
            "requests_passed": dict(resolved) == expected and pending == 0 and keys_ok
            and counts == {"executed_structural": 74, "handler_scope": 2},
            "runtime_requests_pending": pending,
            "native_actions_pending": sum(len(r["native_actions_pending"]) for r in results),
            "input_unchanged": all(r["input_unchanged"] for r in results)}
