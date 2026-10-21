"""76 个创建点的 live 装配与运行时需求消费；清单外未完成项不清零。"""
from collections import Counter
import copy

from script_model.consume.helpers import LibRegistry
from script_model.consume.interp import Interp
from script_model.consume.runner import classify, load_rows
from .adapter import Adapter
from .session import Session

# 允许保留的 pending（kind, path, span, method/helper）与原生失败
# （note, span）按位置声明；任何增量或位移都使闸门失败（回归项）。
ALLOWED_PENDING = tuple(sorted(
    [("helper_pending", f"script/{p}", s, h) for p, s, h in [
        ("c26913989.lua", 5, "AddSetNameMonsterList"),
        ("c49352945.lua", 5, "AddFusionProcCode3"),
        ("c49352945.lua", 6, "ContactFusionSendToDeck"),
        ("c49352945.lua", 6, "AddContactFusionProcedure"),
        ("c5088741.lua", 5, "AddXyzProcedure"),
        ("c66787942.lua", 8, "NonTuner"),
        ("c66787942.lua", 8, "AddSynchroProcedure"),
        ("c72705654.lua", 29, "RegisterMergedDelayedEvent_ToSingleCard"),
        ("c78512663.lua", 5, "AddFusionProcCode3"),
        ("c78512663.lua", 6, "ContactFusionSendToDeck"),
        ("c78512663.lua", 6, "AddContactFusionProcedure"),
        ("c84388461.lua", 4, "EnablePendulumAttribute"),
        ("c99176254.lua", 18, "RegisterMergedDelayedEvent")]]
    + [("native_action_pending", "script/c72705654.lua", 33, "SetCode"),
       ("native_register_pending", "script/c72705654.lua", 41, "")]))
ALLOWED_FAILURES = (("SetCode", 33),)


def pending_key(e):
    return (e["kind"], e["path"], e["span"],
            e.get("method") or e.get("helper") or "")


def failure_key(f):
    return (f["note"], (f.get("site") or {}).get("span"))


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
    got_pending = sorted(pending_key(e) for r in results for e in r["pending"])
    got_failures = sorted(failure_key(f) for r in results
                          for f in r["native_actions_pending"])
    pending_extra, pending_absent = _diff(got_pending, ALLOWED_PENDING)
    failures_extra, failures_absent = _diff(got_failures, ALLOWED_FAILURES)
    pending = sum(e["kind"] in ("runtime_pending", "side_effect_pending")
                  for r in results for e in r["pending"])
    counts = dict(Counter(r["status"] for r in results))
    keys_ok = len({(r["path"], r["node_id"]) for r in results}) == len(results) == 76
    pending_ok = not pending_extra and not pending_absent
    failures_ok = not failures_extra and not failures_absent
    return {"rows": results, "counts": counts,
            "resolved": dict(resolved), "resolved_total": sum(resolved.values()),
            "requests_passed": dict(resolved) == expected and pending == 0 and keys_ok
            and counts == {"executed_structural": 74, "handler_scope": 2}
            and pending_ok and failures_ok,
            "pending_matches_allowlist": pending_ok,
            "failures_matches_allowlist": failures_ok,
            "pending_unexpected": pending_extra, "pending_missing": pending_absent,
            "failures_unexpected": failures_extra,
            "failures_missing": failures_absent,
            "runtime_requests_pending": pending,
            "native_actions_pending": sum(len(r["native_actions_pending"]) for r in results),
            "input_unchanged": all(r["input_unchanged"] for r in results)}


def _diff(got, allowed):
    """多重集差集：清单外的增量与清单内缺失的条目，逐条可读。"""
    extra = Counter(got) - Counter(allowed)
    absent = Counter(allowed) - Counter(got)
    return sorted(extra.elements()), sorted(absent.elements())
