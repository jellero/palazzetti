-- Lettura (SOLO LETTURA) di registri della centralina Fumis ALPHA sul bus a 38400 8N1.
-- Protocollo come Domochip/Palazzetti (FumisFrame.h): attende un Poll (tipo 0x00) della stufa,
-- invia una richiesta Read (tipo 0x02, addr lo, hi), legge la Response (tipo 0x02, 8 byte).
-- Questo script NON contiene alcun comando di scrittura (tipo 0x01) né SetDateTime (0x06).
-- Uso: lua fumis_read.lua 202A 2000 ...
local DEV = "/dev/ttyACM0"
local READ = 0x02 -- unico tipo di richiesta che lo script può inviare

local f = assert(io.open(DEV, "r+b"))
f:setvbuf("no")

local function valid(b)
  local s = 0
  for i = 1, 10 do s = s + b[i] end
  return s % 256 == b[11]
end

local function request(addr)
  local r = { READ, addr % 256, math.floor(addr / 256) % 256, 0, 0, 0, 0, 0, 0, 0 }
  local s = 0
  for i = 1, 10 do s = s + r[i] end
  r[11] = s % 256
  assert(r[1] == 0x02)
  return r
end

local function same(a, b)
  for i = 1, 11 do if a[i] ~= b[i] then return false end end
  return true
end

local win = {}
local function push(byte)
  win[#win + 1] = byte
  if #win > 11 then table.remove(win, 1) end
  return #win == 11
end

local function readAddr(addr)
  local req = request(addr)
  for attempt = 1, 6 do
    -- attende un Poll valido della stufa: tipo 0x00, byte 9 = 0x80, checksum ok
    local n = 0
    while true do
      local c = f:read(1)
      if not c then return nil, "eof" end
      n = n + 1
      if n > 5000 then return nil, "nessun poll" end
      if push(c:byte()) and win[1] == 0x00 and win[10] == 0x80 and valid(win) then break end
    end
    f:write(string.char(unpack(req)))
    f:flush()
    win = {}
    -- cerca la Response nei 66 byte successivi (6 frame circa)
    for i = 1, 66 do
      local c = f:read(1)
      if not c then return nil, "eof" end
      if push(c:byte()) and win[1] == 0x02 and valid(win) and not same(win, req) then
        local d = {}
        for k = 2, 9 do d[#d + 1] = win[k] end
        return d, attempt
      end
    end
  end
  return nil, "nessuna risposta"
end

for _, a in ipairs(arg) do
  local addr = tonumber(a, 16)
  local d, info = readAddr(addr)
  if d then
    local hex = {}
    for i, v in ipairs(d) do hex[i] = string.format("%02x", v) end
    print(string.format("%04X %s (tentativo %d)", addr, table.concat(hex, " "), info))
  else
    print(string.format("%04X ERRORE %s", addr, info))
  end
end
f:close()
