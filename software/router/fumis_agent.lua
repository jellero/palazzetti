-- Agente sul router (GL.iNet) per la centralina Fumis ALPHA della Palazzetti.
-- Legge a intervalli i registri di stato e scrive SOLO i valori ammessi qui sotto.
-- Uscita su stdout, una riga per evento:
--   R <ADDR> <8 byte hex>          lettura riuscita
--   D <testo>                      il display del pannello è cambiato
--   W <ADDR> <val> OK|ERR <motivo> esito di una scrittura
--   P <ADDR> <6 byte hex>          scrittura (tipo 0x01) fatta da un altro dispositivo sul bus, di solito il pannello
--   I <messaggio>                  informazione
--   T <maschera> OK|ERR <motivo>   esito di un comando del test uscite (T 0 OK fine = spenta a tempo scaduto)
-- Comandi: righe nel file /tmp/fumis_cmd ("R 203C", "W 202A 5", "T 8 10"), letto e cancellato a ogni giro.
-- Test uscite: "T <maschera> <secondi>" accende UNA uscita (0x2040 = 01/02/04/08/10, livello 0x2042 = 150)
--   e la spegne da solo (0x2040 = 0) allo scadere, al massimo dopo 300 s. All'avvio l'agente spegne
--   un test rimasto acceso; se l'agente muore durante un test, un controllo in background lo spegne
--   comunque dopo il tempo previsto ("lua fumis_agent.lua off").
-- Scritture ammesse:
--   202A potenza 1..5
--   2044 accensione 2 / spegnimento 1 (la centralina esegue e riporta il registro a 0)
--   1C00..1C69 parametri PAR0..PAR105, solo dentro i limiti LIMMIN (80A2+n) / LIMMAX (810C+n)
--              che la centralina stessa dichiara, letti subito prima della scrittura
--   2040 test uscite: 0 oppure un solo bit tra 01 e 10 (verificato con LabTools il 01/01/2027)
--   2042 livello del test uscite: solo 150, il valore di LabTools
local DEV = "/dev/ttyACM0"
local CMDFILE = "/tmp/fumis_cmd"
local OFFMODE = arg[1] == "off"
local POLL = tonumber(arg[1]) or 15
local REGS = { 0x200A, 0x201C, 0x2012, 0x2026, 0x202A, 0x2000, 0x203A, 0x203C, 0x2044, 0x209A, 0x1C30 }

os.execute("stty -F " .. DEV .. " 38400 raw -echo -ixon -ixoff -crtscts cs8 -cstopb -parenb -parmrk clocal")
local f = assert(io.open(DEV, "r+b"))
f:setvbuf("no")
io.stdout:setvbuf("line")

local SEG = { [0x3f]="0",[0x06]="1",[0x5b]="2",[0x4f]="3",[0x66]="4",[0x6d]="5",[0x7d]="6",[0x07]="7",
  [0x7f]="8",[0x6f]="9",[0x77]="A",[0x7c]="b",[0x39]="C",[0x58]="c",[0x5e]="d",[0x79]="E",[0x71]="F",
  [0x3d]="G",[0x76]="H",[0x74]="h",[0x30]="I",[0x10]="i",[0x1e]="J",[0x38]="L",[0x54]="n",[0x37]="N",
  [0x5c]="o",[0x73]="P",[0x67]="q",[0x50]="r",[0x78]="t",[0x3e]="U",[0x1c]="u",[0x6e]="y",[0x40]="-",
  [0x08]="_",[0x00]=" ",[0x63]="°" }
-- sul bus i segmenti arrivano ruotati di 180° (a<->d, b<->e, c<->f): senza rotazione 6 e 9 si scambiano
-- e "4" diventa "h". Verificato il 01/01/2027: "56ohI28o" = acqua 59°, potenza 4, fumi 128°.
local function rot(v)
  local b = function(n) return math.floor(v / n) % 2 end
  return b(8) * 1 + b(16) * 2 + b(32) * 4 + b(1) * 8 + b(2) * 16 + b(4) * 32 + b(64) * 64
end

local function sum10(b) local s = 0 for i = 1, 10 do s = s + b[i] end return s % 256 end
-- byte 10 = marcatore di fase della centralina: 0x80 in funzione, 0x40 spenta, 0x90 fine spegnimento/inizio accensione
-- (visti il 31/12/2026). Si accetta qualsiasi valore con i 4 bit bassi a zero; uno mai visto viene segnalato una volta.
local seenMk = { [0x80] = true, [0x40] = true, [0x90] = true }
local function valid(b)
  if b[10] == 0 or b[10] % 16 ~= 0 or sum10(b) ~= b[11] then return false end
  if not seenMk[b[10]] and b[1] == 0x00 then seenMk[b[10]] = true; print(string.format("I marcatore nuovo %02x", b[10])) end
  return true
end
local function frame(t, addr, v)
  local r = { t, addr % 256, math.floor(addr / 256) % 256, v or 0, 0, 0, 0, 0, 0, 0 }
  r[11] = sum10(r)
  return r
end
local function same(a, b) for i = 1, 11 do if a[i] ~= b[i] then return false end end return true end
local function hex(d) local h = {} for i, v in ipairs(d) do h[i] = string.format("%02x", v) end return table.concat(h, " ") end

local win, disp, lastSent, lastP = {}, nil, nil, nil
local function getbyte()
  local c = f:read(1)
  if not c then print("I seriale chiusa"); os.exit(1) end
  win[#win + 1] = c:byte()
  if #win > 11 then table.remove(win, 1) end
  if #win == 11 and win[1] == 0x04 and valid(win) then          -- display del pannello
    local t = {}
    for i = 2, 9 do t[#t + 1] = (SEG[rot(win[i] % 128)] or "?") .. (win[i] >= 128 and "." or "") .. (i == 5 and " " or "") end
    t = table.concat(t)
    if t ~= disp then disp = t; print("D " .. t) end
  end
  -- scrittura vera: dopo indirizzo e valore (2 byte) il resto della trama è a zero; scarta le finestre casuali
  if #win == 11 and win[1] == 0x01 and win[6] == 0 and win[7] == 0 and win[8] == 0 and win[9] == 0
     and valid(win) and not (lastSent and same(win, lastSent)) then
    local d = {}
    for i = 4, 9 do d[#d + 1] = win[i] end
    local line = string.format("P %02X%02X %s", win[3], win[2], hex(d))
    if line ~= lastP then lastP = line; print(line) end      -- solo quando cambia, per non riempire il log
  end
  return #win == 11
end

local lastDump = 0
local function waitPoll()
  local tail = {}
  for n = 1, 5000 do
    if getbyte() and win[1] == 0x00 and valid(win) then return true end
    tail[#tail + 1] = win[#win]; if #tail > 44 then table.remove(tail, 1) end
  end
  -- diagnosi: i byte arrivano ma non sono trame riconosciute (es. formato diverso in una fase); al massimo una riga al minuto
  if os.time() - lastDump >= 60 then lastDump = os.time(); print("I nessun poll, ultimi byte: " .. hex(tail)) end
  return false
end

local function send(req)
  -- ultima barriera: solo letture, oppure scritture già controllate da allowed()
  assert(req[1] == 0x02 or req[1] == 0x01)
  lastSent = req
  f:write(string.char(unpack(req))); f:flush(); win = {}
end

local function readAddr(addr)
  local req = frame(0x02, addr)
  for attempt = 1, 6 do
    if not waitPoll() then return nil, "nessun poll" end
    send(req)
    for i = 1, 66 do
      if getbyte() and win[1] == 0x02 and valid(win) and not same(win, req) then
        local d = {}
        for k = 2, 9 do d[#d + 1] = win[k] end
        return d
      end
    end
  end
  return nil, "nessuna risposta"
end

local function allowed(addr, v)
  if addr == 0x202A then return v >= 1 and v <= 5, "potenza 1..5" end
  if addr == 0x2044 then return v == 1 or v == 2, "solo 1 (spegni) o 2 (accendi)" end
  if addr == 0x2040 then
    return v == 0 or v == 0x01 or v == 0x02 or v == 0x04 or v == 0x08 or v == 0x10, "una sola uscita alla volta"
  end
  if addr == 0x2042 then return v == 150, "livello solo 150" end
  if addr >= 0x1C00 and addr <= 0x1C69 then
    local n = addr - 0x1C00
    local lo, e1 = readAddr(0x80A2 + n)
    local hi, e2 = readAddr(0x810C + n)
    if not lo or not hi then return false, "limiti non letti" end
    if lo[1] > hi[1] or hi[1] == 0 then return false, "limiti non validi" end
    return v >= lo[1] and v <= hi[1], string.format("limiti %d..%d", lo[1], hi[1])
  end
  return false, "indirizzo non ammesso"
end

local function write(addr, v)
  local ok, why = allowed(addr, v)
  if not ok then return false, why end
  local expected = (addr == 0x2044) and 0 or v
  for attempt = 1, 2 do
    if not waitPoll() then return false, "nessun poll" end
    send(frame(0x01, addr, v))
    for k = 1, 3 do
      local d = readAddr(addr)
      if d and d[1] == expected then return true, "riletto " .. d[1] end
    end
  end
  return false, "valore non confermato"
end

-- test uscite: spegne tutto, riprovando finché la centralina conferma (al massimo ~10 tentativi)
local function outputsOff()
  for i = 1, 10 do
    local ok, why = write(0x2040, 0)
    if ok then return true, why end
  end
  return false, "spegnimento non confermato"
end

if OFFMODE then                    -- chiamato dal controllo in background se l'agente è morto durante un test
  local ok, why = outputsOff()
  os.exit(ok and 0 or 1)
end

local testUntil = nil
local function outTest(mask, secs)
  if mask == 0 then
    local ok, why = outputsOff()
    if ok then testUntil = nil end
    return ok, why
  end
  if not secs or secs < 1 or secs > 300 then return false, "durata 1..300 s" end
  local ok, why = allowed(0x2040, mask)
  if not ok then return false, why end
  ok, why = write(0x2042, 150)
  if not ok then return false, "livello: " .. why end
  testUntil = os.time() + secs           -- prima della scrittura: se la conferma manca, si spegne comunque a tempo
  ok, why = write(0x2040, mask)
  -- controllo indipendente: se questo agente non è più vivo allo scadere, spegne lo stesso
  os.execute(string.format("(sleep %d; p=$(cat /tmp/fumis_agent.pid 2>/dev/null); "
    .. "grep -q fumis_agent /proc/$p/cmdline 2>/dev/null || lua %s off) </dev/null >/dev/null 2>&1 &", secs + 20, arg[0]))
  if not ok then outputsOff(); testUntil = nil end
  return ok, why
end

local queue = {}
local function command(line)
  local op, a, v = line:match("^(%a)%s+(%x+)%s*(%d*)")
  if not op then return end
  if op == "T" then
    local mask = tonumber(a)
    local ok, why = outTest(mask, tonumber(v))
    print(string.format("T %d %s %s", mask, ok and "OK" or "ERR", why))
    return
  end
  a = tonumber(a, 16)
  if op == "R" then queue[#queue + 1] = a
  elseif op == "W" and v ~= "" then
    local ok, why = write(a, tonumber(v))
    print(string.format("W %04X %s %s %s", a, v, ok and "OK" or "ERR", why))
  end
end

print("I agente avviato, intervallo " .. POLL .. " s")
do                                   -- un test rimasto acceso da un agente precedente viene spento subito
  local d = readAddr(0x2040)
  if d and d[1] ~= 0 then
    local ok = outputsOff()
    print(string.format("I test uscite %02x trovato acceso all'avvio: %s", d[1], ok and "spento" or "SPEGNIMENTO NON CONFERMATO"))
  end
end
local nextPoll = 0
while true do
  local now = os.time()
  local cf = io.open(CMDFILE, "r")
  if cf then
    local lines = {}
    for l in cf:lines() do lines[#lines + 1] = l end
    cf:close(); os.remove(CMDFILE)
    for _, l in ipairs(lines) do command(l) end
  end
  if testUntil and now >= testUntil then
    local ok, why = outputsOff()
    if ok then testUntil = nil end
    print(string.format("T 0 %s fine %s", ok and "OK" or "ERR", why))
  end
  if now >= nextPoll then
    nextPoll = now + POLL
    for _, a in ipairs(REGS) do queue[#queue + 1] = a end
  end
  local a = table.remove(queue, 1)
  if a then
    local d, err = readAddr(a)
    if d then print(string.format("R %04X %s", a, hex(d))) else print(string.format("I lettura %04X fallita: %s", a, err)) end
  else
    for i = 1, 400 do getbyte() end      -- circa 0,1 s di traffico: aggiorna il display
  end
end
