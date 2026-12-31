-- Imposta la POTENZA della centralina Fumis ALPHA (registro 0x202A, valori 1..5), come
-- Palazzetti::writePower di Domochip/Palazzetti. Nessun altro indirizzo è scrivibile da questo script.
-- Uso: lua fumis_power.lua <1..5>
local DEV = "/dev/ttyACM0"
local ADDR = 0x202A           -- unico indirizzo scrivibile
local WRITE, READ = 0x01, 0x02

local target = tonumber(arg[1])
if not target or target < 1 or target > 5 or target ~= math.floor(target) then
  print("valore non ammesso: solo 1..5"); os.exit(1)
end

local f = assert(io.open(DEV, "r+b"))
f:setvbuf("no")

local function frame(t, b1, b2, b3)
  local r = { t, b1, b2, b3 or 0, 0, 0, 0, 0, 0, 0 }
  local s = 0
  for i = 1, 10 do s = s + r[i] end
  r[11] = s % 256
  return r
end
local LO, HI = ADDR % 256, math.floor(ADDR / 256)
local function valid(b) local s = 0 for i = 1, 10 do s = s + b[i] end return s % 256 == b[11] end
local function same(a, b) for i = 1, 11 do if a[i] ~= b[i] then return false end end return true end

local win = {}
local function push(byte) win[#win + 1] = byte if #win > 11 then table.remove(win, 1) end return #win == 11 end

local function waitPoll()
  for n = 1, 5000 do
    local c = f:read(1); if not c then return false end
    if push(c:byte()) and win[1] == 0x00 and win[10] == 0x80 and valid(win) then return true end
  end
  return false
end

local function send(req)
  assert(req[2] == LO and req[3] == HI)              -- mai un altro indirizzo
  assert(req[1] == READ or (req[1] == WRITE and req[4] >= 1 and req[4] <= 5))
  f:write(string.char(unpack(req))); f:flush(); win = {}
end

local function readPower()
  local req = frame(READ, LO, HI)
  for attempt = 1, 6 do
    if not waitPoll() then return nil end
    send(req)
    for i = 1, 66 do
      local c = f:read(1); if not c then return nil end
      if push(c:byte()) and win[1] == 0x02 and valid(win) and not same(win, req) then
        -- coerenza: nel blocco 0x202A i byte 1..5 sono a zero (osservato); scarta risposte di altri
        if win[3] == 0 and win[4] == 0 and win[5] == 0 and win[2] >= 1 and win[2] <= 5 then return win[2] end
      end
    end
  end
  return nil
end

local before = readPower()
print("potenza attuale: " .. tostring(before))
if not before then print("lettura fallita, nessuna scrittura"); os.exit(2) end
if before == target then print("già a " .. target .. ", nessuna scrittura"); os.exit(0) end

for attempt = 1, 2 do
  if not waitPoll() then print("nessun poll"); os.exit(3) end
  send(frame(WRITE, LO, HI, target))
  local after
  for k = 1, 3 do after = readPower(); if after == target then break end end
  print(string.format("scrittura %d (tentativo %d) -> riletto %s", target, attempt, tostring(after)))
  if after == target then print("OK"); os.exit(0) end
end
print("NON confermata. Valore originale: " .. before)
os.exit(4)
