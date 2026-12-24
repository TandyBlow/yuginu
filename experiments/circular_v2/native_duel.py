"""Drive the local ocgcore DLL with Lua or V2 scripts."""
import ctypes as C
import hashlib
import json
from pathlib import Path

from script_model.engine.ffi import Core
from script_model.engine.corpus import Corpus
from .native_protocol import decode, PROMPT_TYPES
from .native_prompts import parse_prompt
from .snapshot_lua import SNAP_DEF, decode_logs
from .extended_state import HOOK_LUA, SNAP2_DEF, decode_snap2_logs, parse_snap2
from .events import parse_events
from .scenarios import setup_lua
from .card_data import NINE_PATHS
from .r3.block_lua import block_hook_lua


def find_root():
    here = Path(__file__).resolve()
    for p in (here.parents[2], here.parents[4], Path("D:/others/yuginu")):
        if (p / "cards.cdb").exists() and (p / "script_model/_out/v2.sqlite3").exists():
            return p
    raise FileNotFoundError("cannot find cards.cdb and script_model/_out/v2.sqlite3")


class DuelSession:
    def __init__(self, spec, mode="v2", corpus=None, root=None, extended=False,
                 script_source=None, strict_scripts=False,
                 allow_missing_scripts=True, store_history=True):
        self.spec, self.mode = spec, mode
        self.script_source = script_source or (mode if mode in ("lua", "v2") else "v2")
        if self.script_source not in ("lua", "v2"):
            raise ValueError(f"unknown script source: {self.script_source}")
        self.strict_scripts = strict_scripts
        self.extended = extended
        self.root = Path(root) if root else find_root()
        self.corpus = corpus or Corpus(root=self.root)
        self.owns_corpus = corpus is None
        self.fallback_scripts = set()
        self.loaded_scripts = []
        self.script_records = []
        self._msgbuf = C.create_string_buffer(131072)
        setup = setup_lua(spec)
        if extended:
            block = block_hook_lua(spec).encode()
            setup = (HOOK_LUA.encode() + b"\n" + block + b"\n" + setup
                     + b"\n" + SNAP2_DEF.encode())
        else:
            setup = setup + b"\n" + SNAP_DEF.encode()
        self.extras = {"sm_setup.lua": setup}
        self.serial = 0
        self.responses = []
        self.events = []
        self.messages = []
        self.raw_batches = []
        self.message_count = 0
        self.raw_batch_count = 0
        self.store_history = store_history
        self.chain_active = []
        self.prompt_count = 0
        self._snap2_cache = None
        self._mode = mode

        def loader(path):
            path = path.replace("\\", "/").removeprefix("./")
            if path in self.extras:
                data = self.extras[path]
                self.script_records.append(
                    {"path": path, "source": "inline", "bytes": len(data),
                     "sha256": hashlib.sha256(data).hexdigest()})
                return data
            self.loaded_scripts.append(path)
            if self.script_source == "lua":
                try:
                    data = self.corpus.load(path, "lua")
                    source = "lua"
                except (ValueError, KeyError):
                    if not allow_missing_scripts:
                        raise
                    data, source = b"", "lua_missing"
            else:
                try:
                    data = self.corpus.load(path, "v2")
                    source = "v2"
                except (ValueError, KeyError):
                    if path in NINE_PATHS or strict_scripts:
                        raise
                    self.fallback_scripts.add(path)
                    try:
                        data = self.corpus.load(path, "lua")
                        source = "v2_fallback_lua"
                    except (ValueError, KeyError):
                        if not allow_missing_scripts:
                            raise
                        data, source = b"", "lua_missing"
            self.script_records.append(
                {"path": path, "source": source, "bytes": len(data),
                 "sha256": hashlib.sha256(data).hexdigest()})
            return data

        self.core = self._make_core(loader)
        self._start_duel()

    def _make_core(self, loader):
        return Core(self.corpus.dll, self.corpus.cdb, loader)

    def _start_duel(self):
        self.core.create(self.spec["seed"])
        self.core.load("sm_setup.lua")
        self.core.dll.start_duel(self.core.duel, 5 << 16)

    def _process(self):
        res = self.core.dll.process(self.core.duel)
        buf = self._msgbuf
        size = self.core.dll.get_message(self.core.duel, buf)
        raw = bytes(buf[:size])
        msgs = decode(raw) if raw else []
        return res, msgs, raw

    def advance(self):
        all_msgs = []
        for _ in range(2000):
            res, msgs, raw = self._process()
            if raw:
                self.raw_batch_count += 1
                if self.store_history:
                    self.raw_batches.append(raw.hex())
            all_msgs.extend(msgs)
            self.message_count += len(msgs)
            if self.store_history:
                self.messages.extend(msgs)
            if msgs:
                evs = parse_events(msgs)
                self.events.extend(evs)
                for e in evs:
                    if e["kind"] == "chain_activate":
                        self.chain_active.append(e["code"])
                    elif e["kind"] == "chain_end":
                        self.chain_active = []
            prompt_msg = next((m for m in msgs if m["type"] in PROMPT_TYPES), None)
            if res & 0x20000000:
                return {"kind": "end", "messages": all_msgs}
            if res & 0x10000000 and prompt_msg:
                p = parse_prompt(prompt_msg)
                p["raw_payload_hex"] = prompt_msg["payload"].hex()
                self.prompt_count += 1
                return {"kind": "prompt", "prompt": p, "messages": all_msgs}
        raise RuntimeError("advance did not reach a prompt or duel end")

    def respond(self, choice):
        self.responses.append({"kind": choice["kind"],
                               "value": choice["value"] if choice["kind"] == "i" else choice["value"].hex()})
        if choice["kind"] == "i":
            self.core.dll.set_responsei(self.core.duel, int(choice["value"]))
        else:
            buf = C.create_string_buffer(bytes(choice["value"]), 512)
            self.core.dll.set_responseb(self.core.duel, buf)

    def snapshot(self):
        self.serial += 1
        self.extras["sm_snap.lua"] = b"SM.snap()"
        before = len(self.core.logs)
        self.core.load("sm_snap.lua")
        _, text = decode_logs(self.core.logs[before:])
        return json.loads(text)

    def snapshot2(self):
        key = (self.prompt_count, len(self.events), len(self.responses))
        if self._snap2_cache is not None and self._snap2_cache[0] == key:
            return self._snap2_cache[1]
        self.serial += 1
        self.extras["sm_snap2.lua"] = b"SM.snap2()"
        before = len(self.core.logs)
        self.core.load("sm_snap2.lua")
        snap = parse_snap2(decode_snap2_logs(self.core.logs[before:]))
        self._snap2_cache = (key, snap)
        return snap

    def turn_count(self):
        self.serial += 1
        self.extras["sm_turn.lua"] = b"SM.turnnow()"
        before = len(self.core.logs)
        self.core.load("sm_turn.lua")
        for entry in self.core.logs[before:]:
            msg = entry["message"] if isinstance(entry, dict) else entry
            if msg.startswith("TURN "):
                return int(msg[5:])
        raise RuntimeError("turn_count produced no output")

    def close(self):
        try:
            self.core.close()
        finally:
            if self.owns_corpus:
                self.corpus.close()
