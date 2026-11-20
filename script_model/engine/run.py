"""在真实 ocgcore 中执行原 Lua 或 V2；所有请求有限额且错误即失败。"""
import ctypes as C
import json
from pathlib import Path

from .ffi import Core
from .frames import decode


def harness(case):
    setup = "\n".join(case["cards"])
    cid, location = case["card_id"], case["location"]
    setup_script = f"""
Debug.ReloadFieldBegin(0)
Debug.SetPlayerInfo(0,7000,0,0)
Debug.SetPlayerInfo(1,6000,0,0)
SM.subject=Debug.AddCard({cid},0,0,{location},0,1)
{setup}
Debug.ReloadFieldEnd()
function SM.find(role,fn)
  for _,e in ipairs(SM.effects) do
    if e:GetOwner()==SM.subject and e['Get'..role:sub(1,1):upper()..role:sub(2)](e)==fn then return e end
  end
  error('subject effect not found: '..role)
end
SM.state('before')
"""
    if case.get("chain"):
        return (setup_script + case["chain"] + "\n").encode("utf-8")
    return (setup_script + f"""
local once=false
local ge=Effect.GlobalEffect()
ge:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
ge:SetCode(EVENT_ADJUST)
ge:SetOperation(function()
  if once then return end
  once=true
  SM.log('scenario.begin','{case['name']}')
  {case['body']}
  SM.state('after')
  SM.log('scenario.done','{case['name']}')
  Duel.Win(0,0)
end)
Duel.RegisterEffect(ge,0)
""").encode("utf-8")


def run(corpus, case, mode="v2", overrides=None):
    extras = {"sm_observer.lua": Path(__file__).with_name("observer.lua").read_bytes(),
              "sm_scenario.lua": harness(case)}
    loaded = []

    def loader(path):
        path = path.replace("\\", "/").removeprefix("./")
        if path in extras:
            return extras[path]
        loaded.append(path)
        if overrides and path in overrides:
            return overrides[path]
        return corpus.load(path, mode)

    core = Core(corpus.dll, corpus.cdb, loader)
    messages, used, finished = [], 0, False
    try:
        core.create(case["seed"])
        core.load("sm_observer.lua")
        core.load("sm_scenario.lua")
        core.dll.start_duel(core.duel, 5 << 16)
        for _ in range(5000):
            result = core.dll.process(core.duel)
            buf = C.create_string_buffer(131072)
            size = core.dll.get_message(core.duel, buf)
            if size:
                messages.append(bytes(buf[:size]).hex())
                if buf.raw[0] == 1:
                    raise RuntimeError(f"native MSG_RETRY after {used} responses: {messages[-3:]}")
            if any('"name":"scenario.done"' in message for message in decode(core.logs)):
                finished = True
                break
            if core.errors or any(log["type"] == 1 for log in core.logs):
                break
            # The legacy API also yields on emitted messages before an input request.
            prompt = size and buf.raw[0] in (10,11,12,13,14,15,16,18,19,20,22,23,24,25,26,140,141,142,143,144)
            if result & 0x10000000 and prompt:
                if used >= len(case["responses"]):
                    raise RuntimeError(f"unhandled response {used}: {messages[-1:]}")
                response = case["responses"][used]
                used += 1
                if isinstance(response, list):
                    packed = C.create_string_buffer(bytes(response), 512)
                    core.dll.set_responseb(core.duel, packed)
                else:
                    core.dll.set_responsei(core.duel, response)
            if result & 0x20000000:
                break
        parsed = {"events": [], "states": [], "errors": list(core.errors)}
        for message in decode(core.logs):
            if message.startswith("SM_EVENT "):
                try:
                    parsed["events"].append(json.loads(message[9:]))
                except ValueError:
                    parsed["errors"].append("invalid observation: " + message)
            elif message.startswith("SM_STATE "):
                try:
                    parsed["states"].append(json.loads(message[9:]))
                except ValueError:
                    parsed["errors"].append("invalid state: " + message)
        parsed["errors"].extend(log["message"] for log in core.logs if log["type"] == 1)
        if not finished:
            parsed["errors"].append("scenario did not finish")
        if used != len(case["responses"]):
            parsed["errors"].append(f"responses consumed {used}/{len(case['responses'])}")
        parsed.update({"messages": messages, "responses_used": used, "loaded": loaded})
        return parsed
    finally:
        core.close()
