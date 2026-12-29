-- Read-only timeline inspection, opt-in. Default target is TVPN's 29.97 FPS.
-- Console override: GG_EXPECTED_FPS = 24 (optional, no project settings change).
local function is_object(v)
  local t = type(v)
  return t == "table" or t == "userdata"
end
local function safe(fn)
  local ok, v = pcall(fn)
  if ok then return v end
  return nil
end
local function number(v)
  if type(v) ~= "number" and type(v) ~= "string" then return nil end
  local n = tonumber(v)
  if n == nil or n ~= n or n == math.huge or n == -math.huge then return nil end
  return n
end
local function text_value(v)
  if type(v) ~= "string" and type(v) ~= "number" then return "indisponivel" end
  return (tostring(v):gsub("%c"," "))
end
local function show(label, value)
  print(label .. ": " .. text_value(value))
  return value
end
local function stop(reason)
  print("STATUS: BLOQUEADO (" .. reason .. "); nenhuma alteracao")
  return false, reason
end

local target_raw = rawget(_G, "GG_EXPECTED_FPS")
if target_raw == nil then target_raw = 29.97 end
local target = number(target_raw)
if not target or target <= 0 then return stop("FPS_ALVO_INVALIDO") end
show("Lua", _VERSION)
show("FPS alvo", target)
show("Biblioteca io", type(rawget(_G, "io")))

local r = rawget(_G, "resolve")
if not is_object(r) then
  local f = rawget(_G, "Resolve")
  if type(f) == "function" then r=safe(function() return f() end) end
end
if not is_object(r) then
  local b = rawget(_G, "bmd")
  if is_object(b) then
    r=safe(function()
      local f=b.scriptapp
      if type(f)=="function" then return f("Resolve") end
    end)
  end
end
if not is_object(r) then return stop("RESOLVE_INDISPONIVEL") end
local pm=safe(function() return r:GetProjectManager() end)
if not is_object(pm) then return stop("GERENCIADOR_INDISPONIVEL") end
local p=safe(function() return pm:GetCurrentProject() end)
if not is_object(p) then return stop("PROJETO_INDISPONIVEL") end
local t=safe(function() return p:GetCurrentTimeline() end)
if not is_object(t) then return stop("TIMELINE_INDISPONIVEL") end

local pn=show("Projeto", safe(function() return p:GetName() end))
local tn=show("Timeline", safe(function() return t:GetName() end))
local raw_fps=show("FPS timeline (bruto)", safe(function() return t:GetSetting("timelineFrameRate") end))
show("FPS projeto (somente referencia)", safe(function() return p:GetSetting("timelineFrameRate") end))
local start=number(show("Start frame (bruto)", safe(function() return t:GetStartFrame() end)))
local finish=number(show("End frame (bruto)", safe(function() return t:GetEndFrame() end)))
show("Start timecode", safe(function() return t:GetStartTimecode() end))
local video=number(show("Faixas video", safe(function() return t:GetTrackCount("video") end)))
local audio=number(show("Faixas audio", safe(function() return t:GetTrackCount("audio") end)))
local actual=number(raw_fps)
if not actual or actual <= 0 then return stop("FPS_TIMELINE_INDISPONIVEL") end
if math.abs(actual-target) >= 0.0005 then return stop("FPS_DIVERGENTE") end
if type(pn)~="string" or pn=="" or type(tn)~="string" or tn=="" or
   not start or not finish or finish<start or not video or not audio or
   video<0 or audio<0 or video%1~=0 or audio%1~=0 then
  return stop("METADADOS_INCOMPLETOS")
end
print("STATUS: FPS_COMPATIVEL; preflight somente leitura, nao autoriza edicao")
return true, "FPS_COMPATIVEL"
