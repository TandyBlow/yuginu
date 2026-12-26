"""Lua owner/controller probe per snapshot (exact original owner)."""
import json

OWNER_LUA = r'''
SM = SM or {}
SM.serialOwner = (SM.serialOwner or 0) + 1
local out = {}
local function walk(p, loc)
  local g = Duel.GetFieldGroup(p, loc, 0)
  local c = g:GetFirst()
  while c do
    table.insert(out, {c:GetFieldID(), c:GetOwner(), c:GetControler(), c:GetOriginalCode()})
    if loc == LOCATION_MZONE then
      local og = c:GetOverlayGroup()
      local o = og:GetFirst()
      while o do
        table.insert(out, {o:GetFieldID(), o:GetOwner(), o:GetControler(), o:GetOriginalCode()})
        o = og:GetNext()
      end
    end
    c = g:GetNext()
  end
end
for p = 0, 1 do
  for _, loc in ipairs({LOCATION_HAND, LOCATION_MZONE, LOCATION_SZONE,
                        LOCATION_GRAVE, LOCATION_REMOVED, LOCATION_EXTRA,
                        LOCATION_FZONE}) do
    walk(p, loc)
  end
end
local parts = {}
for i = 1, #out do
  local r = out[i]
  parts[#parts + 1] = r[1] .. ':' .. r[2] .. ':' .. r[3] .. ':' .. r[4]
end
local s = table.concat(parts, ',')
local count = math.ceil(math.max(1, #s) / 220)
for i = 1, count do
  local part = s:sub((i - 1) * 220 + 1, i * 220)
  Debug.Message('R258_OWNER ' .. SM.serialOwner .. ':' .. i .. ':' .. count .. ':' .. part)
end
'''


def capture_owners(session):
    """Return {fid: owner_player} for all currently visible cards/overlays."""
    before = len(session.core.logs)
    session.extras["r258_owner.lua"] = OWNER_LUA.encode()
    session.core.load("r258_owner.lua")
    parts, count, serial = {}, None, None
    for entry in session.core.logs[before:]:
        text = entry["message"] if isinstance(entry, dict) else entry
        if not text.startswith("R258_OWNER "):
            continue
        try:
            ser, idx, total, chunk = text[len("R258_OWNER "):].split(":", 3)
        except ValueError:
            continue
        count = int(total)
        parts[int(idx)] = chunk
    if count is None or len(parts) != count:
        return {}
    raw = "".join(parts[i] for i in range(1, count + 1))
    out = {}
    for row in raw.split(","):
        if not row:
            continue
        try:
            fid, owner, ctrl, code = [int(x) for x in row.split(":")]
        except ValueError:
            continue
        out[fid] = owner
    return out
