# WhenToSell - descarga de WoWAuctions el precio hora a hora de tus subastas, lo analiza y lo guarda en Datos.lua.
# Uso: doble clic en Actualizar.bat. Despues, en el juego: /reload
#
# Que subastas: las de los personajes con los que hayas entrado al juego con el addon activado
# (el addon las apunta al entrar). Si todavia no hay ninguna, te pregunta y la guarda en Config.txt.
#
# Que calcula, por objeto (todo en la hora de este PC):
#  - h / hp / hq : para cada hora del dia, cuanto sube o baja el precio minimo frente a las 24 h de alrededor
#                  (mediana), en cuantos dias pasa, y como cambia el numero de anuncios.
#  - d           : para cada dia de la semana, cuanto sube o baja frente a la semana de alrededor.
#  - s           : para cada hora de cada dia de la semana (7 x 24): mediana, semanas por encima de +3 %,
#                  semanas por debajo de -3 %, semanas con datos, semanas por encima de +15 % y cambio de anuncios.
param(
    [int]$Dias = 42,
    [int]$MaxObjetos = 150,
    [switch]$Silencioso,         # sin preguntas (para tareas programadas)
    [string]$Probar              # solo para pruebas: analiza este archivo JSON y termina
)
$ErrorActionPreference = "Stop"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$wtf = Join-Path $dir "..\..\..\WTF\Account"
$config = Join-Path $dir "Config.txt"

# ===== Que subastas y que objetos =====

# Objetos de siempre: minerales, lingotes, cueros, pellejos y telas
$ids = [System.Collections.Generic.List[int]]::new()
@(2770,2771,2775,2772,2776,3858,7911,  2840,3576,2841,2842,3575,3577,3859,3860,
  2934,2318,2319,4234,4304,8170,  783,4232,4235,8169,8171,
  2589,2592,4306,4338,14047) | ForEach-Object { $ids.Add($_) }

$casas = [System.Collections.Generic.List[string]]::new()
$vistos = 0
# Lo que el addon apunta en WTF\Account\<cuenta>\SavedVariables\WhenToSell.lua (al salir del juego o con /reload)
if (Test-Path $wtf) {
    Get-ChildItem $wtf -Recurse -Filter "WhenToSell.lua" -ErrorAction SilentlyContinue |
        Where-Object { $_.DirectoryName -like "*SavedVariables*" } | ForEach-Object {
        $txt = [System.IO.File]::ReadAllText($_.FullName)
        $bloque = [regex]::Match($txt, '\["seen"\]\s*=\s*\{([\s\S]*?)\n\s*\}')
        if ($bloque.Success) {
            [regex]::Matches($bloque.Groups[1].Value, '\[(\d+)\]') | ForEach-Object {
                $n = [int]$_.Groups[1].Value
                if (-not $ids.Contains($n)) { $ids.Add($n); $vistos++ }
            }
        }
        $bloque = [regex]::Match($txt, '\["houses"\]\s*=\s*\{([\s\S]*?)\n\s*\}')
        if ($bloque.Success) {
            [regex]::Matches($bloque.Groups[1].Value, '\["([a-z0-9\-]+/[a-z]+)"\]') | ForEach-Object {
                if (-not $casas.Contains($_.Groups[1].Value)) { $casas.Add($_.Groups[1].Value) }
            }
        }
    }
}
if (Test-Path $config) {
    Get-Content $config | Where-Object { $_ -match '^\s*([a-z0-9\-]+/[a-z]+)\s*$' } | ForEach-Object {
        $c = $_.Trim(); if (-not $casas.Contains($c)) { $casas.Add($c) }
    }
}

if ($casas.Count -eq 0 -and -not $Probar) {
    if ($Silencioso) {
        Write-Host "No se cual es tu subasta: entra al juego una vez con el addon activado, o ejecuta Actualizar.bat a mano."
        exit 1
    }
    Write-Host "WhenToSell todavia no sabe en que subasta juegas." -ForegroundColor Yellow
    Write-Host "(La proxima vez lo sabra solo: el addon la apunta al entrar al juego.)"
    Write-Host ""
    $r = Read-Host "Region: 1 = Europa, 2 = America"
    $region = if ($r -eq "2") { "us" } else { "eu" }
    $m = Read-Host "Modo del reino: 1 = Normal, 2 = JcJ (PvP), 3 = Rol, 4 = Rol JcJ"
    $modo = switch ($m) { "1" { "pve" } "3" { "rp" } "4" { "rp-pvp" } default { "pvp" } }
    $f = Read-Host "Faccion: 1 = Alianza, 2 = Horda"
    $faccion = if ($f -eq "2") { "horde" } else { "alliance" }
    $c = "$modo-forever-$region/$faccion"
    $casas.Add($c)
    [System.IO.File]::WriteAllText($config, "# Subastas para WhenToSell (una por linea). Ejemplo: pvp-forever-eu/alliance`r`n$c`r`n")
    Write-Host "Guardado en Config.txt: $c"
    Write-Host ""
}
if ($ids.Count -gt $MaxObjetos) { $ids = $ids.GetRange(0, $MaxObjetos) }

# ===== Analisis =====

function Mediana([double[]]$a) {
    if ($null -eq $a -or $a.Count -eq 0) { return [double]::NaN }
    $c = [double[]]$a.Clone(); [Array]::Sort($c)
    return $c[[math]::Floor($c.Count / 2)]
}
function Num([double]$x) { return ([math]::Round($x, 1)).ToString($inv) }
function Lista() { return , ([System.Collections.Generic.List[double]]::new()) }

# Devuelve la linea de Datos.lua de un objeto, o $null si no hay datos suficientes
function Analizar($pts) {
    $n = $pts.Count
    $vals = [double[]]::new($n); $cant = [double[]]::new($n)
    $hora = [int[]]::new($n); $dia = [int[]]::new($n); $fecha = [string[]]::new($n)
    for ($k = 0; $k -lt $n; $k++) {
        $vals[$k] = [double]$pts[$k].min_buyout; $cant[$k] = [double]$pts[$k].quantity
        $tt = $pts[$k].time
        if ($tt -isnot [datetime]) { $tt = [datetime]::Parse($tt, $inv, [System.Globalization.DateTimeStyles]::AdjustToUniversal) }
        $t = $tt.ToUniversalTime()   # todo en UTC: el addon lo pasa a la hora de cada PC
        $hora[$k] = $t.Hour; $dia[$k] = [int]$t.DayOfWeek; $fecha[$k] = $t.ToString("yyyy-MM-dd")
    }

    # Cada hora frente a las 24 h de alrededor: precio y anuncios
    $rel = [double[]]::new($n); $relQ = [double[]]::new($n)
    for ($k = 0; $k -lt $n; $k++) {
        $lo = [math]::Max(0, $k - 12); $hi = [math]::Min($n - 1, $k + 12)
        $len = $hi - $lo + 1
        $wv = [double[]]::new($len); [Array]::Copy($vals, $lo, $wv, 0, $len)
        $wq = [double[]]::new($len); [Array]::Copy($cant, $lo, $wq, 0, $len)
        $mv = Mediana $wv; $mq = Mediana $wq
        $rel[$k] = if ($mv -gt 0) { ($vals[$k] / $mv - 1) * 100 } else { 0 }
        $relQ[$k] = if ($mq -gt 0) { ($cant[$k] / $mq - 1) * 100 } else { 0 }
    }

    # Cada dia frente a los 7 dias de alrededor (mediana del dia)
    $porFecha = [ordered]@{}
    for ($k = 0; $k -lt $n; $k++) {
        if (-not $porFecha.Contains($fecha[$k])) { $porFecha[$fecha[$k]] = Lista }
        $porFecha[$fecha[$k]].Add($vals[$k])
    }
    $fechas = @($porFecha.Keys); $medDia = @($fechas | ForEach-Object { Mediana $porFecha[$_].ToArray() })
    $porDiaSemana = @{}
    for ($f = 0; $f -lt $fechas.Count; $f++) {
        if ($porFecha[$fechas[$f]].Count -lt 12) { continue }   # dia incompleto
        $lo = [math]::Max(0, $f - 3); $hi = [math]::Min($fechas.Count - 1, $f + 3)
        $ref = Mediana ([double[]]$medDia[$lo..$hi])
        $wd = [int]([datetime]::ParseExact($fechas[$f], "yyyy-MM-dd", $inv)).DayOfWeek
        if (-not $porDiaSemana.ContainsKey($wd)) { $porDiaSemana[$wd] = Lista }
        if ($ref -gt 0) { $porDiaSemana[$wd].Add(($medDia[$f] / $ref - 1) * 100) }
    }

    # Agrupar por hora y por hora de cada dia de la semana
    $gH = @{}; $gHQ = @{}; $gS = @{}; $gSQ = @{}
    for ($k = 0; $k -lt $n; $k++) {
        $h = $hora[$k]; $s = $dia[$k] * 24 + $h
        if (-not $gH.ContainsKey($h)) { $gH[$h] = Lista; $gHQ[$h] = Lista }
        if (-not $gS.ContainsKey($s)) { $gS[$s] = Lista; $gSQ[$s] = Lista }
        $gH[$h].Add($rel[$k]); $gHQ[$h].Add($relQ[$k]); $gS[$s].Add($rel[$k]); $gSQ[$s].Add($relQ[$k])
    }
    $hMd = @{}; $hTxt = @(); $hpTxt = @(); $hqTxt = @()
    for ($h = 0; $h -lt 24; $h++) {
        if ($gH.ContainsKey($h)) {
            $a = $gH[$h].ToArray()
            $hMd[$h] = Mediana $a
            $arriba = @($a | Where-Object { $_ -gt 0 }).Count
            $hTxt += [int][math]::Round($hMd[$h])
            $hpTxt += [int][math]::Round(100 * $arriba / $a.Count)
            $hqTxt += [int][math]::Round((Mediana $gHQ[$h].ToArray()))
        } else { $hMd[$h] = 0.0; $hTxt += 0; $hpTxt += 0; $hqTxt += 0 }
    }
    $dTxt = @()
    for ($w = 0; $w -lt 7; $w++) {
        if ($porDiaSemana.ContainsKey($w) -and $porDiaSemana[$w].Count -gt 0) { $dTxt += [int][math]::Round((Mediana $porDiaSemana[$w].ToArray())) }
        else { $dTxt += 0 }
    }
    # Solo las horas de un dia de la semana que se repiten de verdad (las unicas que usa el addon)
    $sTxt = @()
    foreach ($s in ($gS.Keys | Sort-Object)) {
        $a = $gS[$s].ToArray()
        if ($a.Count -lt 4) { continue }
        $md = Mediana $a
        $pos = @($a | Where-Object { $_ -gt 3 }).Count
        $neg = @($a | Where-Object { $_ -lt -3 }).Count
        $big = @($a | Where-Object { $_ -gt 15 }).Count
        $hourly = $hMd[$s % 24]
        $fiable = (($md -gt $hourly) -and ($pos / $a.Count -ge 0.66)) -or (($md -lt $hourly) -and ($neg / $a.Count -ge 0.66))
        if ($fiable -and [math]::Abs([int][math]::Round($md) - [int][math]::Round($hourly)) -ge 2) {
            $q = [int][math]::Round((Mediana $gSQ[$s].ToArray()))
            $sTxt += "${s}:$([int][math]::Round($md)):${pos}:${neg}:$($a.Count):${big}:$q"
        }
    }
    # Precio normal: mediana de los ultimos 7 dias; tendencia: ultimos 7 dias frente a los 7 anteriores
    $ult = [math]::Min($n, 168)
    $u7 = [double[]]::new($ult); [Array]::Copy($vals, $n - $ult, $u7, 0, $ult)
    $m7 = Mediana $u7
    $tend = 0
    if ($n -ge 336) {
        $p7 = [double[]]::new(168); [Array]::Copy($vals, $n - 336, $p7, 0, 168)
        $mp = Mediana $p7
        if ($mp -gt 0) { $tend = ($m7 / $mp - 1) * 100 }
    }
    # Formato compacto (el mismo que collector/wts/analysis.py):
    # m,t,dias|h0..h23|hp0..hp23|hq0..hq23|d0..d6|indice:mediana:pos:neg:semanas:grandes:anuncios,...
    return "$([int][math]::Round($m7)),$([int][math]::Round($tend)),$($fechas.Count)|$($hTxt -join ',')|$($hpTxt -join ',')|$($hqTxt -join ',')|$($dTxt -join ',')|$($sTxt -join ',')"
}

# Modo de prueba: analiza un archivo JSON con puntos { time, min_buyout, quantity } y escribe la linea
if ($Probar) {
    $pts = @((Get-Content $Probar -Raw | ConvertFrom-Json) | Where-Object { $_.min_buyout -gt 0 })
    Write-Output (Analizar $pts)
    exit 0
}

# ===== Descarga =====

$desde = (Get-Date).AddDays(-$Dias).ToString("yyyy-MM-dd")
$epoch = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$bloques = [System.Text.StringBuilder]::new()
$total = $casas.Count * $ids.Count; $paso = 0
foreach ($casa in $casas) {
    $partes = $casa.Split("/"); $reino = $partes[0]; $faccion = $partes[1]
    $salida = [System.Text.StringBuilder]::new()
    $ok = 0; $fallos = 0; $sinDatos = 0
    foreach ($id in $ids) {
        $paso++
        Write-Progress -Activity "WhenToSell: descargando y analizando ($casa)" -Status "Objeto $id" -PercentComplete (100 * $paso / $total)
        $url = "https://api.wowauctions.net/v2/ah/$reino/$faccion/items/$id/history?bucket=hour&from=$desde"
        try { $r = Invoke-RestMethod -Uri $url -TimeoutSec 30 -UserAgent "WhenToSell-addon" }
        catch { $fallos++; Start-Sleep -Milliseconds 500; continue }
        $pts = @($r.points | Where-Object { $_.min_buyout -gt 0 })
        if ($pts.Count -lt 24 * 7) { $sinDatos++; continue }   # menos de una semana de datos
        [void]$salida.AppendLine("$id=" + (Analizar $pts) + ";")
        $ok++
        Start-Sleep -Milliseconds 250
    }
    [void]$bloques.AppendLine("WhenToSell_Houses[#WhenToSell_Houses + 1] = { key = `"$casa`", updated = $epoch, days = $Dias, source = `"local`", items = [[")
    [void]$bloques.Append($salida.ToString())
    [void]$bloques.AppendLine("]] }")
    Write-Host "$casa : $ok objetos analizados" -ForegroundColor Green
    if ($sinDatos -gt 0) { Write-Host "   $sinDatos sin datos suficientes (menos de una semana)." }
    if ($fallos -gt 0) { Write-Host "   $fallos fallaron al descargar." -ForegroundColor Yellow }
}
Write-Progress -Activity "WhenToSell" -Completed

$lua = @"
-- Generado por Actualizar.ps1 con datos de WoWAuctions. No lo edites a mano.
-- Una linea por objeto (horas y dias en UTC):
-- id=m,t,dias|h0..h23|hp0..hp23|hq0..hq23|d0..d6|dia*24+hora:mediana:pos:neg:semanas:grandes:anuncios,...;
WhenToSell_Houses = WhenToSell_Houses or {}
$($bloques.ToString())
"@
[System.IO.File]::WriteAllText((Join-Path $dir "Datos.lua"), $lua, [System.Text.UTF8Encoding]::new($false))
Write-Host ""
if ($vistos -gt 0) { Write-Host "Incluye $vistos objetos que el addon vio en tus bolsas." }
Write-Host "Listo. En el juego escribe /reload para cargar los datos nuevos." -ForegroundColor Green
