"""Read-only Lua snapshot emitted through framed Debug.Message chunks."""

SNAP_DEF = r'''
SM = SM or {}
SM.serial = SM.serial or 0
function SM.snap()
  local function js(v)
    local t=type(v)
    if t=='number' or t=='boolean' then return tostring(v) end
    if t=='nil' then return 'null' end
    if t=='table' then
      local a={}
      for i=1,#v do a[#a+1]=js(v[i]) end
      return '['..table.concat(a,',')..']'
    end
    return '"'..tostring(v)..'"'
  end
  local function cards(p, loc)
    local g=Duel.GetFieldGroup(p,loc,0)
    local out={}
    local c=g:GetFirst()
    while c do
      local ov={}
      if loc==LOCATION_MZONE then
        local og=c:GetOverlayGroup()
        local o=og:GetFirst()
        while o do table.insert(ov,o:GetOriginalCode()); o=og:GetNext() end
      end
      table.insert(out,{c:GetOriginalCode(),c:GetSequence(),c:GetPosition(),
        (c:IsDisabled() and 1 or 0),ov})
      c=g:GetNext()
    end
    return out
  end
  local function deck(p)
    local g=Duel.GetFieldGroup(p,LOCATION_DECK,0)
    local out={}
    local c=g:GetFirst()
    while c do
      table.insert(out,{c:GetOriginalCode(),c:GetSequence()})
      c=g:GetNext()
    end
    return out
  end
  local arr={Duel.GetTurnPlayer(),Duel.GetTurnCount(),Duel.GetCurrentPhase(),
    Duel.GetLP(0),Duel.GetLP(1),
    Duel.GetFieldGroupCount(0,LOCATION_DECK,0),Duel.GetFieldGroupCount(1,LOCATION_DECK,0)}
  for p=0,1 do
    for _,loc in ipairs({LOCATION_HAND,LOCATION_MZONE,LOCATION_SZONE,LOCATION_GRAVE,
                         LOCATION_REMOVED,LOCATION_EXTRA}) do
      table.insert(arr,cards(p,loc))
    end
  end
  local ns,acts={},{}
  for p=0,1 do
    local ok,val=pcall(Duel.GetActivityCount,p,2)
    table.insert(ns,ok and val or -1)
    local row={}
    for i=0,7 do
      local ok2,v=pcall(Duel.GetActivityCount,p,i)
      row[i+1]=ok2 and v or -1
    end
    table.insert(acts,row)
  end
  table.insert(arr,ns)
  table.insert(arr,{deck(0),deck(1)})
  table.insert(arr,acts)
  local s=js(arr)
  SM.serial=SM.serial+1
  local count=math.ceil(#s/96)
  for i=1,count do
    local part=s:sub((i-1)*96+1,i*96):gsub('.',function(c) return string.format('%02x',string.byte(c)) end)
    Debug.Message('SNAP_FRAME '..SM.serial..':'..i..':'..count..':'..part)
  end
end
'''


def decode_logs(logs):
    parts, count, serial = {}, None, None
    for entry in logs:
        text = entry["message"] if isinstance(entry, dict) else entry
        if not text.startswith("SNAP_FRAME "):
            continue
        a, b, c, h = text[11:].split(":", 3)
        a, b, c = int(a), int(b), int(c)
        serial, count = a, c
        parts[b] = bytes.fromhex(h)
    if count is None or len(parts) != count:
        raise ValueError(f"incomplete snapshot frames: {len(parts)}/{count}")
    return serial, b"".join(parts[i] for i in range(1, count + 1)).decode("utf-8")
