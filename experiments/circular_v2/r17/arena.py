"""Arena-backed ocgcore session/runner with native checkpoint rollback.

Python-side session/runner state is captured alongside the native arena
checkpoint; native and Python state are restored together.
"""
import ctypes as C
import os
from pathlib import Path

from script_model.engine.ffi import Core
from ..native_duel import DuelSession
from ..r16.duel import Runner, _apply_events

R17_ROOT = Path(__file__).resolve().parent
DEFAULT_ARENA_DLL = (R17_ROOT / "_vendor/ocgcore-arena/build/bin/x64/Release/"
                     "ocgcore.dll")
DEFAULT_RESERVE = 256 * 1024 * 1024

_STATS_KEYS = (
    "reserved", "committed", "cursor", "live_bytes", "depth", "write_watch",
    "alloc_count", "free_count", "host_fallbacks", "over_aligned",
    "last_push_pages", "last_restore_pages", "undo_bytes", "mirror_bytes",
    "poisoned", "failed",
)


def default_arena_dll():
    return Path(os.environ.get("YUGINU_R17_ARENA_DLL", str(DEFAULT_ARENA_DLL)))


def arena_available(path=None):
    return Path(path or default_arena_dll()).exists()


def bind_arena(lib):
    sig = {
        "r17_arena_create": (C.c_int32, [C.c_uint64]),
        "r17_arena_destroy": (None, [C.c_int32]),
        "r17_arena_push": (C.c_int32, [C.c_int32]),
        "r17_arena_restore": (C.c_int32, [C.c_int32]),
        "r17_arena_pop": (C.c_int32, [C.c_int32]),
        "r17_arena_pop_to": (C.c_int32, [C.c_int32, C.c_int32]),
        "r17_arena_depth": (C.c_int32, [C.c_int32]),
        "r17_arena_reset": (C.c_int32, [C.c_int32]),
        "r17_arena_stats": (C.c_int32, [C.c_int32, C.POINTER(C.c_uint64), C.c_int32]),
        "r17_arena_self_check": (C.c_int32, [C.c_int32]),
        "r17_arena_poisoned": (C.c_int32, [C.c_int32]),
        "create_duel_arena": (C.c_void_p, [C.c_uint32, C.c_int32]),
        "duel_lua_gc": (C.c_int32, [C.c_void_p, C.c_int32]),
        "duel_query_state": (C.c_int32, [C.c_void_p, C.c_void_p, C.c_int32]),
        "duel_query_state_mask": (C.c_int32, [C.c_void_p, C.c_void_p, C.c_int32, C.c_uint32]),
        "end_duel": (None, [C.c_void_p]),
    }
    for name, (ret, args) in sig.items():
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = ret, args


class ArenaHandle:
    def __init__(self, lib, reserve_bytes=DEFAULT_RESERVE):
        bind_arena(lib)
        self.lib = lib
        self.reserve_bytes = int(reserve_bytes)
        self.id = int(lib.r17_arena_create(self.reserve_bytes))
        if self.id < 0:
            raise RuntimeError(f"r17_arena_create failed: {self.id}")
        self.closed = False

    def push(self):
        return int(self.lib.r17_arena_push(self.id))

    def restore(self):
        return int(self.lib.r17_arena_restore(self.id))

    def pop(self):
        return int(self.lib.r17_arena_pop(self.id))

    def pop_to(self, depth):
        return int(self.lib.r17_arena_pop_to(self.id, int(depth)))

    def depth(self):
        return int(self.lib.r17_arena_depth(self.id))

    def reset(self):
        rc = int(self.lib.r17_arena_reset(self.id))
        if rc != 0:
            raise RuntimeError(f"r17_arena_reset failed: {rc}")
        return rc

    def self_check(self):
        return int(self.lib.r17_arena_self_check(self.id))

    def poisoned(self):
        return bool(self.lib.r17_arena_poisoned(self.id))

    def stats(self):
        arr = (C.c_uint64 * len(_STATS_KEYS))()
        rc = self.lib.r17_arena_stats(self.id, arr, len(_STATS_KEYS))
        if rc != 0:
            raise RuntimeError(f"r17_arena_stats failed: {rc}")
        return {k: int(v) for k, v in zip(_STATS_KEYS, arr)}

    def close(self):
        if not self.closed:
            self.lib.r17_arena_destroy(self.id)
            self.closed = True


class SessionCheckpoint:
    __slots__ = ("depth", "cap")

    def __init__(self, depth, cap):
        self.depth = depth
        self.cap = cap


class ArenaSession(DuelSession):
    """DuelSession whose native allocations live in a restorable arena."""

    def __init__(self, spec, mode="v2", corpus=None, root=None, extended=False,
                 script_source=None, strict_scripts=False,
                 allow_missing_scripts=True, store_history=True,
                 arena_dll=None, arena=None, reserve_bytes=DEFAULT_RESERVE,
                 stop_gc=True):
        self.arena_dll = Path(arena_dll or default_arena_dll())
        if not self.arena_dll.exists():
            raise FileNotFoundError(f"arena DLL missing: {self.arena_dll}")
        self.arena = arena
        self._owned_arena = arena is None
        self.reserve_bytes = int(reserve_bytes)
        self.stop_gc = bool(stop_gc)
        self._cp_stack = []
        super().__init__(spec, mode=mode, corpus=corpus, root=root,
                         extended=extended, script_source=script_source,
                         strict_scripts=strict_scripts,
                         allow_missing_scripts=allow_missing_scripts,
                         store_history=store_history)

    def _make_core(self, loader):
        core = Core(self.arena_dll, self.corpus.cdb, loader)
        bind_arena(core.dll)
        return core

    def _start_duel(self):
        d = self.core.dll
        if self.arena is None:
            self.arena = ArenaHandle(d, self.reserve_bytes)
        duel = d.create_duel_arena(int(self.spec["seed"]), self.arena.id)
        if not duel:
            raise RuntimeError("create_duel_arena returned null")
        self.core.duel = duel
        for player in (0, 1):
            d.set_player_info(duel, player, 8000, 0, 0)
        self.core.load("sm_setup.lua")
        if self.stop_gc:
            d.duel_lua_gc(duel, 0)
        d.start_duel(duel, 5 << 16)

    def _process(self):
        res, msgs, raw = super()._process()
        if self.arena.poisoned():
            raise RuntimeError(
                f"arena poisoned: stats={self.arena.stats()} errors={self.core.errors[-3:]}")
        return res, msgs, raw

    def digest(self):
        buf = C.create_string_buffer(512)
        n = int(self.core.dll.duel_query_state(
            self.core.duel, C.cast(buf, C.c_void_p), 512))
        return bytes(buf.raw[:n])

    def _capture(self):
        return {
            "responses_len": len(self.responses),
            "events_len": len(self.events),
            "messages_len": len(self.messages),
            "raw_batches_len": len(self.raw_batches),
            "message_count": self.message_count,
            "raw_batch_count": self.raw_batch_count,
            "chain_active": list(self.chain_active),
            "prompt_count": self.prompt_count,
            "snap2_cache": self._snap2_cache,
            "serial": self.serial,
            "logs_len": len(self.core.logs),
            "errors_len": len(self.core.errors),
            "buffers_len": len(self.core.buffers),
            "loaded_scripts_len": len(self.loaded_scripts),
            "script_records_len": len(self.script_records),
            "fallback_scripts": set(self.fallback_scripts),
            "extras": dict(self.extras),
        }

    def _apply(self, cap):
        for name in ("responses", "events", "messages", "raw_batches"):
            lst = getattr(self, name)
            del lst[cap[f"{name}_len"]:]
        self.message_count = cap["message_count"]
        self.raw_batch_count = cap["raw_batch_count"]
        self.chain_active = list(cap["chain_active"])
        self.prompt_count = cap["prompt_count"]
        self._snap2_cache = cap["snap2_cache"]
        self.serial = cap["serial"]
        del self.core.logs[cap["logs_len"]:]
        del self.core.errors[cap["errors_len"]:]
        del self.core.buffers[cap["buffers_len"]:]
        del self.loaded_scripts[cap["loaded_scripts_len"]:]
        del self.script_records[cap["script_records_len"]:]
        self.fallback_scripts.clear()
        self.fallback_scripts.update(cap["fallback_scripts"])
        self.extras.clear()
        self.extras.update(cap["extras"])

    def save(self):
        depth = self.arena.push()
        if depth < 1:
            raise RuntimeError(f"arena push failed: {depth}")
        cp = SessionCheckpoint(depth, self._capture())
        self._cp_stack.append(cp)
        return cp

    def _stack_index(self, cp):
        for i in range(len(self._cp_stack) - 1, -1, -1):
            if self._cp_stack[i] is cp:
                return i
        raise RuntimeError("checkpoint not in active stack")

    def restore(self, cp):
        idx = self._stack_index(cp)
        while len(self._cp_stack) - 1 > idx:
            self.arena.pop()
            self._cp_stack.pop()
        rc = self.arena.restore()
        if rc < 1:
            raise RuntimeError(f"arena restore failed: {rc}")
        self._apply(cp.cap)

    def pop_checkpoint(self, cp=None):
        if cp is None:
            if not self._cp_stack:
                raise RuntimeError("no checkpoint to pop")
            cp = self._cp_stack[-1]
        if self._cp_stack[-1] is not cp:
            raise RuntimeError("checkpoint pop must be LIFO")
        self.arena.restore()
        self._apply(cp.cap)
        rc = self.arena.pop()
        self._cp_stack.pop()
        if rc < 0:
            raise RuntimeError(f"arena pop failed: {rc}")
        return rc

    def checkpoint_depth(self):
        return self.arena.depth()

    def close(self):
        try:
            super().close()
        finally:
            self._cp_stack.clear()
            if self._owned_arena and self.arena is not None:
                self.arena.close()
                self.arena = None


class RunnerCheckpoint:
    __slots__ = ("session", "ev", "state", "actions_len", "decision_count",
                 "last_retry")

    def __init__(self, session, ev, state, actions_len, decision_count,
                 last_retry):
        self.session = session
        self.ev = ev
        self.state = state
        self.actions_len = actions_len
        self.decision_count = decision_count
        self.last_retry = last_retry


def _copy_state(state):
    out = dict(state)
    out["lp"] = list(state.get("lp", []))
    return out


class ArenaRunner(Runner):
    """R16 Runner backed by ArenaSession, with fast save/restore."""

    supports_checkpoints = True

    def __init__(self, spec, mode="v2", corpus=None, extended=False,
                 script_source=None, strict_scripts=False, prefix=(),
                 store_history=True, arena_dll=None, arena=None,
                 reserve_bytes=DEFAULT_RESERVE, stop_gc=True):
        self.arena_dll = arena_dll
        self._arena_shared = arena
        self.reserve_bytes = reserve_bytes
        self.stop_gc = stop_gc
        super().__init__(spec, mode=mode, corpus=corpus, extended=extended,
                         script_source=script_source,
                         strict_scripts=strict_scripts, prefix=prefix,
                         store_history=store_history)
        self.arena = self.session.arena

    def _make_session(self, **kw):
        return ArenaSession(
            self.spec, arena_dll=self.arena_dll, arena=self._arena_shared,
            reserve_bytes=self.reserve_bytes, stop_gc=self.stop_gc, **kw)

    def save(self):
        scp = self.session.save()
        return RunnerCheckpoint(scp, self.ev, _copy_state(self.state),
                                len(self.actions), self.decision_count,
                                self.last_retry)

    def restore(self, cp):
        self.session.restore(cp.session)
        self.ev = cp.ev
        self.state = _copy_state(cp.state)
        del self.actions[cp.actions_len:]
        self.decision_count = cp.decision_count
        self.last_retry = cp.last_retry

    def pop(self, cp):
        self.restore(cp)
        self.session.pop_checkpoint(cp.session)
        return cp

    def digest(self):
        return self.session.digest()
