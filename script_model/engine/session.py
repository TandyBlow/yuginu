"""独立原生 duel 与有结果的 RPC；仅调用非 coroutine 接口。"""
import json
from pathlib import Path

from .ffi import Core
from .frames import decode


class Session:
    def __init__(self, corpus, cid):
        self.corpus, self.cid, self.serial = corpus, cid, 0
        self.extras = {"sm_observer.lua": Path(__file__).with_name("observer.lua").read_bytes()}

        def loader(path):
            path = path.removeprefix("./")
            if path in self.extras:
                return self.extras[path]
            data = corpus.load(path)
            if path == f"script/c{cid}.lua":
                # Definitions remain available; Python's V2 step executor owns initial assembly.
                data += f"\nc{cid}.initial_effect=function(c) end\n".encode()
            return data

        self.core = Core(corpus.dll, corpus.cdb, loader)
        try:
            self.core.create()
            self.core.load("sm_observer.lua")
            values = self.eval(f"return Debug.AddCard({cid},0,0,LOCATION_HAND,0,POS_FACEDOWN)")
            self.card = values[0]
        except BaseException:
            self.core.close()
            raise

    def eval(self, body):
        self.serial += 1
        path = f"sm_rpc_{self.serial}.lua"
        self.extras[path] = ("SM.rpc(function() " + body + " end)").encode("utf-8")
        before = len(self.core.logs)
        self.core.load(path)
        logs = self.core.logs[before:]
        errors = [x["message"] for x in logs if x["type"] == 1]
        if errors:
            raise RuntimeError("native RPC: " + "; ".join(errors))
        messages = decode(logs)
        results = [json.loads(x[7:]) for x in messages if x.startswith("SM_RPC ")]
        if len(results) != 1:
            raise RuntimeError("native RPC did not return exactly once")
        return results[0]

    def observations(self):
        return [json.loads(x[9:]) for x in decode(self.core.logs) if x.startswith("SM_EVENT ")]

    def close(self):
        self.core.close()
