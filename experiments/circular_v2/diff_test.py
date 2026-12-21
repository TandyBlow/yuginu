"""Fixed-response Lua vs V2 differential replay."""
import hashlib
import json

from script_model.engine.corpus import Corpus
from .native_duel import DuelSession, find_root
from .replay import entry_to_choice, prompt_hash
from .card_data import NINE_PATHS


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def script_sources(corpus, mode):
    out = {}
    for path in sorted(NINE_PATHS):
        if mode == "lua":
            data = corpus.zip.read(path)
            out[path] = {"loader": "zip_lua", "source_sha256": _sha(data)}
        else:
            doc = corpus.document(path)
            data = corpus.load(path, "v2")
            out[path] = {"loader": "v2_sqlite_compiled",
                         "source_sha256": doc["source"]["sha256"],
                         "generated_sha256": _sha(data)}
    return out


def _record(session, ev, idx, entry=None):
    p = ev.get("prompt") if ev["kind"] == "prompt" else None
    snap = session.snapshot()
    return {
        "index": idx,
        "expected": entry,
        "prompt_name": p["name"] if p else None,
        "prompt_raw": p.get("raw_payload_hex") if p else None,
        "snapshot": snap,
        "messages": [m["raw"].hex() for m in ev.get("messages", ())],
        "events": list(session.events),
    }


def collect_trace(spec, mode, prefix, root=None, corpus=None):
    corpus = corpus or Corpus(root=root or find_root())
    session = DuelSession(spec, mode=mode, corpus=corpus, root=root)
    try:
        ev = session.advance()
        steps = []
        for idx, ent in enumerate(prefix):
            rec = _record(session, ev, idx, ent)
            steps.append(rec)
            p = ev.get("prompt") if ev["kind"] == "prompt" else None
            if p is None or ent.get("pt") != p["name"] or ent.get("ph") != prompt_hash(p):
                break
            session.respond(entry_to_choice(ent))
            ev = session.advance()
        else:
            steps.append(_record(session, ev, len(prefix)))
        return {"steps": steps, "loaded_scripts": list(session.loaded_scripts),
                "fallback_scripts": sorted(session.fallback_scripts),
                "script_sources": script_sources(corpus, mode)}
    finally:
        session.close()


def first_difference(a, b):
    for i in range(max(len(a), len(b))):
        if i >= len(a) or i >= len(b):
            return {"step": i, "field": "step_count",
                    "lua": len(a), "v2": len(b)}
        sa, sb = a[i], b[i]
        for key in ("prompt_name", "prompt_raw", "snapshot", "messages"):
            if sa[key] != sb[key]:
                return {"step": i, "field": key, "lua": sa[key], "v2": sb[key]}
    return None


def _steps_digest(steps):
    raw = json.dumps(steps, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def differential(spec, prefix, root=None, lua_mode="lua", v2_mode="v2"):
    corpus = Corpus(root=root or find_root())
    try:
        ta = collect_trace(spec, lua_mode, prefix, root=root, corpus=corpus)
        tb = collect_trace(spec, v2_mode, prefix, root=root, corpus=corpus)
        diff = first_difference(ta["steps"], tb["steps"])
        return {
            "equal": diff is None,
            "steps_compared": len(ta["steps"]),
            "first_diff": diff,
            "digest_lua": _steps_digest(ta["steps"]),
            "digest_v2": _steps_digest(tb["steps"]),
            "lua": {"steps": ta["steps"], "sources": ta["script_sources"],
                    "fallbacks": ta["fallback_scripts"], "loaded": ta["loaded_scripts"]},
            "v2": {"steps": tb["steps"], "sources": tb["script_sources"],
                   "fallbacks": tb["fallback_scripts"], "loaded": tb["loaded_scripts"]},
            "reproducer": "python experiments/circular_v2/run_experiment.py --diff",
        }
    finally:
        corpus.close()
