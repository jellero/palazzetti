-- Ponte tra il bus della centralina Fumis e un programma di servizio sul PC (es. LabTools su una COM virtuale).
-- Da usare SOLO con l'agente fermo (servizio caldaia fermato sul server): la seriale è una sola.
-- Uscita su stdout, una riga per evento:
--   B <hex>              byte ricevuti dal bus, così come arrivano (poll, risposte, display, eco delle trasmissioni)
--   T <hex>              frame del PC trasmesso sul bus subito dopo un poll
--   X <hex> <motivo>     frame del PC rifiutato
--   I <messaggio>        informazione
-- Ingresso: righe "F <hex>" nel file /tmp/ponte_cmd (scritte da una shell che copia stdin, come per l'agente).
-- Il PC è lontano (decine o centinaia di ms): il frame resta in attesa e parte dopo il poll successivo.
-- In attesa c'è al massimo un frame: uno nuovo (es. un nuovo tentativo del programma) sostituisce quello vecchio.
-- Passano solo frame da 11 byte di tipo 0x01 (scrittura) o 0x02 (lettura) con checksum giusto:
-- niente bootloader né altri comandi.
local DEV = "/dev/ttyACM0"
local CMDFILE = "/tmp/ponte_cmd"

for l in io.popen("ps w"):lines() do
  if l:find("fumis_agent") and not l:find("grep") then print("I agente ancora attivo, fermarlo prima: " .. l); os.exit(1) end
end
os.execute("stty -F " .. DEV .. " 38400 raw -echo -ixon -ixoff -crtscts cs8 -cstopb -parenb -parmrk clocal")
local f = assert(io.open(DEV, "r+b"))
f:setvbuf("no")
io.stdout:setvbuf("line")

local function sum10(b) local s = 0 for i = 1, 10 do s = s + b[i] end return s % 256 end
local function valid(b) return b[10] ~= 0 and b[10] % 16 == 0 and sum10(b) == b[11] end
local function hex(d) local h = {} for i, v in ipairs(d) do h[i] = string.format("%02x", v) end return table.concat(h, "") end

local pending = nil
local function readCmds()
  if not os.rename(CMDFILE, CMDFILE .. ".w") then return end
  for l in io.lines(CMDFILE .. ".w") do
    print("I ricevuto " .. l)
    local h = l:match("^F%s+(%x+)%s*$")
    if h then
      local b = {}
      for x in h:gmatch("%x%x") do b[#b + 1] = tonumber(x, 16) end
      if #b ~= 11 then print("X " .. h .. " lunghezza " .. #b)
      elseif b[1] ~= 0x01 and b[1] ~= 0x02 then print("X " .. h .. " tipo non ammesso")
      elseif sum10(b) ~= b[11] then print("X " .. h .. " checksum")
      else
        if pending then print("I sostituito " .. hex(pending)) end
        pending = b
      end
    end
  end
  os.remove(CMDFILE .. ".w")
end

print("I ponte avviato")
local win, out = {}, {}
while true do
  local c = f:read(1)
  if not c then print("I seriale chiusa"); os.exit(1) end
  local v = c:byte()
  out[#out + 1] = v
  win[#win + 1] = v
  if #win > 11 then table.remove(win, 1) end
  local frameEnd = #win == 11 and valid(win)
  if frameEnd or #out >= 44 then print("B " .. hex(out)); out = {} end
  if frameEnd and win[1] == 0x00 then               -- poll: è il momento di trasmettere
    readCmds()
    if pending then
      f:write(string.char(unpack(pending))); f:flush()
      print("T " .. hex(pending))
      pending = nil
    end
    win = {}
  end
end
