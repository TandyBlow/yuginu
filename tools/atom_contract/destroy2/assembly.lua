-- Observation only: forward all original functions unchanged; no callback execution.
function AC_name(fn)
 if type(fn)~='function' then return nil end
 local names={}
 for key,tab in pairs(_G) do
  if type(key)=='string' and type(tab)=='table' and
   (key=='Auxiliary' or key:match('^c%d+$')) then
   for field,value in pairs(tab) do
    if value==fn and type(field)=='string' then names[#names+1]=key..'.'..field end
   end
  end
 end
 table.sort(names)
 return names
end
local global_effect=Effect.GlobalEffect
Effect.GlobalEffect=function(...)
 local e=global_effect(...)
 SM.id(e);SM.effects[#SM.effects+1]=e
 SM.log('Effect.GlobalEffect',e)
 return e
end
for _,role in ipairs({'SetOperation','SetCondition','SetCost','SetTarget','SetValue'}) do
 local original=Effect[role]
 Effect[role]=function(e,...)
  local value=select(1,...)
  if type(value)=='function' then SM.log('callback.names',e,role,AC_name(value)) end
  return original(e,...)
 end
end
function AC_run(cid)
 Debug.ReloadFieldBegin(0)
 Debug.SetPlayerInfo(0,8000,0,0)
 Debug.SetPlayerInfo(1,8000,0,0)
 local c=Debug.AddCard(cid,0,0,LOCATION_HAND,0,POS_FACEDOWN)
 if not c then error('Debug.AddCard returned nil') end
 for _,e in ipairs(SM.effects) do
  SM.log('assembled.effect',e,e:GetOwner(),e:GetHandler(),e:GetCode(),e:GetType(),e:GetProperty(),e:GetRange())
  for _,role in ipairs({'Operation','Condition','Cost','Target'}) do
   local fn=e['Get'..role](e)
   if fn then SM.log('assembled.callback',e,role,AC_name(fn)) end
  end
 end
 SM.log('assembly.done',cid)
end
