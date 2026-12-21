"""Lua hooks for stable effect-registry capture (legacy helpers)."""
HOOK_LUA = r'''
SM = SM or {}
SM.dyn = SM.dyn or {}
SM.playeff = SM.playeff or {}
SM.flags = SM.flags or {}
local function _fid(c)
  local fid = 0
  pcall(function() fid = c:GetFieldID() end)
  if fid and fid ~= 0 then return fid end
  return nil
end
local _orig_cre = Card.RegisterEffect
Card.RegisterEffect = function(c, e, ...)
  local ok = _orig_cre(c, e, ...)
  local k = _fid(c)
  if k then
    local ok1, code = pcall(function() return e:GetCode() end)
    local ok2, typ = pcall(function() return e:GetType() end)
    local ok3, rng = pcall(function() return e:GetRange() end)
    local ok4, prop = pcall(function() return e:GetProperty() end)
    SM.dyn[k] = SM.dyn[k] or {}
    table.insert(SM.dyn[k], {tonumber(code) or -1, tonumber(typ) or -1,
      tonumber(rng) or -1, tonumber(prop) or -1, Duel.GetTurnCount()})
  end
  return ok
end
local _orig_dre = Duel.RegisterEffect
Duel.RegisterEffect = function(e, p, ...)
  local ok = _orig_dre(e, p, ...)
  local ok1, code = pcall(function() return e:GetCode() end)
  local ok2, typ = pcall(function() return e:GetType() end)
  local k = p or -1
  SM.playeff[k] = SM.playeff[k] or {}
  table.insert(SM.playeff[k], {tonumber(code) or -1, tonumber(typ) or -1, Duel.GetTurnCount()})
  return ok
end
local _orig_crf = Card.RegisterFlagEffect
Card.RegisterFlagEffect = function(c, code, ...)
  local ok = _orig_crf(c, code, ...)
  local k = _fid(c)
  if k then
    SM.flags[k] = SM.flags[k] or {}
    local cur = SM.flags[k][code]
    if cur then cur[1] = cur[1] + 1
    else SM.flags[k][code] = {1, Duel.GetTurnCount()} end
  end
  return ok
end
local _orig_drf = Duel.RegisterFlagEffect
Duel.RegisterFlagEffect = function(p, code, ...)
  local ok = _orig_drf(p, code, ...)
  local k = -1 - (p or 0)
  SM.flags[k] = SM.flags[k] or {}
  local cur = SM.flags[k][code]
  if cur then cur[1] = cur[1] + 1
  else SM.flags[k][code] = {1, Duel.GetTurnCount()} end
  return ok
end
function SM.turnnow()
  Debug.Message('TURN '..Duel.GetTurnCount())
end
'''
