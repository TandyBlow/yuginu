"""Generate Lua that can disable registered effects by metadata."""


def _lua(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(v, dict):
        items = [f"{k}={_lua(x)}" for k, x in v.items() if x is not None]
        return "{" + ",".join(items) + "}"
    if isinstance(v, (list, tuple)):
        return "{" + ",".join(_lua(x) for x in v) + "}"
    raise TypeError(f"cannot encode {type(v)}")


HOOK_TEMPLATE = r'''
SM = SM or {}
SM.blocked = SM.blocked or {}
SM.block_specs = __SPECS__
local function _bget(fn)
  local ok, v = pcall(fn)
  if ok then return v end
  return nil
end
local function _match_one(sp, hc, desc, code, typ, rng, lab, cat, prop, where)
  if sp.where ~= nil and sp.where ~= where then return false end
  if sp.owner_code ~= nil and sp.owner_code ~= hc then return false end
  if sp.desc ~= nil and sp.desc ~= desc then return false end
  if sp.desc_owner_code ~= nil then
    if desc == nil or desc <= 0 or math.floor(desc / 16) ~= sp.desc_owner_code then return false end
  end
  if sp.desc_index ~= nil then
    if desc == nil or desc <= 0 or (desc % 16) ~= sp.desc_index then return false end
  end
  if sp.code ~= nil and sp.code ~= code then return false end
  if sp.type ~= nil and sp.type ~= typ then return false end
  if sp.type_has ~= nil then
    if typ == nil or bit.band(typ, sp.type_has) ~= sp.type_has then return false end
  end
  if sp.range ~= nil and sp.range ~= rng then return false end
  if sp.label ~= nil and sp.label ~= lab then return false end
  if sp.category ~= nil and sp.category ~= cat then return false end
  if sp.property ~= nil and sp.property ~= prop then return false end
  return true
end
local function _should_block(c, e, where)
  local hc = _bget(function() return c:GetOriginalCode() end)
  local desc = _bget(function() return e:GetDescription() end)
  local code = _bget(function() return e:GetCode() end)
  local typ = _bget(function() return e:GetType() end)
  local rng = _bget(function() return e:GetRange() end)
  local lab = _bget(function() return e:GetLabel() end)
  local cat = _bget(function() return e:GetCategory() end)
  local prop = _bget(function() return e:GetProperty() end)
  for _, sp in ipairs(SM.block_specs) do
    if _match_one(sp, hc, desc, code, typ, rng, lab, cat, prop, where) then
      local rec = string.format("where=%s;owner=%s;desc=%s;code=%s;type=%s",
        tostring(where), tostring(hc), tostring(desc), tostring(code), tostring(typ))
      table.insert(SM.blocked, rec)
      Debug.Message("BLOCKED " .. rec)
      return true
    end
  end
  return false
end
if #SM.block_specs > 0 then
  local _orig_cre = Card.RegisterEffect
  Card.RegisterEffect = function(c, e, ...)
    if _should_block(c, e, "card") then return false end
    return _orig_cre(c, e, ...)
  end
  local _orig_dre = Duel.RegisterEffect
  Duel.RegisterEffect = function(e, p, ...)
    local h = _bget(function() return e:GetHandler() end)
    if _should_block(h, e, "duel") then return false end
    return _orig_dre(e, p, ...)
  end
end
'''


def block_hook_lua(spec):
    specs = spec.get("block_effects") or []
    return HOOK_TEMPLATE.replace("__SPECS__", _lua(list(specs)))
