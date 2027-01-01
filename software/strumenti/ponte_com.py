"""Ponte tra una COM virtuale del PC e il bus della caldaia, attraverso il server e il router.

    programma di servizio (es. LabTools) -> COM8 == com0com == COM21 -> questo script
        -> ssh server -> ssh router -> fumis_ponte.lua -> /dev/ttyACM0 -> bus della centralina

Sul router deve girare fumis_ponte.lua con l'agente fermo (servizio caldaia fermato sul server).
Tutto il traffico finisce in un file di registro con gli orari:
    BUS <hex>    byte letti dal bus (al programma vanno solo un poll ogni 100 ms e le risposte)
    RISP <hex>   risposta della centralina passata al programma
    PC  <hex>    byte scritti dal programma sulla COM
    TX  <hex>    frame del programma trasmesso sul bus dal router
    RIF <testo>  frame rifiutato dal router
    INF <testo>  messaggi
Uso:  python ponte_com.py [COM21] [file di registro]
Solo libreria standard (niente pyserial).
La porta del programma deve stare nella classe Ports di Windows (com0com: PortName=COM#),
altrimenti LabTools non la elenca; EmuOverrun=yes su tutte e due le porte.
"""
import ctypes
import datetime
import msvcrt
import os
import queue
import shlex
import subprocess
import sys
import threading
import time
from ctypes import wintypes

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM21"
LOG = sys.argv[2] if len(sys.argv) > 2 else datetime.datetime.now().strftime("ponte_%Y%m%d_%H%M%S.log")
SERVER = "iot-caldaia"
ROUTER = "root@10.77.0.2"
KEY = "/opt/caldaia/.ssh/router_rsa"

ROUTER_CMD = ("[ -z \"$(ps w | grep [f]umis_agent)\" ] || { echo 'I agente ancora attivo'; exit 3; }; "
              "rm -f /tmp/ponte_cmd /tmp/ponte_cmd.w; exec 3<&0; "
              "(while read l <&3; do echo \"$l\" >> /tmp/ponte_cmd; done; kill $$) & "
              "exec lua /root/fumis_ponte.lua </dev/null 3<&-")
SERVER_CMD = " ".join([
    "ssh", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
    "-o", "HostKeyAlgorithms=+ssh-rsa", "-o", "PubkeyAcceptedAlgorithms=+ssh-rsa",
    "-o", "ServerAliveInterval=15", "-o", "ConnectTimeout=15",
    "-o", f"UserKnownHostsFile={os.path.dirname(KEY)}/known_hosts", "-o", "LogLevel=ERROR",
    ROUTER, shlex.quote(ROUTER_CMD)])

logf = open(LOG, "a", encoding="utf-8", buffering=1)
loglock = threading.Lock()


def log(kind, text):
    t = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
    with loglock:
        logf.write(f"{t} {kind} {text}\n")
    if kind not in ("BUS",):
        print(f"{t} {kind} {text}", flush=True)


class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [(n, wintypes.DWORD) for n in ("ReadIntervalTimeout", "ReadTotalTimeoutMultiplier",
                                               "ReadTotalTimeoutConstant", "WriteTotalTimeoutMultiplier",
                                               "WriteTotalTimeoutConstant")]


com = open(r"\\.\%s" % PORT, "r+b", buffering=0)
k32 = ctypes.windll.kernel32
h = msvcrt.get_osfhandle(com.fileno())
# 8 bit: la porta virtuale può partire a 7 bit e tagliare il bit alto (0x80 diventa 0x00)
dcb = (ctypes.c_ubyte * 80)()
dcb[0] = 28                                        # DCBlength = sizeof(DCB)
if not (k32.GetCommState(h, dcb) and k32.BuildCommDCBA(b"baud=38400 parity=n data=8 stop=1 xon=off octs=off odsr=off dtr=on rts=on", dcb)
        and k32.SetCommState(h, dcb)):
    sys.exit("impostazione 8N1 fallita su " + PORT)
# lettura: ritorna subito con quello che c'è, altrimenti aspetta al massimo 20 ms il primo byte
to = COMMTIMEOUTS(0xFFFFFFFF, 0xFFFFFFFF, 20, 0, 200)
if not k32.SetCommTimeouts(h, ctypes.byref(to)):
    sys.exit("SetCommTimeouts fallita su " + PORT)

log("INF", f"avvio: {PORT} <-> {SERVER} -> {ROUTER}, registro {os.path.abspath(LOG)}")
p = subprocess.Popen(["ssh", SERVER, SERVER_CMD], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT, bufsize=0)


tocom = queue.Queue()
# Protocollo di LabTools (fumiscom, letto dal codice): legge a blocchi fissi di 11 byte finché trova un
# frame che inizia con 00 (poll), svuota il buffer di ricezione, manda la richiesta e poi esige che i
# PRIMI 11 byte ricevuti siano la risposta (inizia con 02, checksum giusto), altrimenti -601 subito;
# per la risposta aspetta fino a 3 s. Il bus vero quindi non si inoltra: verso la COM va solo un poll
# pulito (l'ultimo visto sul bus) ogni 100 ms e, dopo una richiesta, silenzio fino alla risposta.
attesa = {"fino": 0.0, "tx": False}
attesa_lock = threading.Lock()
ultimo_poll = [None]


def frames(data):
    i = 0
    while i + 11 <= len(data):
        w = data[i:i + 11]
        if w[9] and w[9] % 16 == 0 and sum(w[:10]) % 256 == w[10]:
            yield w
            i += 11
        else:
            i += 1


def from_router():
    for raw in p.stdout:
        line = raw.decode("ascii", "replace").strip()
        if line.startswith("B "):
            data = bytes.fromhex(line[2:])
            log("BUS", data.hex(" "))
            with attesa_lock:
                in_attesa = time.monotonic() < attesa["fino"]
                for w in frames(data):
                    if w[0] == 0x00:
                        ultimo_poll[0] = w
                    elif w[0] == 0x02 and in_attesa and attesa["tx"]:
                        tocom.put(w)
                        log("RISP", w.hex(" "))
                        attesa["fino"] = 0.0
                        in_attesa = False
        elif line.startswith("T "):
            with attesa_lock:
                attesa["tx"] = True
                # la centralina non risponde alle scritture: trasmessa la scrittura, si torna ai poll
                # (LabTools rilegge subito il registro per verificarla)
                if attesa.get("tipo") == 0x01:
                    attesa["fino"] = 0.0
            log("TX", bytes.fromhex(line[2:]).hex(" "))
        elif line.startswith("X "):
            log("RIF", line[2:])
        else:
            log("INF", line)
    log("INF", f"collegamento chiuso, codice {p.wait()}")
    os._exit(1)


def from_pc():
    # un solo thread fa lettura e scrittura sulla COM, così un poll parte solo dopo aver visto che non è
    # arrivata una richiesta (con due thread un poll poteva finire subito dopo la richiesta: -601)
    buf = b""
    last = time.monotonic()
    ultimo_invio = 0.0
    while True:
        d = com.read(64)
        now = time.monotonic()
        if d:
            buf += d
            last = now
        # un frame completo (11 byte) parte subito; uno spezzato dopo 30 ms di silenzio
        while len(buf) >= 11:
            fr, buf = buf[:11], buf[11:]
            log("PC", fr.hex(" "))
            with attesa_lock:
                attesa["fino"] = time.monotonic() + 3.0
                attesa["tx"] = False
                attesa["tipo"] = fr[0]
            while not tocom.empty():
                tocom.get_nowait()
            p.stdin.write(b"F " + fr.hex().encode() + b"\n")
        if buf and now - last > 0.03:
            log("PC", buf.hex(" ") + "  (incompleto, non inviato)")
            buf = b""
        if buf:
            continue
        while not tocom.empty():
            com.write(tocom.get_nowait())
        with attesa_lock:
            libero = time.monotonic() >= attesa["fino"]
            fr = ultimo_poll[0]
        if libero and fr and now - ultimo_invio >= 0.1:
            com.write(fr)
            ultimo_invio = now


threading.Thread(target=from_router, daemon=True).start()
try:
    from_pc()
except KeyboardInterrupt:
    log("INF", "fermato dall'utente")
    p.terminate()
