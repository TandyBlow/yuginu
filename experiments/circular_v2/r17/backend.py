"""Unified search-backend interface for R17 verification and benchmarks."""
from types import SimpleNamespace

from script_model.engine.corpus import Corpus
from ..replay import make_entry
from ..r16.duel import make_runner
from ..r16.search_core import lite_entry
from ..r16.state_hash import state_digest
from .arena import ArenaRunner, DEFAULT_RESERVE, arena_available, default_arena_dll


class BackendError(RuntimeError):
    pass


_ACTIVE_CORE = {}


def _core_key(core):
    dll = getattr(core, "dll", None)
    return getattr(dll, "_name", None) or id(dll if dll is not None else core)


def activate_core(core):
    """Install this Core's ctypes callbacks as the DLL-global ones."""
    key = _core_key(core)
    if _ACTIVE_CORE.get(key) is core:
        return
    for name, cb in zip(("set_script_reader", "set_card_reader",
                         "set_message_handler"), core.callbacks):
        getattr(core.dll, name)(cb)
    _ACTIVE_CORE[key] = core


def deactivate_core(core):
    key = _core_key(core)
    if _ACTIVE_CORE.get(key) is core:
        del _ACTIVE_CORE[key]


class ReplayCheckpoint:
    __slots__ = ("history",)

    def __init__(self, history):
        self.history = list(history)


class ArenaBranchCheckpoint:
    __slots__ = ("runner_cp", "history_len")

    def __init__(self, runner_cp, history_len):
        self.runner_cp = runner_cp
        self.history_len = history_len


class EngineState:
    """A live duel exposed through the unified R17 backend interface."""

    def __init__(self, engine, runner, spec, history=None):
        self.engine = engine
        self.runner = runner
        self.spec = spec
        self.history = list(history or [])
        self.closed = False
        self.fallback_log = []

    def _activate(self):
        activate_core(self.runner.session.core)

    def _prompt(self):
        return self.runner.prompt() if self.runner.at_prompt() else None

    def prompt_info(self):
        p = self._prompt()
        if p is None:
            return None
        return {"name": p.get("name"), "player": p.get("player"),
                "desc": p.get("desc"),
                "raw_payload_hex": p.get("raw_payload_hex")}

    def legal_actions(self):
        p = self._prompt()
        if p is None:
            return []
        legal, meta = self.runner.legal(p)
        out = []
        for i, c in enumerate(legal or []):
            item = dict(c)
            item["index"] = i
            out.append(item)
        return out

    def _resolve_action(self, action):
        p = self._prompt()
        if p is None:
            raise BackendError("no prompt")
        legal, _meta = self.runner.legal(p)
        if isinstance(action, dict) and "kind" in action and "value" in action:
            return dict(action)
        if isinstance(action, int):
            if action < 0 or action >= len(legal):
                raise BackendError(f"action index out of range: {action}")
            return dict(legal[action])
        if isinstance(action, dict) and "label" in action:
            label = action["label"]
            for c in legal:
                if c["label"] == label:
                    return dict(c)
            if "index" in action:
                idx = action["index"]
                if 0 <= idx < len(legal):
                    return dict(legal[idx])
        if isinstance(action, str):
            for c in legal:
                if c["label"] == action:
                    return dict(c)
        raise BackendError(f"cannot resolve action: {action!r}")

    def apply(self, action):
        if self.closed:
            raise BackendError("state closed")
        p = self._prompt()
        if p is None:
            raise BackendError("no prompt")
        choice = self._resolve_action(action)
        entry = lite_entry(make_entry(choice, p))
        entry["player"] = p.get("player")
        self._activate()
        prev_events = len(self.runner.session.events)
        self.runner.respond(choice, record=True)
        self.history.append(entry)
        events = self.runner.session.events[prev_events:]
        ev = self.runner.ev or {}
        msgs = ev.get("messages", []) if isinstance(ev, dict) else []
        return {
            "status": "prompt" if self.runner.at_prompt() else (
                "end" if ev.get("kind") == "end" else "unknown"),
            "win": self.runner.win_info(),
            "prompt": self.prompt_info(),
            "legal_count": len(self.legal_actions()),
            "turn_state": self.turn_state(),
            "last_retry": bool(self.runner.last_retry),
            "events": events,
            "message_types": [m.get("type") for m in msgs],
        }

    def turn_state(self):
        st = self.runner.state
        return {"turn_count": st.get("turn_count"),
                "turn_player": st.get("turn_player"),
                "phase": st.get("phase"),
                "lp": list(st.get("lp", [])),
                "seen_events": st.get("seen_events")}

    def win_info(self):
        return self.runner.win_info()

    def cross_digest(self):
        try:
            self._activate()
            return state_digest(self.runner.snapshot2())
        except Exception as exc:
            return f"error:{type(exc).__name__}:{exc}"

    def native_digest(self):
        if hasattr(self.runner, "digest"):
            self._activate()
            return self.runner.digest().hex()
        return None

    def snapshot2(self):
        self._activate()
        return self.runner.snapshot2()

    def save(self):
        self._activate()
        if hasattr(self.runner, "save"):
            cp = self.runner.save()
            return ArenaBranchCheckpoint(cp, len(self.history))
        return ReplayCheckpoint(self.history)

    def restore(self, cp):
        if isinstance(cp, ArenaBranchCheckpoint):
            self._activate()
            if not hasattr(self.runner, "restore"):
                raise BackendError("checkpoint type mismatch for backend")
            self.runner.restore(cp.runner_cp)
            del self.history[cp.history_len:]
            return
        if isinstance(cp, ReplayCheckpoint):
            old = self.runner
            self.runner = self._fork_runner(cp.history)
            self.history = list(cp.history)
            activate_core(self.runner.session.core)
            old.close()
            return
        raise BackendError(f"unknown checkpoint: {type(cp)}")

    def pop(self, cp):
        if isinstance(cp, ArenaBranchCheckpoint):
            self._activate()
            if not hasattr(self.runner, "pop"):
                raise BackendError("checkpoint type mismatch for backend")
            self.runner.pop(cp.runner_cp)
            del self.history[cp.history_len:]
            return
        if isinstance(cp, ReplayCheckpoint):
            self.restore(cp)
            return
        raise BackendError(f"unknown checkpoint: {type(cp)}")

    def _fork_runner(self, history):
        runner = self.engine._create_runner(self.spec, prefix=list(history))
        activate_core(runner.session.core)
        return runner

    def fork(self):
        """Independent child engine state (replays history in a fresh session)."""
        if self.closed:
            raise BackendError("state closed")
        runner = self._fork_runner(self.history)
        return EngineState(self.engine, runner, self.spec, history=self.history)

    def close(self):
        if not self.closed:
            self.closed = True
            try:
                self._activate()
            except Exception:
                pass
            core = getattr(getattr(self.runner, "session", None), "core", None)
            self.runner.close()
            if core is not None:
                deactivate_core(core)


class SearchEngine:
    def __init__(self, backend="original", mode="v2", extended=True,
                 corpus=None, arena_dll=None, reserve_bytes=None,
                 stop_gc=True, strict_scripts=False, script_source=None,
                 shared_corpus=False):
        self.backend = backend
        self.mode = mode
        self.extended = extended
        self.stop_gc = stop_gc
        self.strict_scripts = strict_scripts
        self.script_source = script_source
        self.arena_dll = arena_dll
        self.reserve_bytes = reserve_bytes or DEFAULT_RESERVE
        self._owns_corpus = corpus is None and not shared_corpus
        if corpus is not None:
            self.corpus = corpus
        elif shared_corpus:
            self.corpus = shared_corpus_instance()
        else:
            self.corpus = Corpus()
        self.fallback_log = []
        self._created = 0
        if backend == "arena" and not arena_available(self.arena_dll):
            raise FileNotFoundError(
                f"arena DLL unavailable: {self.arena_dll or default_arena_dll()}")

    def capabilities(self):
        return {
            "backend": self.backend,
            "mode": self.mode,
            "extended": self.extended,
            "save_restore": self.backend == "arena",
            "native_checkpoint": self.backend == "arena",
            "independent_fork": "replay-history",
            "deterministic": True,
            "fallback_log": self.fallback_log,
        }

    def _create_runner(self, spec, prefix=()):
        self._created += 1
        if self.backend == "arena":
            runner = ArenaRunner(
                spec, mode=self.mode, corpus=self.corpus,
                extended=self.extended, prefix=prefix,
                script_source=self.script_source,
                strict_scripts=self.strict_scripts,
                arena_dll=self.arena_dll,
                reserve_bytes=self.reserve_bytes, stop_gc=self.stop_gc)
        else:
            runner = make_runner(
                spec, mode=self.mode, corpus=self.corpus,
                extended=self.extended, prefix=prefix,
                script_source=self.script_source,
                strict_scripts=self.strict_scripts)
        activate_core(runner.session.core)
        return runner

    def start(self, duel_spec, prefix=()):
        runner = self._create_runner(duel_spec, prefix=prefix)
        history = list(prefix) if prefix else []
        return EngineState(self, runner, duel_spec, history=history)

    def close(self):
        if self._owns_corpus and self.corpus is not None:
            self.corpus.close()
            self.corpus = None


_SHARED_CORPUS = None


def shared_corpus_instance():
    global _SHARED_CORPUS
    if _SHARED_CORPUS is None:
        _SHARED_CORPUS = Corpus()
    return _SHARED_CORPUS


def create_engine(config=None, **kw):
    cfg = dict(config or {})
    cfg.update(kw)
    return SearchEngine(**cfg)
