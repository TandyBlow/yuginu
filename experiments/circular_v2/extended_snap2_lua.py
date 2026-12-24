"""Lua definition for the extended snapshot SM.snap2."""
SNAP2_DEF = r'''
SM = SM or {}
SM.serial2 = SM.serial2 or 0
function SM.snap2()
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
      local ov,ovf={},{}
      if loc==LOCATION_MZONE then
        local og=c:GetOverlayGroup()
        local o=og:GetFirst()
        while o do
          table.insert(ov,o:GetOriginalCode())
          table.insert(ovf,o:GetFieldID())
          o=og:GetNext()
        end
      end
      if loc==LOCATION_MZONE then
        table.insert(out,{c:GetOriginalCode(),c:GetSequence(),c:GetPosition(),
          (c:IsDisabled() and 1 or 0),ov,c:GetFieldID(),ovf})
      else
        table.insert(out,{c:GetOriginalCode(),c:GetSequence(),c:GetPosition(),
          (c:IsDisabled() and 1 or 0),c:GetFieldID()})
      end
      c=g:GetNext()
    end
    return out
  end
  local function deck(p)
    local g=Duel.GetFieldGroup(p,LOCATION_DECK,0)
    local out={}
    local c=g:GetFirst()
    while c do
      table.insert(out,{c:GetOriginalCode(),c:GetSequence(),c:GetFieldID()})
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
  local keys={}
  for k,_ in pairs(SM.dyn or {}) do table.insert(keys,k) end
  table.sort(keys)
  local dyn={}
  for _,k in ipairs(keys) do table.insert(dyn,{k,SM.dyn[k]}) end
  table.insert(arr,dyn)
  keys={}
  for k,_ in pairs(SM.playeff or {}) do table.insert(keys,k) end
  table.sort(keys)
  local pe={}
  for _,k in ipairs(keys) do table.insert(pe,{k,SM.playeff[k]}) end
  table.insert(arr,pe)
  keys={}
  for k,_ in pairs(SM.flags or {}) do table.insert(keys,k) end
  table.sort(keys)
  local fl={}
  for _,k in ipairs(keys) do
    local codes={}
    for code,_ in pairs(SM.flags[k]) do table.insert(codes,code) end
    table.sort(codes)
    local row={}
    for _,code in ipairs(codes) do
      local v=SM.flags[k][code]
      table.insert(row,{code,v[1],v[2]})
    end
    table.insert(fl,{k,row})
  end
  table.insert(arr,fl)
  local restr={}
  for p=0,1 do
    local ok1,a=pcall(Duel.IsPlayerAffectedByEffect,p,EFFECT_CANNOT_SPECIAL_SUMMON)
    local ok2,b=pcall(Duel.IsPlayerAffectedByEffect,p,EFFECT_CANNOT_SUMMON)
    local ok3,c=pcall(Duel.IsPlayerAffectedByEffect,p,EFFECT_CANNOT_ACTIVATE)
    table.insert(restr,{p,(ok1 and a) and 1 or 0,(ok2 and b) and 1 or 0,(ok3 and c) and 1 or 0})
  end
  table.insert(arr,restr)
  local chain={}
  local n=Duel.GetCurrentChain()
  for i=0,n-1 do
    local function gi(k) local ok,v=pcall(Duel.GetChainInfo,i,k); return ok and v or -1 end
    local tcs={}
    local ok,tc=pcall(Duel.GetChainInfo,i,CHAININFO_TARGET_CARDS)
    if ok and tc then
      local x=tc:GetFirst()
      while x do table.insert(tcs,{x:GetOriginalCode(),x:GetFieldID()}); x=tc:GetNext() end
    end
    table.insert(chain,{gi(CHAININFO_TRIGGERING_CODE),gi(CHAININFO_TRIGGERING_CONTROLER),
      gi(CHAININFO_TRIGGERING_LOCATION),gi(CHAININFO_TRIGGERING_SEQUENCE),
      gi(CHAININFO_TRIGGERING_POSITION),tcs,gi(CHAININFO_TARGET_PLAYER),
      gi(CHAININFO_TARGET_PARAM),gi(CHAININFO_CHAIN_ID)})
  end
  table.insert(arr,chain)
  local fz={}
  for p=0,1 do
    local ok,fg=pcall(Duel.GetFieldGroup,p,LOCATION_FZONE,0)
    if ok and fg then
      local row={}
      local c=fg:GetFirst()
      while c do
        table.insert(row,{c:GetOriginalCode(),c:GetSequence(),c:GetPosition(),
          (c:IsDisabled() and 1 or 0),c:GetFieldID()})
        c=fg:GetNext()
      end
      table.insert(fz,row)
    else
      table.insert(fz,{})
    end
  end
  table.insert(arr,fz)
  table.insert(arr,SM.blocked or {})
  local ad={}
  for p=0,1 do
    local row={}
    local g=Duel.GetFieldGroup(p,LOCATION_MZONE,0)
    local c=g:GetFirst()
    while c do
      table.insert(row,{c:GetSequence(),c:GetAttack(),c:GetDefense(),c:GetPosition()})
      c=g:GetNext()
    end
    table.insert(ad,row)
  end
  table.insert(arr,ad)
  local s=js(arr)
  SM.serial2=SM.serial2+1
  local count=math.ceil(#s/220)
  for i=1,count do
    local part=s:sub((i-1)*220+1,i*220)
    Debug.Message('SNAP_RAW '..SM.serial2..':'..i..':'..count..':'..part)
  end
end
'''
