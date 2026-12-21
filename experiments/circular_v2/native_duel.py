"""Drive the local ocgcore DLL with Lua or V2 scripts."""
import ctypes as C
import json
from pathlib import Path

from script_model.engine.ffi import Core
from script_model.engine.corpus import Corpus
from .native_protocol import decode, PROMPT_TYPES
from .native_prompts import parse_prompt
from .snapshot_lua import SNAP_DEF, decode_logs
from .events import parse_events
from .scenarios import setup_lua
from .card_data import NINE_PATHS


def find_root():
    here = Path(__file__).resolve()
    for p in (here.parents[2], here.parents[4], Path("D:/others/yuginu")):
        if (p / "cards.cdb").exists() and (p / "script_model/_out/v2.sqlite3").exists():
            return p
    raise FileNotFoundError("cannot find cards.cdb and script_model/_out/v2.sqlite3")


class DuelSession:
    def __init__(self, spec, mode="v2", corpus=None, root=None):
        self.spec, self.mode = spec, mode
        self.root = Path(root) if root else find_root()
        self.corpus = corpus or Corpus(root=self.root)
        self.owns_corpus = corpus is None
        self.fallback_scripts = set()
        self.loaded_scripts = []
        self.extras = {"sm_setup.lua": setup_lua(spec) + b"\n" + SNAP_DEF.encode()}
        self.serial = 0
        self.responses = []
        self.events = []
        self.messages = []
        self.raw_batches = []
        self.chain_active = []
        self.prompt_count = 0
        self._mode = mode

        def loader(path):
            path = path.replace("\\", "/").removeprefix("./")
            if path in self.extras:
                return self.extras[path]
            self.loaded_scripts.append(path)
            if self._mode == "lua":
                return self.corpus.load(path, "lua")
            try:
                return self.corpus.load(path, "v2")
            except (ValueError, KeyError):
                if path in NINE_PATHS:
                    raise
                self.fallback_scripts.add(path)
                return self.corpus.zip.read(path)

        self.core = Core(self.corpus.dll, self.corpus.cdb, loader)
        self.core.create(spec["seed"])
        self.core.load("sm_setup.lua")
        self.core.dll.start_duel(self.core.duel, 5 << 16)

    def _process(self):
        res = self.core.dll.process(self.core.duel)
        buf = C.create_string_buffer(131072)
        size = self.core.dll.get_message(self.core.duel, buf)
        raw = bytes(buf[:size])
        msgs = decode(raw) if raw else []
        return res, msgs, raw

    def advance(self):
        all_msgs = []
        for _ in range(2000):
            res, msgs, raw = self._process()
            if raw:
                self.raw_batches.append(raw.hex())
            all_msgs.extend(msgs)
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
            buf = C.create_string_buffer(bytes(choice["value"]), 256)
            self.core.dll.set_responseb(self.core.duel, buf)

    def snapshot(self):
        self.serial += 1
        self.extras["sm_snap.lua"] = b"SM.snap()"
        before = len(self.core.logs)
        self.core.load("sm_snap.lua")
        _, text = decode_logs(self.core.logs[before:])
        return json.loads(text)

    def close(self):
        try:
            self.core.close()
        finally:
            if self.owns_corpus:
                self.corpus.close()
