"""El addon en un Lua 5.1 de pruebas (lupa) con la API del juego simulada.

pip install lupa pytest
"""
import calendar
import pathlib
import sys
import time

import pytest

lupa = pytest.importorskip("lupa")
from lupa import lua51  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
sys.path.insert(0, str(ROOT / "tests"))
from test_parity import load  # noqa: E402
from wts.analysis import analyze, encode  # noqa: E402
from wts.build import house_block  # noqa: E402

KEY = "pvp-forever-eu/alliance"
# Miércoles 23 dic 2026, 12:00 UTC
NOW = calendar.timegm((2026, 12, 23, 12, 0, 0))

STUBS = r'''
OUT = {}
local function out(s) OUT[#OUT+1] = s end
NOW = 0
date = function(f, t) return os.date(f, t or NOW) end
time = function(t) if t then return os.time(t) end return NOW end
FACTION = 'Alliance'
UnitFactionGroup = function() return FACTION end
RULES = { pvp = true }
REGION = 'EU'
Enum = { TooltipDataType = { Item = 0 }, GameRule = { RPRuleset = 'rp', PvPRuleset = 'pvp', HardcoreRuleset = 'hc' } }
C_GameRules = { IsGameRuleActive = function(r) return RULES[r] == true end }
GetCurrentRegionName = function() return REGION end
SHIFT = false
IsShiftKeyDown = function() return SHIFT end
GetCoinTextureString = function(c) return string.format("[%dc]", c) end
GetItemInfo = function(x) if type(x) == "number" then return "Objeto"..x, "|Hitem:"..x..":0|h[Objeto"..x.."]|h" end end
DEFAULT_CHAT_FRAME = { AddMessage = function(self, m) out("CHAT " .. m) end }
SlashCmdList = {}
LOADED = {}
DATA_ADDON_SRC = nil
C_AddOns = { LoadAddOn = function(name) LOADED[#LOADED+1] = name; if DATA_ADDON_SRC then assert(loadstring(DATA_ADDON_SRC))() end end }
TooltipDataProcessor = { AddTooltipPostCall = function(t, f) POSTCALL = f end }
local function newTooltip(name)
  return { AddLine = function(self, t) out(name .. " | " .. tostring(t)) end,
    AddDoubleLine = function(self, a, b) out(name .. " | " .. tostring(a) .. " <> " .. tostring(b)) end,
    Show = function() end, IsShown = function() return true end, IsForbidden = function() return false end,
    GetOwner = function() return OWNER end, GetItem = function() return nil end,
    SetOwner = function() end, ClearAllPoints = function() end, SetPoint = function() end, GetTop = function() return 300 end,
    Hide = function() out(name .. " HIDE") end, hooks = {},
    HookScript = function(self, k, fn) self.hooks[k] = fn end }
end
UIParent = { GetHeight = function() return 768 end }
GameTooltip = newTooltip("TT"); ItemRefTooltip = newTooltip("REF")
ONENTER = 0
OWNER = { GetScript = function() return function() ONENTER = ONENTER + 1 end end }
local handlers = {}
CreateFrame = function(kind) if kind == "GameTooltip" then return newTooltip("WHY") end; local f = {}; f.RegisterEvent = function() end; f.SetScript = function(self, k, fn) handlers[k] = fn end; return f end
FIRE = function(ev, ...) handlers.OnEvent(nil, ev, ...) end
BAGS = { [0] = { {itemID=2775, isBound=false, quality=1, stackCount=12, hyperlink="[Mineral de plata]"},
                 {itemID=2318, isBound=false, quality=1, stackCount=20, hyperlink="[Cuero ligero]"},
                 {itemID=6948, isBound=true,  quality=1, stackCount=1,  hyperlink="[Piedra de hogar]"},
                 {itemID=99999, isBound=false, quality=2, stackCount=1, hyperlink="[Algo sin datos]"} } }
C_Container = { GetContainerNumSlots = function(b) return BAGS[b] and #BAGS[b] or 0 end,
                GetContainerItemInfo = function(b, s) return BAGS[b] and BAGS[b][s] end }
'''


def lines_for(ids):
    return {i: encode(analyze(load(ROOT / "tests" / "fixtures" / f"{i}.json"))) for i in ids}


def make(local_updated=None, cf_updated=None, cf_items=None):
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(STUBS)
    lua.execute(f"NOW = {NOW}")
    run = lua.eval("function(src, name) return assert(loadstring(src, name))('WhenToSell', {}) end")
    local = "WhenToSell_Houses = WhenToSell_Houses or {}\n"
    if local_updated:
        local += house_block(KEY, lines_for([2775, 2318]), local_updated, 42).replace('"curseforge"', '"local"')
    if cf_updated:
        src = "WhenToSell_Houses = WhenToSell_Houses or {}\n" + house_block(KEY, lines_for(cf_items or [2775]), cf_updated, 42)
        lua.globals().DATA_ADDON_SRC = src
    run(local, "Datos.lua")
    run((ROOT / "WhenToSell" / "WhenToSell.lua").read_text(encoding="utf-8"), "WhenToSell.lua")

    def do(code):
        lua.execute("OUT = {}")
        lua.execute(code)
        return "\n".join(lua.globals().OUT.values())
    return lua, do


def test_login_loads_data_addon_and_tooltip():
    lua, do = make(local_updated=NOW - 3600)
    out = do("FIRE('PLAYER_LOGIN')")
    assert "listo" in out
    assert list(lua.globals().LOADED.values()) == ["WhenToSell_Data"]
    tt = do("POSTCALL(GameTooltip, {id = 2775})")
    assert "WhenToSell" in tt and "Mejor momento" in tt and "Precio normal" in tt
    assert do("POSTCALL(GameTooltip, {id = 99999})") == ""
    assert do("POSTCALL({}, {id = 2775})") == ""


def test_hours_shown_in_local_time():
    """Los datos van en UTC; el addon enseña la hora del PC."""
    _, do = make(local_updated=NOW - 3600)
    do("FIRE('PLAYER_LOGIN')")
    out = do("SlashCmdList.WHENTOSELL('2775')")
    off = round((calendar.timegm(time.localtime(NOW)) - NOW) / 3600)
    assert f"ahora (mié {12 + off} h)" in out
    assert "Mejores momentos de la semana" in out and "Peor momento" in out


def test_newest_source_wins():
    lua, do = make(local_updated=NOW - 10 * 86400, cf_updated=NOW - 3600, cf_items=[2775])
    do("FIRE('PLAYER_LOGIN')")
    info = do("SlashCmdList.WHENTOSELL('info')")
    assert "CurseForge" in info and "1 objetos" in info
    lua, do = make(local_updated=NOW - 3600, cf_updated=NOW - 5 * 86400, cf_items=[2775])
    do("FIRE('PLAYER_LOGIN')")
    assert "Actualizar.bat" in do("SlashCmdList.WHENTOSELL('info')")


def test_stale_data_warning():
    _, do = make(cf_updated=NOW - 6 * 86400)
    out = do("FIRE('PLAYER_LOGIN')")
    assert "antiguos" in out and "CurseForge" in out
    assert "Datos de hace 6 días" in do("POSTCALL(GameTooltip, {id = 2775})")


def test_shift_reasons_and_bags():
    _, do = make(local_updated=NOW - 3600)
    do("FIRE('PLAYER_LOGIN')")
    out = do("SHIFT = true; POSTCALL(GameTooltip, {id = 2318}); SHIFT = false")
    assert len([x for x in out.splitlines() if x.startswith("WHY |")]) >= 2
    link = do("POSTCALL(ItemRefTooltip, {id = 2318})")
    assert "Mantén Mayús" not in link and len(link.splitlines()) >= 5
    bags = do("SlashCmdList.WHENTOSELL('')")
    assert "[Mineral de plata] x12" in bags and "[Cuero ligero] x20" in bags
    assert "Piedra de hogar" not in bags and "1 objeto sin datos" in bags


def test_shift_never_touches_the_games_buttons():
    """Volver a llamar al OnEnter de un botón de las barras lo contamina y el juego da errores sin parar."""
    lua, do = make(local_updated=NOW - 3600)
    do("FIRE('PLAYER_LOGIN')")
    press, release = "FIRE('MODIFIER_STATE_CHANGED', 'LSHIFT', 1)", "FIRE('MODIFIER_STATE_CHANGED', 'LSHIFT', 0)"
    assert do(press) == ""   # un hechizo o un botón: no hay objeto, no se hace nada
    do("POSTCALL(GameTooltip, {id = 2318})")
    assert "WHY |" in do(press)
    assert "WHY HIDE" in do(release)
    do("GameTooltip.hooks.OnTooltipCleared()")
    assert "WHY |" not in do(press)
    assert lua.globals().ONENTER == 0


def test_week_edges():
    _, do = make(local_updated=NOW - 3600)
    do("FIRE('PLAYER_LOGIN')")
    for t in (calendar.timegm((2026, 12, 27, 0, 0, 0)), calendar.timegm((2026, 12, 26, 23, 59, 0))):
        out = do(f"NOW = {t}; POSTCALL(GameTooltip, {{id = 2318}}); SlashCmdList.WHENTOSELL('2318')")
        assert "WhenToSell" in out and "nil" not in out


def test_other_houses():
    _, do = make(local_updated=NOW - 3600)
    assert "todavía no hay datos" in do("FACTION = 'Horde'; FIRE('PLAYER_LOGIN')")
    assert do("POSTCALL(GameTooltip, {id = 2318})") == ""
    assert "Hardcore" in do("FACTION = 'Alliance'; RULES = { hc = true }; FIRE('PLAYER_LOGIN')")
    assert "rp-pvp-forever-eu/alliance" in do("RULES = { rp = true, pvp = true }; FIRE('PLAYER_LOGIN')")


def test_no_data_at_all():
    _, do = make()
    assert "todavía no hay datos" in do("FIRE('PLAYER_LOGIN')")
    assert "todavía no hay datos" in do("SlashCmdList.WHENTOSELL('')")


def test_data_older_than_30_days_is_not_used():
    _, do = make(cf_updated=NOW - 31 * 86400)
    out = do("FIRE('PLAYER_LOGIN')")
    assert "más de 30 días" in out
    assert do("POSTCALL(GameTooltip, {id = 2775})") == ""


def test_source_is_named():
    _, do = make(cf_updated=NOW - 3600)
    do("FIRE('PLAYER_LOGIN')")
    assert "API de Blizzard" in do("SlashCmdList.WHENTOSELL('info')")
