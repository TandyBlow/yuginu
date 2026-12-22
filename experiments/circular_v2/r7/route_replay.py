"""Independent semantic replay of the player Lucina route on the real engine."""
import time

from .core import (ELF_CAND, load_cards, load_replay, lucina_spec, root_path,
                   write_artifact)
from .route_engine import RecordDriver
from .route_errors import RouteStepError
from .route_ops import _execute_step
from .route_checks import _run_checks
from .route_steps import StepExecutor
from .route_format import render_chinese_replay


def replay_route(deck_name=ELF_CAND, root=None, corpus=None, replay=None,
                 script_source="lua", write=True):
    root = root or root_path()
    replay = replay or load_replay()
    cards = load_cards(root)
    spec = lucina_spec(deck_name, root)
    own = corpus is None
    if corpus is None:
        from ..r6.card_overlay import make_overlay_corpus
        corpus = make_overlay_corpus(root=root)
    t0 = time.perf_counter()
    drv = RecordDriver(spec, root, corpus, script_source=script_source)
    ex = StepExecutor(drv)
    step_records, failures = [], []
    try:
        for idx, step in enumerate(replay["steps"]):
            ex.step_index = idx
            before = drv._last_snap or drv.snapshot_summary()
            r0 = len(drv.records)
            try:
                meta = _execute_step(ex, step, cards)
                if drv.ev["kind"] == "prompt":
                    drv.settle_auto()
                after = drv.snapshot_summary() if drv.ev["kind"] == "prompt" else None
                step_records.append({
                    "step": idx, "op": list(step), "meta": meta,
                    "before": before, "after": after,
                    "records": [r0, len(drv.records)],
                    "ok": True,
                })
            except RouteStepError as exc:
                failures.append({
                    "step": idx, "op": list(step), "category": exc.category,
                    "message": str(exc), "detail": exc.detail,
                    "records_so_far": len(drv.records),
                })
                break
            except Exception as exc:
                failures.append({
                    "step": idx, "op": list(step),
                    "category": "engine_or_protocol_error",
                    "message": f"{type(exc).__name__}: {exc}",
                    "records_so_far": len(drv.records),
                })
                break
        if failures:
            checks = {}
            final = drv.snapshot_summary() if drv.ev["kind"] == "prompt" else None
        else:
            res = _run_checks(replay["steps"], step_records, drv.records,
                              cards, drv.self_player)
            checks, final = res["checks"], res["final"]
        out = {
            "schema": "r7_route_replay_v1",
            "deck": deck_name, "seed": spec.get("seed"),
            "script_source": script_source,
            "source_replay": str(replay.get("source", "")),
            "legal": not failures,
            "failures": failures,
            "steps_total": len(replay["steps"]),
            "steps_completed": len(step_records),
            "prompt_records": len(drv.records),
            "elapsed_sec": round(time.perf_counter() - t0, 4),
            "checks": checks,
            "step_records": step_records,
            "records": drv.records,
            "entries": drv.entries,
            "final": final,
            "expected": replay.get("expected"),
            "normal_summon_activity": (final or {}).get("normal_summon_activity"),
            "core_errors": list(drv.session.core.errors),
            "card_names": {str(k): v["name"] for k, v in cards.items()
                           if k in _route_codes(replay)},
        }
        if write:
            from .core import ensure_dir
            rec = write_artifact("C", f"route_replay_{_deck_tag(deck_name)}.json", out)
            text = render_chinese_replay(out, cards)
            p = ensure_dir("C") / f"route_replay_{_deck_tag(deck_name)}_zh.txt"
            p.write_text(text, encoding="utf-8")
            out["_artifacts"] = {"json": rec, "zh": str(p),
                                 "zh_bytes": len(text.encode("utf-8"))}
        return out
    finally:
        drv.close()
        if own:
            corpus.close()


def _route_codes(replay):
    out = set()
    for s in replay.get("steps", []):
        for x in s[1:]:
            if isinstance(x, int):
                out.add(x)
            elif isinstance(x, list):
                out.update(y for y in x if isinstance(y, int))
    return out


def _deck_tag(deck_name):
    return "candidate" if "candidate" in deck_name else "original"


if __name__ == "__main__":
    import sys
    deck = sys.argv[1] if len(sys.argv) > 1 else ELF_CAND
    res = replay_route(deck)
    print("legal", res["legal"], "steps", res["steps_completed"],
          "records", res["prompt_records"], "elapsed", res["elapsed_sec"],
          "checks", res["checks"], "failures", res["failures"])
