-- WhenToSell: cuándo vender cada cosa en la subasta, con su porqué.
--
-- Los datos llegan de dos sitios, y para tu subasta se usa el más reciente:
--  - la carpeta WhenToSell_Data (viene con el addon en CurseForge): precios de la API de Blizzard, cada semana;
--  - Datos.lua, que genera Actualizar.bat en tu PC (versión local, sin CurseForge).
-- Un addon no puede conectarse a internet ni ejecutar programas: los datos siempre vienen de esos archivos.
--
-- Todos los datos van en UTC (día de la semana 0 = domingo). El addon los muestra en la hora de tu PC.

local ADDON = ...
local format, floor, abs = string.format, math.floor, math.abs

local DAY = { "domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado" }
local DAY_S = { "dom", "lun", "mar", "mié", "jue", "vie", "sáb" }
local LOOKAHEAD = 48     -- horas en las que se busca el mejor momento
local MAX_AGE = 30 * 86400   -- los datos de más de 30 días no se usan (y las condiciones de la API de Blizzard no lo permiten)
local DATA_ADDON = "WhenToSell_Data"

local C_TITLE, C_GREEN, C_LGREEN, C_YELLOW, C_RED, C_GREY =
    "|cff66bbff", "|cff20ff20", "|cffa8f0a8", "|cffffd200", "|cffff6060", "|cff9d9d9d"

local function Round(x) return floor(x + 0.5) end

local function Signed(x)
    x = Round(x)
    if x > 0 then return "+" .. x .. "%" end
    return x .. "%"
end

local function Money(copper)
    copper = Round(copper or 0)
    if GetCoinTextureString then return GetCoinTextureString(copper) end
    local g, s, c = floor(copper / 10000), floor(copper / 100) % 100, copper % 100
    if g > 0 then return format("%do %dp %dc", g, s, c) end
    if s > 0 then return format("%dp %dc", s, c) end
    return c .. "c"
end

-- ===== Hora =====

local function AddHours(w, h, k)
    local total = (w * 24 + h + k) % 168
    return floor(total / 24), total % 24
end

-- Ahora, en UTC: día de la semana (0 = domingo) y hora
local function NowUTC()
    local t = date("!*t")
    return t.wday - 1, t.hour
end

-- Diferencia entre la hora de tu PC y UTC, en horas (con el horario de verano incluido)
local function UTCOffset()
    local now = time()
    local l, u = date("*t", now), date("!*t", now)
    u.isdst = l.isdst
    return Round((time(l) - time(u)) / 3600)
end

-- Un momento en UTC pasado a la hora de tu PC
local function ToLocal(w, h) return AddHours(w, h, UTCOffset()) end

-- ===== Subasta y datos =====

-- La subasta del personaje, como "pvp-forever-eu/alliance". nil si el juego no deja saber el modo del reino.
local function HouseKey()
    local mode
    local ok = pcall(function()
        local isActive, rule = C_GameRules.IsGameRuleActive, Enum.GameRule
        local rp, pvp = isActive(rule.RPRuleset), isActive(rule.PvPRuleset)
        if rule.HardcoreRuleset and isActive(rule.HardcoreRuleset) then mode = "hardcore"
        elseif rp and pvp then mode = "rp-pvp"
        elseif rp then mode = "rp"
        elseif pvp then mode = "pvp"
        else mode = "pve" end
    end)
    if not ok or not mode then return nil end
    local region = (GetCurrentRegionName and GetCurrentRegionName() or "EU"):lower()
    local faction = UnitFactionGroup and UnitFactionGroup("player")
    faction = (faction == "Alliance" and "alliance") or (faction == "Horde" and "horde") or "neutral"
    return mode .. "-forever-" .. region .. "/" .. faction
end

local houseKey   -- la subasta del personaje, al entrar al juego
local house      -- los datos elegidos para esa subasta
local expired    -- había datos de la subasta, pero todos de hace más de 30 días

-- De todos los datos cargados (WhenToSell_Houses), los más recientes de tu subasta
local function PickHouse()
    house, expired = nil, false
    local now = time()
    for _, h in ipairs(WhenToSell_Houses or {}) do
        if h.key == houseKey and type(h.items) == "string" then
            if now - (h.updated or 0) > MAX_AGE then
                expired = true
            elseif not house or (h.updated or 0) > (house.updated or 0) then
                house = h
            end
        end
    end
    if house and not house.index then
        house.index, house.cache = {}, {}
        for id, body in house.items:gmatch("(%d+)=([^;]+)") do house.index[tonumber(id)] = body end
    end
end

local function Data() return house end

local function Numbers(s, first, sep)
    local t, i = {}, first
    for v in s:gmatch(sep) do t[i] = tonumber(v); i = i + 1 end
    return t
end

-- Una línea del formato compacto: m,t,dias|h0..h23|hp0..hp23|hq0..hq23|d0..d6|idx:md:pos:neg:n:big:q,...
local function Parse(body)
    local p = {}
    for part in (body .. "|"):gmatch("(.-)|") do p[#p + 1] = part end
    local head = Numbers(p[1] or "", 1, "[^,]+")
    local e = { m = head[1], t = head[2], dias = head[3],
        h = Numbers(p[2] or "", 0, "[^,]+"), hp = Numbers(p[3] or "", 0, "[^,]+"),
        hq = Numbers(p[4] or "", 0, "[^,]+"), d = Numbers(p[5] or "", 0, "[^,]+"), s = {} }
    for chunk in (p[6] or ""):gmatch("[^,]+") do
        local f = Numbers(chunk, 1, "[^:]+")
        if f[1] then e.s[f[1]] = { f[2], f[3], f[4], f[5], f[6], f[7] } end
    end
    return e
end

local function Entry(id)
    local h = Data()
    if not (id and h) then return nil end
    local e = h.cache[id]
    if e == nil then
        local body = h.index[id]
        e = body and Parse(body) or false
        h.cache[id] = e
    end
    return e or nil
end

-- Las horas después del reinicio semanal (en UTC): Europa, miércoles desde las 4; América, martes desde las 15
local function AfterReset(w, h)
    if houseKey and houseKey:find("%-us/") then return (w == 2 and h >= 15) or (w == 3 and h <= 4) end
    return w == 3 and h >= 4 and h <= 17
end

-- ===== Análisis =====

-- Lo que suele subir o bajar el precio mínimo en un momento (día w, hora h, en UTC) frente a las 24 h de alrededor.
-- Usa esa hora de ese día de la semana cuando se repite en 2 de cada 3 semanas; si no, esa hora de todos los días.
-- Devuelve: porcentaje, "week" u "hour", y los datos de esa hora de ese día.
local function Value(e, w, h)
    local hourly = e.h and e.h[h] or 0
    local s = e.s and e.s[w * 24 + h]
    if s and s[4] >= 4 then
        local md, pos, neg, n = s[1], s[2], s[3], s[4]
        if md > hourly and pos / n >= 0.66 then return md, "week", s end
        if md < hourly and neg / n >= 0.66 then return md, "week", s end
    end
    return hourly, "hour", s
end

local function Verdict(p)
    if p >= 8 then return C_GREEN .. "VENDE AHORA|r" end
    if p >= 3 then return C_LGREEN .. "Buen momento|r" end
    if p > -3 then return C_YELLOW .. "Normal|r" end
    return C_RED .. "Espera|r"
end

-- El mejor momento de las próximas horas; si dos son parecidos, el más cercano
local function NextBest(e, hours)
    local w0, h0 = NowUTC()
    local best
    for k = 1, hours do
        local w, h = AddHours(w0, h0, k)
        local p, src, s = Value(e, w, h)
        if not best or p > best.p + 0.5 then best = { p = p, w = w, h = h, k = k, src = src, s = s } end
    end
    return best
end

-- El porqué de un momento (en UTC), en frases con la hora de tu PC
local function Reasons(e, w, h)
    local out = {}
    local p, src, s = Value(e, w, h)
    local lw, lh = ToLocal(w, h)
    local hourly = e.h and e.h[h] or 0
    local share = e.hp and e.hp[h] or 0
    local listings = e.hq and e.hq[h]

    if src == "week" then
        local md, pos, neg, n, big, q = s[1], s[2], s[3], s[4], s[5], s[6]
        if md > hourly then
            out[#out + 1] = format("Pico semanal: los %s a las %d h sube en %d de %d semanas (%d de ellas, más de un 15%%).",
                DAY[lw + 1], lh, pos, n, big)
            if AfterReset(w, h) then
                out[#out + 1] = "Es justo después del reinicio semanal: puede que haya gente comprando para preparar la semana."
            end
        else
            out[#out + 1] = format("Bajón semanal: los %s a las %d h baja en %d de %d semanas.", DAY[lw + 1], lh, neg, n)
        end
        if q and q <= -15 then
            out[#out + 1] = format("En ese momento suele haber un %d%% menos de anuncios: menos competencia.", -Round(q))
        elseif q and q >= 15 then
            out[#out + 1] = format("En ese momento suele haber un %d%% más de anuncios: más competencia.", Round(q))
        end
    end

    if hourly >= 3 then
        out[#out + 1] = format("Hora punta del día: a las %d h sube un %d%% de media, y está por encima en el %d%% de los días.",
            lh, Round(hourly), share)
        if listings and listings <= -5 then
            out[#out + 1] = format("Por qué: a esta hora hay un %d%% menos de anuncios. Los baratos de la noche ya se han vendido y poca gente pone cosas nuevas.", -Round(listings))
        end
    elseif hourly <= -3 then
        out[#out + 1] = format("Hora valle: a las %d h baja un %d%% de media, y está por debajo en el %d%% de los días.",
            lh, -Round(hourly), 100 - share)
        if listings and listings >= 5 then
            out[#out + 1] = format("Por qué: a esta hora hay un %d%% más de anuncios. Es cuando más gente juega y pone sus cosas a la venta.", Round(listings))
        end
    else
        out[#out + 1] = format("A las %d h el precio suele estar en su nivel normal.", lh)
    end

    local dv = e.d and e.d[w]
    if dv and abs(dv) >= 3 then
        out[#out + 1] = format("Los %s suele estar un %d%% %s que el resto de la semana.",
            DAY[lw + 1], abs(Round(dv)), dv > 0 and "más caro" or "más barato")
    end
    return out, p
end

-- Precio del último escaneo de Auctionator, si está instalado
local function ScanPrice(id)
    local api = Auctionator and Auctionator.API and Auctionator.API.v1
    if api and api.GetAuctionPriceByItemID then
        local ok, v = pcall(api.GetAuctionPriceByItemID, ADDON, id)
        if ok and type(v) == "number" and v > 0 then return v end
    end
end

local function AgeDays()
    local h = Data()
    if not (h and h.updated and time) then return nil end
    return (time() - h.updated) / 86400
end

local function WhenText(b)
    local w, h = ToLocal(b.w, b.h)
    return format("%s %d h (%s), en %d h", DAY_S[w + 1], h, Signed(b.p), b.k)
end

local function Source()
    local h = Data()
    if not h then return "" end
    return h.source == "local" and "Actualizar.bat, precios de WoWAuctions" or "CurseForge, precios de la API de Blizzard"
end

-- ===== Tooltip =====

-- El porqué sale en un cuadro propio, encima o debajo del tooltip del juego. No se vuelve a llamar al OnEnter de lo
-- que hay bajo el ratón: si es un botón de las barras o un hechizo, el juego lo da por modificado por un addon
-- ("taint") y sus tiempos de reutilización fallan sin parar.
local whyTip
local currentID   -- el objeto que enseña ahora GameTooltip, si tiene datos

local function AddReasons(tt, e, w, h)
    for _, line in ipairs((Reasons(e, w, h))) do tt:AddLine(line, 0.8, 0.8, 0.8, true) end
    if e.t and abs(e.t) >= 10 then
        tt:AddLine(format("Tendencia: esta semana está un %s frente a la anterior.", Signed(e.t)), 0.8, 0.8, 0.8, true)
    end
end

local function HideWhy()
    if whyTip then whyTip:Hide() end
end

local function ShowWhy()
    local e = currentID and Entry(currentID)
    if not e or not GameTooltip:IsShown() then return HideWhy() end
    if not whyTip then
        whyTip = CreateFrame("GameTooltip", "WhenToSellWhyTooltip", UIParent, "GameTooltipTemplate")
    end
    whyTip:SetOwner(UIParent, "ANCHOR_NONE")
    whyTip:ClearAllPoints()
    local top = GameTooltip:GetTop()
    if type(top) == "number" and top > UIParent:GetHeight() * 0.7 then
        whyTip:SetPoint("TOPRIGHT", GameTooltip, "BOTTOMRIGHT", 0, -2)
    else
        whyTip:SetPoint("BOTTOMRIGHT", GameTooltip, "TOPRIGHT", 0, 2)
    end
    whyTip:AddLine(C_TITLE .. "WhenToSell: por qué|r")
    local w, h = NowUTC()
    AddReasons(whyTip, e, w, h)
    whyTip:Show()
end

local function ForgetItem()
    currentID = nil
    HideWhy()
end
GameTooltip:HookScript("OnTooltipCleared", ForgetItem)
GameTooltip:HookScript("OnHide", ForgetItem)

local function AddToTooltip(tt, id)
    local e = Entry(id)
    if not e then return end
    local w, h = NowUTC()
    local p = Value(e, w, h)
    tt:AddLine(" ")
    tt:AddDoubleLine(C_TITLE .. "WhenToSell|r", Verdict(p) .. " (" .. Signed(p) .. ")")
    local b = NextBest(e, LOOKAHEAD)
    if b and b.p > p + 2 then
        tt:AddDoubleLine("Mejor momento", WhenText(b), 1, 1, 1, 1, 1, 1)
    else
        tt:AddDoubleLine("Mejor momento", "ahora", 1, 1, 1, 0.13, 1, 0.13)
    end
    tt:AddDoubleLine("Precio normal (7 días)", Money(e.m), 1, 1, 1, 1, 1, 1)
    local scan = ScanPrice(id)
    if scan and e.m and e.m > 0 then
        tt:AddDoubleLine("Tu último escaneo", Money(scan) .. " (" .. Signed((scan / e.m - 1) * 100) .. ")", 1, 1, 1, 1, 1, 1)
    end
    if tt == GameTooltip then
        tt:AddLine(C_GREY .. "Mantén Mayús para ver por qué|r")
    else
        AddReasons(tt, e, w, h)   -- un enlace del chat: se queda abierto, así que el porqué va dentro
    end
    local age = AgeDays()
    if age and age >= 4 then
        tt:AddLine(format("Datos de hace %d días (%s)", floor(age), Source()), 1, 0.4, 0.4)
    end
    tt:Show()
    if tt == GameTooltip then
        currentID = id
        if IsShiftKeyDown and IsShiftKeyDown() then ShowWhy() end
    end
end

local function ItemIDFromTooltip(tt, data)
    if data and type(data.id) == "number" then return data.id end
    local _, link = tt:GetItem()
    return link and tonumber(link:match("item:(%d+)"))
end

local function OnTooltipItem(tt, data)
    if tt ~= GameTooltip and tt ~= ItemRefTooltip then return end
    if tt.IsForbidden and tt:IsForbidden() then return end
    local id = ItemIDFromTooltip(tt, data)
    if id then AddToTooltip(tt, id) end
end

if TooltipDataProcessor and TooltipDataProcessor.AddTooltipPostCall and Enum and Enum.TooltipDataType then
    TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, OnTooltipItem)
else
    GameTooltip:HookScript("OnTooltipSetItem", function(tt) OnTooltipItem(tt) end)
    ItemRefTooltip:HookScript("OnTooltipSetItem", function(tt) OnTooltipItem(tt) end)
end

-- ===== Bolsas =====

local function NumSlots(bag)
    if C_Container and C_Container.GetContainerNumSlots then return C_Container.GetContainerNumSlots(bag) end
    if GetContainerNumSlots then return GetContainerNumSlots(bag) end
    return 0
end

local function SlotInfo(bag, slot)
    if C_Container and C_Container.GetContainerItemInfo then
        local i = C_Container.GetContainerItemInfo(bag, slot)
        if i then return i.itemID, i.isBound, i.quality, i.stackCount, i.hyperlink end
    elseif GetContainerItemInfo then
        local _, count, _, quality, _, _, link, _, _, id, bound = GetContainerItemInfo(bag, slot)
        return id, bound, quality, count, link
    end
end

-- Objetos que se pueden vender en la subasta (no ligados, no grises), sumados por tipo.
-- También los apunta para que Actualizar.bat descargue sus datos la próxima vez.
local function ScanBags()
    local found, order = {}, {}
    for bag = 0, 4 do
        for slot = 1, (NumSlots(bag) or 0) do
            local id, bound, quality, count, link = SlotInfo(bag, slot)
            if id and not bound and (quality == nil or quality >= 1) then
                WhenToSellDB.seen[id] = true
                local f = found[id]
                if f then
                    f.count = f.count + (count or 1)
                else
                    found[id] = { id = id, count = count or 1, link = link }
                    order[#order + 1] = found[id]
                end
            end
        end
    end
    return order
end

-- ===== Comandos =====

local function Print(msg) DEFAULT_CHAT_FRAME:AddMessage(C_TITLE .. "WhenToSell:|r " .. msg) end
local function Line(msg) DEFAULT_CHAT_FRAME:AddMessage("   " .. msg) end

local NO_DATA = "todavía no hay datos de tu subasta (%s). Actualiza WhenToSell en la app de CurseForge, o ejecuta Actualizar.bat (carpeta Interface\\AddOns\\WhenToSell), y haz /reload."

local function Status()
    local h = Data()
    if not houseKey then
        Print("no consigo saber en qué subasta juegas. Ejecuta Actualizar.bat y elige tu subasta a mano.")
        return false
    end
    if houseKey:find("^hardcore") then
        Print("no hay datos de los reinos Hardcore, así que WhenToSell no puede funcionar aquí.")
        return false
    end
    if not h and expired then
        Print("los datos de tu subasta tienen más de 30 días y ya no se usan. Actualiza WhenToSell en la app de CurseForge, o ejecuta Actualizar.bat, y haz /reload.")
        return false
    end
    if not h then
        Print(format(NO_DATA, houseKey))
        return false
    end
    local n = 0
    for _ in pairs(h.index) do n = n + 1 end
    local age = AgeDays()
    local ageText = age and (age < 1 and "de hoy" or format("de hace %d días", floor(age))) or ""
    Print(format("%d objetos, datos %s de %s (%s, últimos %d días).", n, ageText, Source(), houseKey, h.days or 0))
    if age and age >= 4 then
        Line(C_RED .. (h.source == "local" and "Los datos son antiguos: ejecuta Actualizar.bat y haz /reload."
            or "Los datos son antiguos: actualiza WhenToSell en la app de CurseForge.") .. "|r")
    end
    return true
end

local function ShowBags()
    if not Status() then return end
    local items, rows, missing = ScanBags(), {}, 0
    local w, h = NowUTC()
    for _, it in ipairs(items) do
        local e = Entry(it.id)
        if e then
            local p = Value(e, w, h)
            rows[#rows + 1] = { it = it, e = e, p = p, b = NextBest(e, LOOKAHEAD) }
        else
            missing = missing + 1
        end
    end
    table.sort(rows, function(a, b) return a.p > b.p end)
    if #rows == 0 then Print("ninguno de los objetos de tus bolsas tiene datos todavía.") end
    for _, r in ipairs(rows) do
        local best = (r.b and r.b.p > r.p + 2) and ("mejor: " .. WhenText(r.b)) or "mejor: ahora"
        Line(format("%s x%d — %s (%s) · %s · normal %s",
            r.it.link or ("objeto " .. r.it.id), r.it.count, Verdict(r.p), Signed(r.p), best, Money(r.e.m)))
    end
    if missing > 0 then
        Line(C_GREY .. format("%d %s sin datos (se venden poco o no salen en la subasta).",
            missing, missing == 1 and "objeto" or "objetos") .. "|r")
    end
    Line(C_GREY .. "/wts <objeto> para ver su semana entera y el porqué.|r")
end

local function ShowItem(id, link)
    local e = Entry(id)
    if not e then
        Print((link or "Ese objeto") .. " no tiene datos de tu subasta.")
        return
    end
    local w, h = NowUTC()
    local lw, lh = ToLocal(w, h)
    local list, p = Reasons(e, w, h)
    Print(format("%s — ahora (%s %d h): %s (%s). Precio normal: %s.", link or id, DAY_S[lw + 1], lh, Verdict(p), Signed(p), Money(e.m)))
    for _, l in ipairs(list) do Line(l) end

    -- Los mejores y peores momentos de toda la semana
    local all = {}
    for ww = 0, 6 do
        for hh = 0, 23 do
            local v, src, s = Value(e, ww, hh)
            all[#all + 1] = { w = ww, h = hh, p = v, src = src, s = s }
        end
    end
    table.sort(all, function(a, b) return a.p > b.p end)
    Line(C_GREEN .. "Mejores momentos de la semana:|r")
    for i = 1, 5 do
        local m = all[i]
        local why
        if m.src == "week" then
            why = format("se repite %d de %d semanas", m.s[2], m.s[4])
        else
            why = format("hora punta, %d%% de los días", e.hp and e.hp[m.h] or 0)
        end
        local mw, mh = ToLocal(m.w, m.h)
        Line(format("%s %d h: %s (%s)", DAY[mw + 1], mh, Signed(m.p), why))
    end
    local worst = all[#all]
    local ww, wh = ToLocal(worst.w, worst.h)
    Line(C_RED .. format("Peor momento: %s %d h (%s).", DAY[ww + 1], wh, Signed(worst.p)) .. "|r")
    if e.t and abs(e.t) >= 10 then Line(format("Tendencia: esta semana está un %s frente a la anterior.", Signed(e.t))) end
    Line(C_GREY .. "Consejo: ponlo a la venta en el mejor momento, un poco por debajo del más barato, y por 12 h. Los picos duran poco: 2 o 3 horas.|r")
end

SLASH_WHENTOSELL1, SLASH_WHENTOSELL2 = "/wts", "/whentosell"
SlashCmdList.WHENTOSELL = function(msg)
    msg = (msg or ""):gsub("^%s+", ""):gsub("%s+$", "")
    if msg == "" or msg == "bolsas" then return ShowBags() end
    if msg == "ayuda" or msg == "help" then
        Print("comandos:")
        Line("/wts — tus objetos de las bolsas, ordenados de mejor a peor momento para vender ahora.")
        Line("/wts <objeto> — su semana entera y el porqué (arrastra el objeto al chat con Mayús + clic).")
        Line("/wts info — de dónde y de cuándo son los datos.")
        Line("Pasa el ratón por un objeto para verlo en su tooltip; mantén Mayús para ver el porqué.")
        return
    end
    if msg == "info" then return Status() end
    local id = tonumber(msg:match("item:(%d+)")) or tonumber(msg)
    if not id and GetItemInfo then
        local _, link = GetItemInfo(msg)
        id = link and tonumber(link:match("item:(%d+)"))
    end
    if not id then return Print("no encuentro ese objeto. Arrastra su enlace al chat con Mayús + clic.") end
    ShowItem(id, msg:find("|H") and msg or select(2, GetItemInfo(id)))
end

-- ===== Arranque =====

local function LoadDataAddon()
    local load = (C_AddOns and C_AddOns.LoadAddOn) or LoadAddOn
    if load then pcall(load, DATA_ADDON) end
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("BAG_UPDATE_DELAYED")
frame:RegisterEvent("MODIFIER_STATE_CHANGED")
frame:SetScript("OnEvent", function(_, event, key, down)
    if event == "PLAYER_LOGIN" then
        WhenToSellDB = WhenToSellDB or {}
        WhenToSellDB.seen = WhenToSellDB.seen or {}
        WhenToSellDB.houses = WhenToSellDB.houses or {}
        houseKey = HouseKey()
        if houseKey and not houseKey:find("^hardcore") then WhenToSellDB.houses[houseKey] = true end
        LoadDataAddon()
        PickHouse()
        ScanBags()
        local age = AgeDays()
        if not Data() then
            Status()
        elseif age and age >= 4 then
            Status()
        else
            Print("listo. Escribe /wts para ver qué vender ahora, o /wts ayuda.")
        end
    elseif event == "BAG_UPDATE_DELAYED" then
        if WhenToSellDB and WhenToSellDB.seen then ScanBags() end
    elseif event == "MODIFIER_STATE_CHANGED" then
        if key == "LSHIFT" or key == "RSHIFT" then
            if down == 1 then ShowWhy() elseif not IsShiftKeyDown() then HideWhy() end
        end
    end
end)
