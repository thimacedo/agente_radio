local preflight = assert(loadfile(arg[1] or 'resolve_preflight.lua'))
-- Pure mocks. No actual Resolve, files, device or network calls.
local function run_case(label, cfg, expected)
  local oldprint = print
  local log, called = {}, {}
  print=function(s) log[#log+1]=s end
  local function guarded(methods)
    return setmetatable(methods,{__index=function(_,k)
      called[#called+1]=k
      error("unexpected method: " .. tostring(k))
    end})
  end
  local t=guarded({
    GetName=function() return "Mock Timeline" end,
    GetSetting=function(_,k) assert(k=="timelineFrameRate")
      if cfg.setting_error then error("missing") end
      return cfg.fps
    end,
    GetStartFrame=function() return 0 end,
    GetEndFrame=function() if not cfg.missing_end then return 1800 end end,
    GetStartTimecode=function() return "00:00:00:00" end,
    GetTrackCount=function(_,k) assert(k=="video" or k=="audio"); return 2 end
  })
  local p=guarded({
    GetName=function() return "Mock Project" end,
    GetSetting=function(_,k) assert(k=="timelineFrameRate"); return "29.97" end,
    GetCurrentTimeline=function() if not cfg.missing_timeline then return t end end
  })
  local pm=guarded({GetCurrentProject=function() if not cfg.missing_project then return p end end})
  local r=guarded({GetProjectManager=function() if not cfg.missing_manager then return pm end end})
  resolve=nil; Resolve=nil; bmd=nil; GG_EXPECTED_FPS=cfg.target
  if cfg.resolve==false then
    bmd=cfg.bad_bmd
  elseif cfg.route=="Resolve" then Resolve=function() return r end
  elseif cfg.route=="bmd" then bmd={scriptapp=function(name) assert(name=="Resolve"); return r end}
  elseif cfg.route=="scalar_fallback" then resolve=7; Resolve=function() return r end
  else resolve=r end
  local ok,result,reason=pcall(preflight)
  print=oldprint
  assert(ok,label..": unhandled error: "..tostring(result))
  assert(reason==expected,label..": expected "..expected..", got "..tostring(reason))
  assert(result==(expected=="FPS_COMPATIVEL"),label..": wrong boolean")
  assert(#called==0,label..": unexpected method "..tostring(called[1]))
  assert(log[#log]:find("STATUS:",1,true), label..": no status")
  print("PASS "..label.." -> "..reason)
end
local cases = {
  {"TVPN default 29.97", {fps="29.97"}, "FPS_COMPATIVEL"},
  {"24 mismatch", {fps="24"}, "FPS_DIVERGENTE"},
  {"explicit target 24", {fps=24,target=24}, "FPS_COMPATIVEL"},
  {"rational NTSC float", {fps=30000/1001}, "FPS_COMPATIVEL"},
  {"missing timeline FPS, project 29.97", {}, "FPS_TIMELINE_INDISPONIVEL"},
  {"throwing timeline FPS", {setting_error=true}, "FPS_TIMELINE_INDISPONIVEL"},
  {"ambiguous string", {fps="29.97 DF"}, "FPS_TIMELINE_INDISPONIVEL"},
  {"invalid numeric", {fps=math.huge}, "FPS_TIMELINE_INDISPONIVEL"},
  {"invalid target", {fps=29.97,target="invalid"}, "FPS_ALVO_INVALIDO"},
  {"missing Resolve", {resolve=false}, "RESOLVE_INDISPONIVEL"},
  {"invalid bmd", {resolve=false,bad_bmd=7}, "RESOLVE_INDISPONIVEL"},
  {"missing manager", {missing_manager=true}, "GERENCIADOR_INDISPONIVEL"},
  {"missing project", {missing_project=true}, "PROJETO_INDISPONIVEL"},
  {"missing timeline", {missing_timeline=true}, "TIMELINE_INDISPONIVEL"},
  {"missing end frame", {fps=29.97,missing_end=true}, "METADADOS_INCOMPLETOS"},
  {"Resolve() fallback", {fps=29.97,route="Resolve"}, "FPS_COMPATIVEL"},
  {"bmd fallback", {fps=29.97,route="bmd"}, "FPS_COMPATIVEL"},
  {"invalid global resolve, safe fallback", {fps=29.97,route="scalar_fallback"}, "FPS_COMPATIVEL"}
}
for _,c in ipairs(cases) do run_case(c[1],c[2],c[3]) end
resolve=nil; Resolve=nil; bmd=nil; GG_EXPECTED_FPS=nil
print("TOTAL "..#cases.."/"..#cases.." PASS")
