-- Native observation only: wrappers forward to the same engine functions unchanged.
SM={events={},refs={},ids=setmetatable({},{__mode="k"}),next_id=0,effects={}}
SM.serial=0
function SM.output(text)
  SM.serial=SM.serial+1
  local count=math.ceil(#text/96)
  for i=1,count do
    local part=text:sub((i-1)*96+1,i*96):gsub('.',function(c) return string.format('%02x',string.byte(c)) end)
    Debug.Message('SM_FRAME '..SM.serial..':'..i..':'..count..':'..part)
  end
end
function SM.id(v)
  if not SM.ids[v] then SM.next_id=SM.next_id+1;SM.ids[v]=SM.next_id;SM.refs[SM.next_id]=v end
  return SM.ids[v]
end
function SM.quote(s)
  return '"'..s:gsub('[%z\1-\31\\"]',function(c) return string.format('\\u%04x',string.byte(c)) end)..'"'
end
function SM.encode(v)
  local t=type(v)
  if t=='nil' then return 'null' end
  if t=='boolean' or t=='number' then return tostring(v) end
  if t=='string' then return SM.quote(v) end
  if t=='function' then return '{"kind":"function"}' end
  if t=='userdata' then
    local mt=getmetatable(v)
    local kind=(mt==Card or v.GetOriginalCode~=nil) and 'card' or mt==Effect and 'effect' or mt==Group and 'group' or 'userdata'
    return '{"kind":'..SM.quote(kind)..',"ref":'..SM.id(v)..(kind=='card' and ',"code":'..v:GetOriginalCode() or '')..'}'
  end
  if t=='table' then
    local out={}
    for i=1,#v do out[#out+1]=SM.encode(v[i]) end
    return '['..table.concat(out,',')..']'
  end
  error('unserializable '..t)
end
function SM.pack(...)
  local out={}
  for i=1,select('#',...) do out[i]=SM.encode(select(i,...)) end
  return '['..table.concat(out,',')..']'
end
function SM.log(name,...)
  local event='{"name":'..SM.quote(name)..',"args":'..SM.pack(...)..'}'
  SM.events[#SM.events+1]=event
  SM.output('SM_EVENT '..event)
end
local guard=false
function SM.wrap(tab,name,prefix)
  local original=tab[name]
  if type(original)~='function' then return end
  tab[name]=function(...)
    if not guard then
      guard=true
      SM.log(prefix..'.'..name,...)
      guard=false
    end
    return original(...)
  end
end
local create=Effect.CreateEffect
Effect.CreateEffect=function(c)
  local e=create(c);SM.id(c);SM.id(e);SM.effects[#SM.effects+1]=e
  SM.log('Effect.CreateEffect',c,e);return e
end
local clone=Effect.Clone
Effect.Clone=function(e)
  local out=clone(e);SM.id(out);SM.effects[#SM.effects+1]=out
  SM.log('Effect.Clone',e,out);return out
end
for k,v in pairs(Effect) do if type(v)=='function' and k:sub(1,3)=='Set' then SM.wrap(Effect,k,'Effect') end end
for _,k in ipairs({'RegisterEffect','EnableReviveLimit','SetSPSummonOnce','GetOriginalType','GetLink','IsStatus','CompleteProcedure','SetMaterial','SetHint'}) do SM.wrap(Card,k,'Card') end
for _,k in ipairs({'RegisterEffect','AddCustomActivityCounter','Recover','Draw','DiscardDeck','SendtoHand','SendtoDeck','Destroy','SpecialSummon','SpecialSummonStep','SpecialSummonComplete','ReleaseRitualMaterial','AnnounceNumber','TossDice','AnnounceRace','SetOperationInfo','BreakEffect','SelectTarget','SelectMatchingCard'}) do SM.wrap(Duel,k,'Duel') end
for _,k in ipairs({'AddCodeList','EnablePendulumAttribute','AddRitualProcGreater2','AddRitualProcUltimate'}) do SM.wrap(Auxiliary,k,'Auxiliary') end
function SM.rpc(f)
  SM.output('SM_RPC '..SM.pack(f()))
end
function SM.state(label)
  local fields={}
  for p=0,1 do
    for _,loc in ipairs({LOCATION_DECK,LOCATION_HAND,LOCATION_MZONE,LOCATION_SZONE,LOCATION_GRAVE,LOCATION_REMOVED,LOCATION_EXTRA}) do
      local g=Duel.GetFieldGroup(p,loc,0)
      local cards={}
      local c=g:GetFirst()
      while c do
        cards[#cards+1]={c:GetOriginalCode(),c:GetCode(),c:GetLocation(),c:GetSequence(),c:GetPosition(),c:GetRace()}
        c=g:GetNext()
      end
      fields[#fields+1]={p,loc,cards}
    end
  end
  SM.output('SM_STATE '..SM.encode({label,Duel.GetLP(0),Duel.GetLP(1),fields}))
end
