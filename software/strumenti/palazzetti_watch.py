"""Sorveglia il CSV del monitor passivo e termina (con un messaggio) al primo evento rilevante.
Blocchi letti dal display (vedi analisi):
  0x200A: T3 fumi, T4, T1 acqua x10, T2 x10      -> payload "T3 00 00 00 T1lo T1hi T2lo T2hi"
  0x201C: stato, ., deltaP (0x2020)               -> payload "SS 00 00 00 DPlo DPhi 00 00"
  0x2026: 0, giri ventilatore (0x2028), potenza   -> payload "00 00 RPMlo RPMhi PWR 00 00 00"
Ogni 10 minuti scrive un riepilogo in watch.log.
"""
import csv, datetime, glob, os, sys, time

FUMI_MAX = int(sys.argv[1]) if len(sys.argv) > 1 else 230   # soglia di allarme fumi (°C), solo per questo script

here = os.path.dirname(os.path.abspath(__file__))
src = max(glob.glob(os.path.join(here, "frames_*.csv")), key=os.path.getmtime)
log = open(os.path.join(here, "watch.log"), "a", encoding="utf-8")

def out(msg):
    line = f"{datetime.datetime.now():%H:%M:%S} {msg}"
    print(line, flush=True); log.write(line + "\n"); log.flush()

st = dict(pwr=None, status=None, dp=None, rpm=None, t1=None, t2=None, t3=None)
status_since = time.time(); bad_pwr = 0
mins = dict(t3=999, t3max=0, dpmax=0)
last_data = time.time(); last_sum = time.time()
out(f"sorveglianza avviata su {os.path.basename(src)}")

f = open(src, newline="")
f.seek(0, 2)
buf = ""
while True:
    chunk = f.read()
    if not chunk:
        # il monitor può essere riavviato (letture attive): passa al CSV più recente
        if time.time() - last_data > 15:
            newest = max(glob.glob(os.path.join(here, "frames_*.csv")), key=os.path.getmtime)
            if newest != src:
                src = newest; f.close(); f = open(src, newline=""); buf = ""
                out(f"passo a {os.path.basename(src)}"); last_data = time.time(); continue
        if time.time() - last_data > 180:
            out("EVENTO: nessun dato dal monitor da 180 s"); sys.exit(1)
        if time.time() - last_sum > 600:
            out(f"riepilogo: P{st['pwr']} stato {st['status']} acqua {st['t1']} fumi {st['t3']} "
                f"(min {mins['t3']}, max {mins['t3max']}) deltaP {st['dp']} (max {mins['dpmax']}) rpm {st['rpm']}")
            mins = dict(t3=999, t3max=0, dpmax=0); last_sum = time.time()
        time.sleep(2); continue
    last_data = time.time()
    buf += chunk
    *lines, buf = buf.split("\n")
    for row in csv.reader(lines):
        if len(row) < 3 or row[1] != "00": continue
        try: p = [int(x, 16) for x in row[2].split()]
        except ValueError: continue
        if len(p) != 8: continue
        if p[1:4] == [0, 0, 0] and p[6:8] == [0, 0] and 300 < p[4] + 256 * p[5] < 4000:
            s, dp = p[0], p[4] + 256 * p[5]
            if s != st["status"]:
                out(f"stato {st['status']} -> {s}"); st["status"] = s; status_since = time.time()
                if s >= 200: out(f"EVENTO: stato di errore {s}"); sys.exit(2)
            st["dp"] = dp; mins["dpmax"] = max(mins["dpmax"], dp)
        elif (p[1:4] == [0, 0, 0] and 400 < p[4] + 256 * p[5] < 900
              and 200 < p[6] + 256 * p[7] < 800 and 60 < p[0] < 250):
            st["t3"], st["t1"], st["t2"] = p[0], (p[4] + 256 * p[5]) / 10, (p[6] + 256 * p[7]) / 10
            mins["t3"] = min(mins["t3"], p[0]); mins["t3max"] = max(mins["t3max"], p[0])
            if st["t1"] >= 85: out(f"EVENTO: acqua {st['t1']} °C"); sys.exit(3)
            if st["t3"] >= FUMI_MAX: out(f"EVENTO: fumi {st['t3']} °C"); sys.exit(4)
        elif p[0:2] == [0, 0] and p[5:8] == [0, 0, 0] and 1 <= p[4] <= 5 and 1500 < p[2] + 256 * p[3] < 4000:
            st["rpm"] = p[2] + 256 * p[3]
            if p[4] != st["pwr"]:
                out(f"potenza {st['pwr']} -> {p[4]}"); st["pwr"] = p[4]
                bad_pwr = bad_pwr + 1 if p[4] != 5 else 0
            if bad_pwr and p[4] != 5:
                out(f"EVENTO: potenza tornata a {p[4]}"); sys.exit(5)
    if st["status"] not in (None, 6) and time.time() - status_since > 120:
        out(f"EVENTO: stato {st['status']} da oltre 2 minuti"); sys.exit(6)
