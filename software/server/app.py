#!/usr/bin/env python3
"""Servizio caldaia (Palazzetti DC15, centralina Fumis ALPHA).

- collega l'agente sul router (ssh nel tunnel WireGuard) e ne legge le righe R/D/W/I
- salva lo storico in SQLite, riconosce eventi e allarmi, manda email, gestisce il riavvio automatico
- espone l'interfaccia web e le API su 127.0.0.1 (Apache fa da proxy HTTPS)

Solo libreria standard di Python.
Gestione utenti:  python3 app.py adduser NOME   |   python3 app.py deluser NOME   |   python3 app.py users
tado°:            python3 app.py tado-accedi   (accesso con codice dispositivo; poi solo letture)
"""
import configparser, email.message, getpass, hashlib, hmac, http.server, json, os, queue, re
import secrets, smtplib, sqlite3, ssl, subprocess, sys, threading, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tado  # noqa: E402  client tado° in sola lettura

ETC = os.environ.get("CALDAIA_ETC", "/etc/caldaia")
VAR = os.environ.get("CALDAIA_VAR", "/var/lib/caldaia")
WWW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "www")
CFG = configparser.ConfigParser()
CFG.read(os.path.join(ETC, "caldaia.ini"))
LISTEN = ("127.0.0.1", int(CFG.get("web", "port", fallback="8100")))
DP_TOL = 15                       # PAR89
OFFLINE_S = 300
# test uscite (registro 0x2040, verificato con LabTools il 01/01/2027 a caldaia spenta e fredda):
# una sola uscita alla volta; durata massima per uscita; "cold" = solo con i fumi sotto COLD_FUMI
OUT_TEST = {
    0x01: {"name": "Resistenza di accensione", "max": 60, "cold": True},
    0x02: {"name": "Ventola fumi", "max": 120, "cold": False},
    0x04: {"name": "Ventola aria", "max": 120, "cold": False},
    0x08: {"name": "Coclea", "max": 30, "cold": True},
    0x10: {"name": "Pompa", "max": 300, "cold": False},
}
COLD_FUMI = 50
POLLED = {0x200A, 0x201C, 0x2012, 0x2026, 0x202A, 0x2000, 0x203A, 0x203C, 0x2044, 0x209A, 0x1C30}  # letti a ogni giro dall agente
DEFAULT_OPTS = {"restartPower": False, "restartFlame": False, "tries": 2, "mail": "",
                "nOff": True, "nAlarm": True, "nAsh": True, "nRestart": True, "nOffline": True,
                "ashCapKg": None, "ashBase": None, "readMode": "precisa"}
# frequenza di lettura dal router: secondi tra un giro di letture e il successivo.
# Provato sul bus il 01/01/2027: a 1 s tutte le 11 letture riescono, nessuna fallita.
READ_MODES = {"precisa": 1, "normale": 5, "leggera": 30}
FINE_DAYS = 7      # i campioni più vecchi di così vengono diradati a uno ogni 30 s
STATE_NAME = {0: "spenta", 1: "spenta (timer)", 2: "controllo prima dell'accensione", 3: "preriscaldamento",
              4: "accensione: carica il pellet", 5: "accensione: controllo fiamma", 6: "accesa",
              9: "raffreddamento acqua", 10: "fiamma in spegnimento", 11: "pulizia del braciere", 12: "raffreddamento"}
ALARM = {253: ("Pellet esaurito", "Ricarica il serbatoio del pellet, svuota il braciere e riaccendi."),
         243: ("Braciere sporco o fuori posto", "A caldaia fredda pulisci il braciere, rimettilo bene in sede e riaccendi."),
         241: ("Canna fumaria ostruita", "Non riaccendere: fai controllare e pulire la canna fumaria."),
         247: ("Sportello aperto", "Chiudi bene lo sportello del fuoco e del serbatoio, poi riaccendi."),
         248: ("Manca aria per la combustione", "Pulisci braciere e camera di combustione, controlla lo sportello."),
         252: ("Fumi troppo caldi", "Abbassa la potenza e fai pulire la caldaia."),
         249: ("Sensore temperatura acqua guasto", "Chiama l'assistenza."),
         244: ("Sensore temperatura guasto (sonda 2)", "Chiama l'assistenza."),
         245: ("Sensore temperatura guasto (sonda 3)", "Chiama l'assistenza."),
         250: ("Sensore fumi guasto", "Chiama l'assistenza.")}
PARAM_NAMES = {0: "Fuel Ignition time", 1: "FireCheck time", 5: "Fuel Ignition feeder OFF", 6: "Fuel Ignition feeder ON",
               7: "FireCheck feeder OFF", 8: "FireCheck feeder ON", 22: "FuelIgnition FAN1 pressure",
               23: "FireCheck FAN1 pressure", 24: "Power 1 FAN1 pressure", 28: "Power 5 FAN1 pressure",
               51: "Setpoint acqua (SetT)", 57: "MAX Exhaust temp", 69: "Delta T H2O max modulazione pompa",
               71: "Gradient time (*5)", 72: "Delta T Gradient", 82: "MIN pressure value",
               83: "delay MIN pressure (s)", 89: "Tolleranza deltaP (%)"}
try:      # catalogo con spiegazioni (www/params.json): i nomi servono anche per il registro delle modifiche
    PARAM_NAMES.update({int(k): v["name"] for k, v in json.load(open(os.path.join(WWW, "params.json"), encoding="utf-8")).items()})
except (OSError, ValueError):
    pass
PARAM_DC15 = {0: (20, 25), 1: (3, 8), 5: (70, 50), 6: (30, 55), 7: (80, 50), 8: (20, 30), 22: (70, 45), 23: (90, 55),
              24: (40, 35), 28: (65, 55), 57: (67, 150), 69: (2, 1), 71: (6, 10), 72: (2, 1), 82: (10, 5), 83: (30, 70)}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------ database
class DB:
    def __init__(self, path):
        self.c = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS samples(t INTEGER PRIMARY KEY, status INT, t1 REAL, t2 REAL, t3 REAL, t5 REAL,
            dp INT, rpm INT, pwr INT, setp INT, pellet INT, io TEXT);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, t INT, kind TEXT, sev TEXT, title TEXT, detail TEXT, tech TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, t INT, user TEXT, what TEXT, old TEXT, new TEXT, result TEXT);
        CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, hash TEXT);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user TEXT, exp INT);
        CREATE TABLE IF NOT EXISTS invites(id INTEGER PRIMARY KEY, token TEXT UNIQUE, email TEXT, note TEXT,
                                           created INT, exp INT, by TEXT, used INT, revoked INT);
        CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS regs(t INT, addr INT, data TEXT);
        CREATE INDEX IF NOT EXISTS regs_t ON regs(t);
        """)
        cols = [c[1] for c in self.c.execute("PRAGMA table_info(samples)")]
        for col in ("plevel", "dpt"):     # plevel: sensore ultrasuoni, cm dal pellet; dpt: obiettivo di tiraggio
            if col not in cols:
                self.c.execute(f"ALTER TABLE samples ADD COLUMN {col} INT")
        self.c.commit()

    def q(self, sql, args=(), one=False):
        with self.lock:
            cur = self.c.execute(sql, args)
            rows = cur.fetchall()
            self.c.commit()
        return (rows[0] if rows else None) if one else rows

    def get(self, k, default=None):
        r = self.q("SELECT v FROM kv WHERE k=?", (k,), one=True)
        return json.loads(r[0]) if r else default

    def put(self, k, v):
        self.q("INSERT OR REPLACE INTO kv VALUES(?,?)", (k, json.dumps(v)))


os.makedirs(VAR, exist_ok=True)
db = DB(os.path.join(VAR, "caldaia.db"))


def opts():
    return {**DEFAULT_OPTS, **db.get("opts", {})}


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1)
    return salt.hex() + "$" + h.hex()


def check_pw(pw, stored):
    salt, h = stored.split("$")
    return hmac.compare_digest(hash_pw(pw, bytes.fromhex(salt)), stored)


# ------------------------------------------------------------------ tado° (sola lettura)
class TadoPoller:
    """Legge il termostato tado° ogni `interval_min` minuti, tenendo le richieste sotto il limite giornaliero.

    Il token di aggiornamento sta in VAR/tado/token.json (mai nel repo). Accesso: python3 app.py tado-accedi
    Costo al giorno con i valori predefiniti: 72 letture delle stanze (ogni 20 min) + 4 dei dispositivi (ogni 6 ore)
    + 3 per stanze e programma orario (una volta al giorno) + 1 per trovare la casa = circa 80 su 100.
    """
    DEV_EVERY = 6 * 3600
    SCHED_EVERY = 24 * 3600

    def __init__(self):
        c = CFG["tado"] if CFG.has_section("tado") else {}
        self.interval = max(15, int(c.get("interval_min", "20"))) * 60
        self.enabled = str(c.get("enabled", "yes")).lower() not in ("no", "0", "false")
        self.api = tado.Tado(os.path.join(VAR, "tado"), max_per_day=int(c.get("max_per_day", "85")), log=log)
        self.data = db.get("tado", {}) or {}
        self.error = None
        self.token_mtime = None
        self.kick = threading.Event()        # lettura anticipata: il contatto del termostato sulla caldaia è cambiato
        self.wait = self.interval

    def _tok_mtime(self):
        try:
            return os.path.getmtime(self.api.token_path)
        except OSError:
            return None

    def _save(self):
        db.put("tado", self.data)

    def _age(self, k):
        return time.time() - self.data.get(k + "_t", 0)

    FAST = 5 * 60          # lettura più frequente possibile
    RESERVE = 10           # richieste tenute da parte per i comandi e i dispositivi

    def next_wait(self):
        """Distribuisce le richieste rimaste fino a mezzanotte: di mattina ogni ~20 minuti,
        più spesso se ne avanzano (mai meno di 5 minuti, mai più di `interval`)."""
        lt = time.localtime()
        left_s = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + 1, 0, 0, 0, 0, 0, -1)) - time.time()
        left = self.api.max_per_day - self.api.used_today() - self.RESERVE
        r = (self.api.rate or {}).get("rimaste")
        if r is not None and str(r).isdigit():
            left = min(left, int(r) - self.RESERVE)
        if left <= 0:
            return self.interval
        return int(min(self.interval, max(self.FAST, left_s / left)))

    def step(self):
        d = self.data
        if not d.get("home"):
            me = self.api.get("me")
            d["home"] = (me.get("homes") or [{}])[0].get("id")
            d["homeName"] = (me.get("homes") or [{}])[0].get("name")
            self._save()
        p = f"homes/{d['home']}"
        if self._age("zones") >= self.SCHED_EVERY:
            zones = self.api.get(p + "/zones")
            d["zones"] = [{"id": z.get("id"), "name": z.get("name"), "type": z.get("type")} for z in zones]
            d["zones_t"] = time.time()
            sched = {}
            for z in [z for z in d["zones"] if z["type"] == "HEATING"][:1]:   # una sola stanza: la casa ha un termostato
                tt = self.api.get(f"{p}/zones/{z['id']}/schedule/activeTimetable")
                blocks = self.api.get(f"{p}/zones/{z['id']}/schedule/timetables/{tt.get('id')}/blocks")
                sched[str(z["id"])] = {"timetable": tt.get("type"), "blocks": [
                    {"day": b.get("dayType"), "start": b.get("start"), "end": b.get("end"),
                     "power": (b.get("setting") or {}).get("power"),
                     "temp": ((b.get("setting") or {}).get("temperature") or {}).get("celsius"),
                     "geo": b.get("geolocationOverride")} for b in blocks]}
            d["schedule"] = sched
            d["names_t"] = time.time()
            self._save()
        elif self._age("names") >= self.DEV_EVERY:     # i nomi delle stanze si possono cambiare dall'app tado: rilettura ogni 6 ore, 1 richiesta
            zones = self.api.get(p + "/zones")
            d["zones"] = [{"id": z.get("id"), "name": z.get("name"), "type": z.get("type")} for z in zones]
            d["names_t"] = time.time()
            self._save()
        if self._age("devices") >= self.DEV_EVERY:
            devs = self.api.get(p + "/devices")
            d["devices"] = [{"type": x.get("deviceType"), "serial": x.get("shortSerialNo") or x.get("serialNo"),
                             "fw": x.get("currentFwVersion"),
                             "online": (x.get("connectionState") or {}).get("value"),
                             "since": (x.get("connectionState") or {}).get("timestamp"),
                             "battery": x.get("batteryState"), "pairing": x.get("inPairingMode")} for x in devs]
            d["devices_t"] = time.time()
            self._save()
        self.read_rooms()

    def read_rooms(self):
        """Legge lo stato delle stanze (1 richiesta) e aggiorna la cache."""
        d = self.data
        zs = self.api.get(f"homes/{d['home']}/zoneStates").get("zoneStates") or {}
        names = {str(z["id"]): z["name"] for z in d.get("zones", [])}
        rooms = []
        for zid, st in zs.items():
            sd, sett = st.get("sensorDataPoints") or {}, st.get("setting") or {}
            act = (st.get("activityDataPoints") or {}).get("heatingPower") or {}
            ov = st.get("overlay") or {}
            nxt = st.get("nextScheduleChange") or {}
            rooms.append({"id": zid, "name": names.get(zid, f"Zona {zid}"),
                          "temp": (sd.get("insideTemperature") or {}).get("celsius"),
                          "tempAt": (sd.get("insideTemperature") or {}).get("timestamp"),
                          "hum": (sd.get("humidity") or {}).get("percentage"),
                          "power": sett.get("power"), "target": (sett.get("temperature") or {}).get("celsius"),
                          "heating": act.get("percentage"), "mode": st.get("tadoMode"),
                          "manual": bool(ov), "link": (st.get("link") or {}).get("state"),
                          "overlay": {"power": (ov.get("setting") or {}).get("power"),
                                      "temp": ((ov.get("setting") or {}).get("temperature") or {}).get("celsius"),
                                      "until": (ov.get("termination") or {}).get("typeSkillBasedApp"),
                                      "expiry": (ov.get("termination") or {}).get("projectedExpiry")} if ov else None,
                          "next": {"start": nxt.get("start"),
                                   "temp": (((nxt.get("setting") or {}).get("temperature")) or {}).get("celsius"),
                                   "power": (nxt.get("setting") or {}).get("power")} if nxt else None})
        d["rooms"], d["rooms_t"] = rooms, time.time()
        self._save()

    def run(self):
        if not self.enabled:
            return
        forced = False
        while True:
            wait = self.next_wait()
            mt = self._tok_mtime()
            if mt is None:
                self.error = "non collegato: sul server esegui  python3 app.py tado-accedi"
                wait = 300
            elif self.error and self.error.startswith("accesso") and mt == self.token_mtime:
                wait = 300                       # aspetta un nuovo accesso prima di riprovare
            elif not forced and self._age("rooms") < wait - 30:
                wait -= self._age("rooms")       # dati in cache ancora freschi (es. dopo un riavvio)
            else:
                try:
                    self.step()
                    self.error = None
                    wait = self.next_wait()
                except tado.NeedLogin as e:
                    self.error, self.token_mtime = f"accesso scaduto: {e}", mt
                    log("tado:", e)
                except tado.QuotaExceeded as e:
                    self.error = str(e)
                    log("tado:", e)
                    lt = time.localtime()
                    wait = max(600, time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + 1, 0, 5, 0, 0, 0, -1)) - time.time())
                except Exception as e:           # rete, 5xx: riprova al giro dopo
                    self.error = f"lettura non riuscita: {e}"
                    log("tado:", e)
            self.wait = max(30, wait)
            forced = False
            if self.kick.wait(self.wait):        # il contatto del termostato sulla caldaia è cambiato
                self.kick.clear()
                time.sleep(20)                   # lascia a tado° il tempo di aggiornare il suo stato
                forced = self._age("rooms") >= 4 * 60 and not (self.error or "").startswith("tado° risponde 429")

    # ---------------------------------------------------------------- comandi (approvati dall'utente il 01/01/2027)
    TEMP_MIN, TEMP_MAX = 5.0, 25.0
    UNTIL = {"next": "NEXT_TIME_BLOCK", "timer": "TIMER", "manual": "MANUAL"}

    def command(self, user, b):
        """b: {"action": "set"|"off"|"resume", "temp": 20.5, "until": "next"|"timer"|"manual", "minutes": 60}.
        Scrive su tado°, rilegge subito lo stato e verifica che tado° riporti quanto chiesto."""
        d = self.data
        rooms = d.get("rooms") or []
        if not d.get("home") or not rooms:
            return {"ok": False, "info": "tado° non ancora letto: riprova tra qualche minuto."}
        zone = rooms[0]["id"]
        act = b.get("action")
        until = self.UNTIL.get(b.get("until", "next"))
        if until is None:
            return {"ok": False, "info": "Durata non valida."}
        minutes = None
        if until == "TIMER":
            try:
                minutes = int(b.get("minutes"))
            except (TypeError, ValueError):
                minutes = 0
            if not 5 <= minutes <= 720:
                return {"ok": False, "info": "La durata va da 5 minuti a 12 ore."}
        old = rooms[0]
        old_txt = ("spento" if old.get("power") == "OFF" else f"{old.get('target')} °C") + \
                  (" (manuale)" if old.get("manual") else " (programma)")
        try:
            if act == "set":
                try:
                    temp = round(float(b.get("temp")) * 2) / 2     # passi di 0,5 °C
                except (TypeError, ValueError):
                    return {"ok": False, "info": "Temperatura non valida."}
                if not self.TEMP_MIN <= temp <= self.TEMP_MAX:
                    return {"ok": False, "info": f"La temperatura va da {self.TEMP_MIN:g} a {self.TEMP_MAX:g} °C."}
                self.api.set_overlay(d["home"], zone, temp, until, minutes)
                new_txt, check = f"{temp:g} °C", lambda r: r["manual"] and r["power"] == "ON" and r["target"] == temp
            elif act == "off":
                self.api.set_overlay(d["home"], zone, None, until, minutes)
                new_txt, check = "spento", lambda r: r["manual"] and r["power"] == "OFF"
            elif act == "resume":
                self.api.resume_schedule(d["home"], zone)
                new_txt, check = "torna al programma", lambda r: not r["manual"]
            else:
                return {"ok": False, "info": "Comando non valido."}
            if act != "resume":
                new_txt += {"NEXT_TIME_BLOCK": " fino al prossimo cambio del programma",
                            "TIMER": f" per {minutes} min", "MANUAL": " finché non torni al programma"}[until]
            self.read_rooms()
            r = next((x for x in self.data.get("rooms", []) if x["id"] == zone), {})
            ok = bool(r) and check(r)
            self.error = None
        except (tado.TadoError, ValueError) as e:
            audit(user, "tado°", old_txt, locals().get("new_txt", act), f"ERRORE: {e}")
            return {"ok": False, "info": f"tado° non ha accettato il comando: {e}"}
        audit(user, "tado°", old_txt, new_txt, "OK, confermato da tado°" if ok else "inviato, ma tado° riporta altro")
        log("tado: comando", act, "da", user, "->", "ok" if ok else "non confermato")
        return {"ok": ok, "info": "Fatto: tado° lo conferma." if ok else
                "Comando inviato, ma rileggendo tado° non riporta ancora l'impostazione chiesta."}

    def public(self):
        d = self.data
        return {"enabled": self.enabled, "connected": self._tok_mtime() is not None, "error": self.error,
                "home": d.get("homeName"), "rooms": d.get("rooms", []), "roomsAt": d.get("rooms_t"),
                "devices": d.get("devices", []), "devicesAt": d.get("devices_t"),
                "schedule": d.get("schedule", {}), "scheduleAt": d.get("zones_t"),
                "interval": round(self.wait / 60), "usedToday": self.api.used_today(),
                "maxPerDay": self.api.max_per_day, "rate": self.api.rate}


tadop = TadoPoller()


# ------------------------------------------------------------------ email
_last_mail = {}


def send_mail(subject, body, kind=None, force=False, to=None):
    to = to or opts()["mail"]
    if not to or not CFG.has_section("smtp"):
        log("email non inviata (manca indirizzo o configurazione SMTP):", subject)
        return False, "Manca l'indirizzo o la configurazione del server di posta."
    if kind and not force and time.time() - _last_mail.get(kind, 0) < 1800:
        return False, "già inviata da poco"
    _last_mail[kind] = time.time()
    s = CFG["smtp"]
    m = email.message.EmailMessage()
    m["From"], m["To"], m["Subject"] = s.get("from", s.get("user")), to, "Caldaia: " + subject
    m.set_content(body + f"\n\n{SITE}\n")
    try:
        port = s.getint("port", 587)
        if port == 465:
            srv = smtplib.SMTP_SSL(s["host"], port, context=ssl.create_default_context(), timeout=20)
        else:
            srv = smtplib.SMTP(s["host"], port, timeout=20)
            srv.starttls(context=ssl.create_default_context())
        if s.get("user"):
            srv.login(s["user"], s["password"])
        srv.send_message(m)
        srv.quit()
        log("email inviata:", subject)
        return True, "inviata"
    except Exception as e:
        log("email fallita:", e)
        return False, f"Invio fallito: {e}"


# ------------------------------------------------------------------ accesso temporaneo per il tecnico
SITE = CFG.get("web", "url", fallback="https://iot.jdevpro.it") if CFG.has_section("web") else "https://iot.jdevpro.it"
ASSIST_HOURS = (2, 24, 72)
TECH = "tecnico "                           # prefisso dei nomi utente creati da un link di assistenza
is_tech = lambda user: str(user).startswith(TECH)


def tech_name(inv_id, email):
    return f"{TECH}{email} (#{inv_id})"


def support_list():
    now = int(time.time())
    rows = db.q("SELECT id,email,note,created,exp,by,used,revoked FROM invites WHERE exp > ? OR created > ? ORDER BY id DESC LIMIT 20",
                (now - 7 * 86400, now - 7 * 86400))
    return [{"id": r[0], "email": r[1], "note": r[2], "created": r[3], "exp": r[4], "by": r[5], "used": r[6],
             "state": "revocato" if r[7] else "scaduto" if r[4] <= now else "attivo"} for r in rows]


def support_create(user, b):
    email_to = str(b.get("email", "")).strip()[:200]
    note = str(b.get("note", "")).strip()[:200]
    try:
        hours = int(b.get("hours", 24))
    except (TypeError, ValueError):
        hours = 0
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email_to):
        return {"ok": False, "info": "Indirizzo email non valido."}
    if hours not in ASSIST_HOURS:
        return {"ok": False, "info": "Durata non valida."}
    now = int(time.time())
    if db.q("SELECT count(*) FROM invites WHERE created > ?", (now - 86400,), one=True)[0] >= 10:
        return {"ok": False, "info": "Troppi link creati nelle ultime 24 ore: revoca o aspetta."}
    if not CFG.has_section("smtp"):
        return {"ok": False, "info": "Manca la configurazione del server di posta."}
    tok = secrets.token_urlsafe(32)
    exp = now + hours * 3600
    db.q("INSERT INTO invites(token,email,note,created,exp,by,used,revoked) VALUES(?,?,?,?,?,?,0,0)",
         (hashlib.sha256(tok.encode()).hexdigest(), email_to, note, now, exp, user))
    inv_id = db.q("SELECT id FROM invites WHERE token=?", (hashlib.sha256(tok.encode()).hexdigest(),), one=True)[0]
    until = time.strftime("%d/%m/%Y alle %H:%M", time.localtime(exp))
    body = (f"Buongiorno,\n\nti è stato dato un accesso temporaneo al monitoraggio della caldaia a pellet, "
            f"per darci assistenza.\n\nApri questo link (vale fino al {until}):\n{SITE}/?assist={tok}\n\n"
            "Con questo accesso vedi i dati in tempo reale, lo storico e gli avvisi, e puoi cambiare i parametri e "
            "provare le uscite. Ogni modifica viene registrata.\n"
            + (f"\nNota: {note}\n" if note else "") +
            "\nSe non aspettavi questo messaggio, ignoralo: il link scade da solo.")
    ok, info = send_mail("accesso per l'assistenza", body, force=True, to=email_to)
    if not ok:
        db.q("UPDATE invites SET revoked=1 WHERE id=?", (inv_id,))
        audit(user, "Link assistenza", "", email_to, "email non inviata")
        return {"ok": False, "info": info}
    audit(user, "Link assistenza", "", f"{email_to}, {hours} ore", "OK")
    log("link assistenza creato per", email_to, hours, "ore")
    return {"ok": True, "info": f"Link inviato a {email_to}, vale fino al {until}."}


def support_revoke(user, b):
    try:
        inv_id = int(b.get("id"))
    except (TypeError, ValueError):
        return {"ok": False, "info": "Link non valido."}
    r = db.q("SELECT email FROM invites WHERE id=?", (inv_id,), one=True)
    if not r:
        return {"ok": False, "info": "Link non trovato."}
    db.q("UPDATE invites SET revoked=1 WHERE id=?", (inv_id,))
    db.q("DELETE FROM sessions WHERE user=?", (tech_name(inv_id, r[0]),))
    audit(user, "Link assistenza revocato", r[0], "revocato", "OK")
    return {"ok": True, "info": "Link revocato: il tecnico non può più entrare."}


def mail_async(*a, **k):
    threading.Thread(target=send_mail, args=a, kwargs=k, daemon=True).start()


# ------------------------------------------------------------------ collegamento con l'agente sul router
class Link:
    def __init__(self):
        self.p = None
        self.raw = {}          # addr -> (t, bytes)
        self.display = None
        self.panel = [tuple(x) for x in db.get("panel", [])]   # scritture del pannello viste sul bus: [(t, addr, bytes hex)], salvate
        self.lastline = 0
        self.waiters = {}      # addr -> Queue
        self.lock = threading.Lock()
        self.lastreg = {}      # addr -> bytes dell'ultima lettura salvata in regs
        self.test = None       # test uscite in corso: {"mask", "until", "user"}; lo spegnimento a tempo lo fa l'agente

    def cmdline(self):
        r = CFG["router"] if CFG.has_section("router") else {}
        key = r.get("key", "/opt/caldaia/.ssh/router_rsa")
        host = r.get("host", "10.77.0.2")
        poll = READ_MODES.get(opts().get("readMode"), int(r.get("poll", "20")))
        # ferma un agente rimasto da una connessione precedente (solo se quel pid è davvero l'agente),
        # poi copia i comandi che arrivano su stdin nel file letto dall'agente; se la connessione cade, chiude l'agente.
        # stdin passa dal descrittore 3: una shell senza job control darebbe /dev/null al processo in background.
        remote = ("p=$(cat /tmp/fumis_agent.pid 2>/dev/null); [ -n \"$p\" ] && grep -q fumis_agent /proc/$p/cmdline 2>/dev/null "
                  "&& kill $p && sleep 1; echo $$ > /tmp/fumis_agent.pid; rm -f /tmp/fumis_cmd; exec 3<&0; "
                  "(while read l <&3; do echo \"$l\" >> /tmp/fumis_cmd; done; kill $$) & "
                  f"exec lua /root/fumis_agent.lua {poll} </dev/null 3<&-")
        return ["ssh", "-i", key, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
                "-o", "HostKeyAlgorithms=+ssh-rsa", "-o", "PubkeyAcceptedAlgorithms=+ssh-rsa",
                "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-o", "ConnectTimeout=15",
                "-o", "StrictHostKeyChecking=accept-new", "-o", f"UserKnownHostsFile={os.path.dirname(key)}/known_hosts",
                "-o", "LogLevel=ERROR", f"root@{host}", remote]

    def run(self):
        while True:
            try:
                self.p = subprocess.Popen(self.cmdline(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True, bufsize=1)
                for line in self.p.stdout:
                    self.handle(line.strip())
                self.p.wait()
                log("agente terminato, codice", self.p.returncode)
            except Exception as e:
                log("errore collegamento:", e)
            time.sleep(10)

    def handle(self, line):
        now = time.time()
        if line.startswith("R "):
            m = re.match(r"R ([0-9A-F]{4}) ((?:[0-9a-f]{2} ?){8})$", line)
            if m:
                self.lastline = now
                addr, d = int(m.group(1), 16), bytes.fromhex(m.group(2).replace(" ", ""))
                self.raw[addr] = (now, d)
                if 0x2000 <= addr < 0x2100 and self.lastreg.get(addr) != d:   # storico di ogni registro che cambia
                    self.lastreg[addr] = d
                    db.q("INSERT INTO regs VALUES(?,?,?)", (int(now), addr, d.hex()))
                q = self.waiters.get(("R", addr))
                if q:
                    q.put(d)
                elif addr not in POLLED and not 0x2000 <= addr < 0x2100:   # letture manuali: nel log, per diagnosi
                    log(line)
                if addr == 0x1C30:              # ultimo registro del giro
                    logic.on_cycle()
        elif line.startswith("P "):            # scrittura del pannello (per identificare i comandi, es. test uscite)
            m = re.match(r"P ([0-9A-F]{4}) ((?:[0-9a-f]{2} ?){6})$", line)
            if m:
                self.panel = (self.panel + [(int(now), m.group(1), m.group(2))])[-200:]
                db.put("panel", self.panel)
                log(line)
        elif line.startswith("D "):
            self.lastline = now
            self.display = line[2:]
        elif line.startswith("T "):            # test uscite: esito di un comando, oppure "T 0 OK fine" a tempo scaduto
            m = re.match(r"T (\d+) (OK|ERR) ?(.*)", line)
            if m:
                q = self.waiters.get(("T", 0x2040))
                if q:
                    q.put((m.group(2) == "OK", m.group(3)))
                elif m.group(1) == "0":
                    t = self.test
                    if m.group(2) == "OK":
                        self.test = None
                    if t:
                        audit(t["user"], "Test uscite", OUT_TEST.get(t["mask"], {}).get("name", t["mask"]), "spenta a tempo",
                              "OK" if m.group(2) == "OK" else m.group(3))
            log(line)
        elif line.startswith("I test uscite"):
            self.test = None
            log("agente:", line)
        elif line.startswith("W "):
            m = re.match(r"W ([0-9A-F]{4}) (\d+) (OK|ERR) ?(.*)", line)
            if m:
                q = self.waiters.get(("W", int(m.group(1), 16)))
                if q:
                    q.put((m.group(3) == "OK", m.group(4)))
            log(line)
        elif line:
            log("agente:", line)

    def restart_agent(self):
        """ferma l'agente: run() lo riavvia dopo 10 s con la frequenza di lettura nuova"""
        p = self.p
        if p and p.poll() is None:
            p.terminate()

    def send(self, text):
        p = self.p
        if not p or p.poll() is not None:
            raise RuntimeError("Caldaia non collegata")
        p.stdin.write(text + "\n")
        p.stdin.flush()

    def request(self, kind, addr, line, timeout):
        q = queue.Queue()
        with self.lock:                      # un comando alla volta
            self.waiters[(kind, addr)] = q
            try:
                self.send(line)
                return q.get(timeout=timeout)
            except queue.Empty:
                return None
            finally:
                self.waiters.pop((kind, addr), None)

    def write(self, addr, value):
        r = self.request("W", addr, f"W {addr:04X} {int(value)}", 60)
        return r if r else (False, "nessuna risposta dalla caldaia")

    def test_active(self):
        """test in corso; dopo la scadenza + 60 s lo si considera finito anche senza conferma (l'agente lo spegne da sé)"""
        t = self.test
        if t and time.time() > t["until"] + 60:
            self.test = t = None
        return t

    def out_test(self, mask, secs):
        r = self.request("T", 0x2040, f"T {int(mask)} {int(secs)}", 60)
        return r if r else (False, "nessuna risposta dalla caldaia")

    def read(self, addr):
        return self.request("R", addr, f"R {addr:04X}", 30)


link = Link()


def w16(d, i):
    return d[i] + 256 * d[i + 1]


# ------------------------------------------------------------------ logica: stato, eventi, riavvio
class Logic:
    def __init__(self):
        self.now = {}
        self.prev_status = None
        self.prev_pwr = None
        self.t3hist = []          # (t, t3, status) ultimi 30 minuti
        self.dp_out = None
        self.offline_sent = False
        self.last_sample = 0
        self.limits = db.get("plimits", {})
        self.restart = db.get("restart", {"pending": False, "tries": 0, "since": 0, "check": 0})
        self.blocks = db.get("blocks", {})
        self.manual_off = db.get("manual_off", 0)
        self.params = db.get("params", {})
        self.pellet_ref = None

    def event(self, kind, sev, title, detail, tech="", mail_opt=None):
        db.q("INSERT INTO events(t,kind,sev,title,detail,tech) VALUES(?,?,?,?,?,?)",
             (int(time.time()), kind, sev, title, detail, tech))
        log("EVENTO", sev, title, "-", detail)
        if mail_opt and opts().get(mail_opt):
            mail_async(title, detail + (f"\n\nDettaglio tecnico: {tech}" if tech else ""), kind=kind)

    def block(self, key, text):
        self.blocks[key] = {"t": int(time.time()), "text": text}
        db.put("blocks", self.blocks)

    def decode(self):
        r = {a: d for a, (t, d) in link.raw.items() if time.time() - t < 120}
        n = {"t": int(time.time()), "display": link.display}
        if 0x200A in r:
            d = r[0x200A]
            n.update(t3=w16(d, 0), t1=w16(d, 4) / 10, t2=w16(d, 6) / 10)
        if 0x201C in r:
            n.update(status=w16(r[0x201C], 0), dp=w16(r[0x201C], 4))
        if 0x2012 in r:
            n["t5"] = w16(r[0x2012], 0) / 10
        if 0x2026 in r:
            n["rpm"] = w16(r[0x2026], 2)
        if 0x202A in r:
            n["pwr"] = r[0x202A][0]
        if 0x2000 in r:
            n.update(dp_target=w16(r[0x2000], 0), pellet=w16(r[0x2000], 2))
        if 0x203A in r:
            n["plevel"] = w16(r[0x203A], 0)   # LevelTronic: distanza sensore-pellet in cm (alto = serbatoio vuoto)
        if 0x203C in r:
            n["io"] = r[0x203C].hex(" ")
        if 0x209A in r:
            n["feeder_s"] = r[0x209A][0] / 10
        if 0x1C30 in r:
            n["setT"] = r[0x1C30][3]
            self.params["51"] = n["setT"]
        if 0x2081 in r:
            n["fstatus"] = r[0x2081][0]
        n["dp_tol"] = DP_TOL
        # termostato: bit 0x04 del byte 0 di 0x203C, 1 = contatto aperto (non chiede calore).
        # Visto passare 0 -> 1 allo spegnimento da termostato del 31/12/2026; sempre 0 in 322 campioni a caldaia accesa.
        n["thermo"] = (not (r[0x203C][0] & 0x04)) if 0x203C in r else None
        return n

    def on_cycle(self):
        try:
            self._on_cycle()
        except Exception as e:
            log("errore logica:", repr(e))

    def _on_cycle(self):
        n = self.decode()
        if "status" not in n:
            return
        t = n["t"]
        gap = t - self.last_sample if self.last_sample else 0
        if self.offline_sent:
            self.offline_sent = False
            self.event("online", "info", "Di nuovo collegata", f"I dati sono tornati dopo {gap // 60} minuti.")
        self.last_sample = t
        if (self.now or {}).get("thermo") is not None and n.get("thermo") is not None and self.now["thermo"] != n["thermo"]:
            tadop.kick.set()                     # il termostato ha cambiato idea: rileggi subito tado°
        self.now = n
        db.q("INSERT OR REPLACE INTO samples(t,status,t1,t2,t3,t5,dp,rpm,pwr,setp,pellet,io,plevel,dpt) "
             "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
             (t, n.get("status"), n.get("t1"), n.get("t2"), n.get("t3"), n.get("t5"), n.get("dp"),
              n.get("rpm"), n.get("pwr"), n.get("setT"), n.get("pellet"), n.get("io"), n.get("plevel"), n.get("dp_target")))
        st, pw = n["status"], n.get("pwr")
        self.t3hist = [x for x in self.t3hist if t - x[0] <= 1800] + [(t, n.get("t3"), st)]

        # potenza
        if pw is not None and self.prev_pwr is not None and pw != self.prev_pwr:
            self.event("power", "info", f"Potenza cambiata da {self.prev_pwr} a {pw}", "Modifica fatta dal pannello o dall'app.")
        self.prev_pwr = pw

        # fiamma che cala (fumi giù di 40 °C in 3 minuti) e tiraggio fuori fascia
        if st == 6 and n.get("t3") is not None:
            recent = [x[1] for x in self.t3hist if t - x[0] <= 180 and x[1] is not None]
            top = max(recent)
            last = db.q("SELECT max(t) FROM events WHERE kind='t3drop'", one=True)[0] or 0
            if top - n["t3"] >= 40 and t - last > 300:
                self.event("t3drop", "warning", "La fiamma si è abbassata",
                           "In pochi minuti i fumi si sono raffreddati di parecchio: la fiamma ha perso forza. "
                           "Di solito dipende da braciere sporco o pellet che scende male.",
                           f"fumi da {top} a {n['t3']} °C in meno di 3 minuti")
        tgt = n.get("dp_target")
        if st == 6 and tgt and n.get("dp") is not None:
            lo, hi = tgt * (1 - DP_TOL / 100), tgt * (1 + DP_TOL / 100)
            if not lo <= n["dp"] <= hi:
                self.dp_out = self.dp_out or {"start": t, "peak": n["dp"]}
                self.dp_out["peak"] = max(self.dp_out["peak"], n["dp"]) if n["dp"] > hi else min(self.dp_out["peak"], n["dp"])
            elif self.dp_out:
                dur = t - self.dp_out["start"]
                if dur >= 60:
                    forte = self.dp_out["peak"] > hi
                    self.event("dp", "warning", "Fiamma irregolare",
                               f"Per {dur} secondi il tiraggio è stato {'troppo forte' if forte else 'troppo debole'}. "
                               "Se succede spesso: a caldaia spenta e fredda pulisci il braciere e controlla lo sportello.",
                               f"deltaP {self.dp_out['peak']}, obiettivo {tgt} ±{DP_TOL}%")
                self.dp_out = None

        # cambi di stato
        ps = self.prev_status
        if ps is not None and st != ps:
            self.on_status(ps, st, gap)
        elif ps is None and st == 0 and gap > 60:
            pass
        self.prev_status = st

        # cassetto cenere
        o = opts()
        if o["ashBase"] is None and n.get("pellet") is not None:
            o["ashBase"] = n["pellet"]
            db.put("opts", {**db.get("opts", {}), "ashBase": n["pellet"]})
        kg = self.ash_kg()
        if o["ashCapKg"] and kg is not None:
            pct = kg / o["ashCapKg"] * 100
            if pct >= 100 and "ash" not in self.blocks:
                self.block("ash", "Il cassetto cenere è pieno: svuotalo e premi «L'ho svuotato».")
                self.event("ash", "critical", "Cassetto cenere pieno", "Svuota il cassetto cenere. Finché non lo svuoti la caldaia non viene riaccesa in automatico.", mail_opt="nAsh")
            elif pct >= 85 and not db.get("ash_warned"):
                db.put("ash_warned", True)
                self.event("ash", "warning", "Cassetto cenere quasi pieno", f"È pieno circa all'{int(pct)}%. Svuotalo nei prossimi giorni.", mail_opt="nAsh")

        self.restart_step(n)

    def ash_kg(self):
        p, base = self.now.get("pellet"), opts()["ashBase"]
        return None if p is None or base is None else max(0, (p - base) % 65536)

    def flame_died_while_feeding(self):
        """La coclea caricava (stato 6) ma i fumi calavano: fiamma spenta, braciere pieno di pellet."""
        burn = [(t, v) for t, v, s in self.t3hist if s == 6 and v is not None]
        if len(burn) < 5:
            return None
        top = max(v for _, v in burn)
        endv = burn[-1][1]
        return (top, endv) if top - endv >= 50 else None

    def on_status(self, ps, st, gap):
        name = STATE_NAME.get(st, f"codice {st}")
        manual = time.time() - self.manual_off < 600
        if st > 200:
            title, todo = ALARM.get(st, (f"Allarme della caldaia (codice {st})", "Guarda il pannello della caldaia e la guida agli allarmi."))
            died = self.flame_died_while_feeding()
            if died:
                self.block("flame", "La fiamma si è spenta mentre la coclea caricava: svuota il braciere prima di riaccendere.")
                todo = "Il braciere è probabilmente pieno di pellet non bruciato: a caldaia fredda svuotalo, poi riaccendi. " + todo
            self.event("alarm", "critical", title, todo, f"stato {st}" + (f", fumi da {died[0]} a {died[1]} °C" if died else ""), mail_opt="nAlarm")
            threading.Thread(target=lambda: link.read(0x2081), daemon=True).start()
            return
        if st == 11:
            return       # pulizia del braciere: normale, già visibile nello storico
        if st == 6 and ps == 11:
            return
        if st in (0, 1) and ps not in (0, 1):
            n = self.now
            died = self.flame_died_while_feeding()
            if manual:
                self.event("status", "info", "Spenta dall'app", "Spegnimento richiesto da un utente.")
            elif died:
                self.block("flame", "La fiamma si è spenta mentre la coclea caricava: svuota il braciere prima di riaccendere.")
                self.event("flame", "critical", "Braciere pieno di pellet non bruciato",
                           "La caldaia si è spenta dopo che la fiamma era calata mentre la coclea caricava pellet. "
                           "A caldaia fredda svuota il braciere, poi riaccendi. Non viene riaccesa in automatico.",
                           f"fumi da {died[0]} a {died[1]} °C", mail_opt="nAlarm")
            elif gap > 60:
                self.event("power_cut", "warning", "Spenta dopo un'interruzione",
                           f"Per {gap} secondi non sono arrivati dati (probabile mancanza di corrente), poi la caldaia era spenta.",
                           mail_opt="nOff")
                self.restart.update(pending=True, cause="power", since=time.time())
            elif n.get("thermo") is False:
                self.event("status", "info", "Spenta dal termostato", "La casa è in temperatura: il termostato non chiede più calore.")
            elif n.get("thermo") is True:
                self.event("off", "warning", "Spenta mentre il termostato chiede calore",
                           "Si è spenta senza un allarme anche se il termostato chiede calore: probabile problema di accensione o di fiamma. "
                           "Controlla il braciere e il pellet nel serbatoio.", f"da stato {ps}", mail_opt="nOff")
                self.restart.update(pending=True, cause="flame", since=time.time())
            else:
                self.event("off", "warning", "La caldaia si è spenta",
                           "Si è spenta senza un allarme. Può essere il termostato che non chiede più calore oppure un problema di accensione.",
                           f"da stato {ps}", mail_opt="nOff")
                self.restart.update(pending=True, cause="flame", since=time.time())
            db.put("restart", self.restart)
            return
        if ps in (0, 1) and st not in (0, 1):
            self.event("status", "info", "Accensione in corso", f"La caldaia è passata a: {name}.")
            return
        if st == 6 and ps in (2, 3, 4, 5):
            self.event("status", "info", "Accesa", "La fiamma è partita.")

    def restart_step(self, n):
        r, o, st = self.restart, opts(), n["status"]
        if r.get("check") and time.time() > r["check"]:
            ok = st not in (0, 1) and st < 200
            r["check"] = 0
            if ok:
                r.update(pending=False, tries=0)
            db.put("restart", r)
        if not r.get("pending"):
            return
        if st not in (0, 1):
            r.update(pending=False, tries=0)
            db.put("restart", r)
            return
        cause = r.get("cause")
        allowed = (cause == "power" and o["restartPower"]) or (cause == "flame" and o["restartFlame"] and n.get("thermo") is True)
        why = None
        if not allowed:
            return
        if self.blocks:
            why = "; ".join(b["text"] for b in self.blocks.values())
        elif r.get("tries", 0) >= o["tries"]:
            why = f"già fatti {r['tries']} tentativi"
        if why:
            if r.get("pending"):
                self.event("restart_block", "warning", "Riavvio automatico non eseguito", why, mail_opt="nAlarm")
                r["pending"] = False
                db.put("restart", r)
            return
        if time.time() - r.get("since", 0) < 120 or r.get("check"):
            return
        r["tries"] = r.get("tries", 0) + 1
        r["check"] = time.time() + 900
        db.put("restart", r)
        ok, info = link.write(0x2044, 2)
        audit("automatico", "Riaccensione automatica", "spenta", "accesa", "OK" if ok else info)
        self.event("restart", "info" if ok else "warning", "Riaccesa in automatico" if ok else "Riaccensione automatica fallita",
                   f"Tentativo {r['tries']} di {o['tries']}." + ("" if ok else f" {info}"), mail_opt="nRestart")

    def watchdog(self):
        while True:
            time.sleep(30)
            if self.last_sample and time.time() - self.last_sample > OFFLINE_S and not self.offline_sent:
                self.offline_sent = True
                self.event("offline", "warning", "Caldaia non raggiungibile",
                           "Da 5 minuti non arrivano dati. Può essere mancata la corrente o la connessione internet di casa.",
                           mail_opt="nOffline")

    def read_params(self):
        """Legge tutti i parametri PAR0..PAR105 (14 letture da 8 byte)."""
        got = {}
        for base in range(0x1C00, 0x1C6A, 8):
            d = link.read(base)
            if d is None:
                continue
            for i, v in enumerate(d):
                if base - 0x1C00 + i < 0x6A:
                    got[str(base - 0x1C00 + i)] = v
        if got:
            self.params.update(got)
            db.put("params", self.params)
        lim = {}
        for name, start in (("lo", 0x80A2), ("hi", 0x810C)):
            for base in range(start, start + 0x6A, 8):
                d = link.read(base)
                if d is None:
                    continue
                for i, v in enumerate(d):
                    k = base - start + i
                    if k < 0x6A:
                        lim.setdefault(str(k), {})[name] = v
        if lim:
            self.limits = {k: [v.get("lo"), v.get("hi")] for k, v in lim.items()}
            db.put("plimits", self.limits)
        return len(got)


logic = Logic()


def audit(user, what, old, new, result):
    db.q("INSERT INTO audit(t,user,what,old,new,result) VALUES(?,?,?,?,?,?)",
         (int(time.time()), user, what, str(old), str(new), result))


def runtime():
    """Da quando è accesa e quanto ha lavorato oggi, dai campioni salvati.
    Accesa = stato diverso da 0/1 e non in allarme. Gli intervalli senza dati
    oltre OFFLINE_S non vengono contati."""
    on = lambda s: s is not None and s not in (0, 1) and s < 200
    lt = time.localtime()
    midnight = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
    rows = db.q("SELECT t, status FROM samples WHERE t >= ? ORDER BY t", (midnight,))
    today = sum(b[0] - a[0] for a, b in zip(rows, rows[1:]) if on(a[1]) and b[0] - a[0] <= OFFLINE_S)
    last = db.q("SELECT t, status FROM samples ORDER BY t DESC LIMIT 1")
    since, exact = None, False
    if last and on(last[0][1]):
        off = db.q("SELECT max(t) FROM samples WHERE status IN (0, 1) OR status >= 200")[0][0]
        first = db.q("SELECT min(t) FROM samples WHERE t > ?", (off or 0,))[0][0]
        since, exact = first, off is not None
    return {"onSince": since, "onSinceExact": exact, "todayS": int(today)}


def pellet_rate():
    rows = db.q("SELECT t, pellet FROM samples WHERE t > ? AND pellet IS NOT NULL ORDER BY t", (int(time.time()) - 6 * 3600,))
    if len(rows) < 2 or rows[-1][0] - rows[0][0] < 3600:
        return None
    kg = (rows[-1][1] - rows[0][1]) % 65536
    return round(kg / ((rows[-1][0] - rows[0][0]) / 3600), 1)


# ------------------------------------------------------------------ web
login_fail = {}


class H(http.server.BaseHTTPRequestHandler):
    server_version = "caldaia"

    def log_message(self, *a):
        pass

    def ip(self):
        return self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[-1].strip()   # l'ultimo lo aggiunge Apache

    def send_json(self, obj, code=200, cookie=None):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def user(self):
        m = re.search(r"(?:^|;\s*)cs=([A-Za-z0-9_\-]+)", self.headers.get("Cookie", ""))
        if not m:
            return None
        r = db.q("SELECT user, exp FROM sessions WHERE token=?", (hashlib.sha256(m.group(1).encode()).hexdigest(),), one=True)
        return r[0] if r and r[1] > time.time() else None

    def body(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        if n > 20000:
            raise ValueError("troppo grande")
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/api/"):
            user = self.user()
            if not user:
                return self.send_json({"error": "login"}, 401)
            qs = urllib.parse.parse_qs(u.query)
            if u.path == "/api/state":
                return self.send_json(state(user))
            if u.path == "/api/history":
                return self.send_json(history(float(qs.get("h", ["3"])[0])))
            if u.path == "/api/analysis":
                return self.send_json(analysis(min(168.0, float(qs.get("h", ["24"])[0]))))
            return self.send_json({"error": "non trovato"}, 404)
        name = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
        path = os.path.realpath(os.path.join(WWW, name))
        if not path.startswith(os.path.realpath(WWW) + os.sep) or not os.path.isfile(path):
            self.send_error(404)
            return
        ctype = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
                 ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml",
                 ".json": "application/json", ".webmanifest": "application/manifest+json"}.get(os.path.splitext(path)[1], "application/octet-stream")
        b = open(path, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path).path
        if self.headers.get("X-Caldaia") != "1":          # protezione CSRF
            return self.send_json({"error": "richiesta non valida"}, 403)
        try:
            b = self.body()
        except Exception:
            return self.send_json({"error": "richiesta non valida"}, 400)
        if u == "/api/login":
            return self.login(b)
        if u == "/api/support/enter":
            return self.assist_enter(b)
        user = self.user()
        if not user:
            return self.send_json({"error": "login"}, 401)
        if u == "/api/logout":
            db.q("DELETE FROM sessions WHERE user=? AND exp<?", (user, time.time()))
            m = re.search(r"cs=([A-Za-z0-9_\-]+)", self.headers.get("Cookie", ""))
            if m:
                db.q("DELETE FROM sessions WHERE token=?", (hashlib.sha256(m.group(1).encode()).hexdigest(),))
            return self.send_json({"ok": True}, cookie="cs=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict")
        if u == "/api/cmd":
            return self.send_json(command(user, b))
        if u == "/api/options":
            return self.send_json(set_options(user, b))
        if u == "/api/ash":
            return self.send_json(ash_action(user, b.get("action")))
        if u == "/api/unblock":
            k = b.get("key")
            if k in logic.blocks:
                audit(user, "Sblocco riavvio", logic.blocks[k]["text"], "sbloccato", "OK")
                logic.blocks.pop(k)
                db.put("blocks", logic.blocks)
            return self.send_json({"ok": True})
        if u == "/api/testmail":
            ok, info = send_mail("email di prova", "Se leggi questo messaggio le notifiche della caldaia funzionano.", force=True)
            return self.send_json({"ok": ok, "info": info})
        if u == "/api/ionames":
            key, name = str(b.get("key", "")), str(b.get("name", "")).strip()[:60]
            if not re.fullmatch(r"[io]\d{1,2}|x\d{1,2}", key):
                return self.send_json({"ok": False, "info": "Ingresso o uscita non valido."})
            names = db.get("ioNames", {})
            old = names.get(key, "")
            if name:
                names[key] = name
            else:
                names.pop(key, None)
            db.put("ioNames", names)
            audit(user, f"Nome {key}", old, name or "(predefinito)", "OK")
            return self.send_json({"ok": True})
        if u == "/api/events/clear":
            n = db.q("SELECT count(*) FROM events WHERE t > ?", (int(db.get("eventsClearedAt", 0) or 0),), one=True)[0]
            db.put("eventsClearedAt", int(time.time()))
            audit(user, "Notifiche cancellate", n, 0, "OK")
            return self.send_json({"ok": True})
        if u == "/api/tado":
            return self.send_json(tadop.command(user, b))
        if u.startswith("/api/support/"):
            if is_tech(user):
                return self.send_json({"ok": False, "info": "Con l'accesso per l'assistenza non si possono gestire i link."}, 403)
            if u == "/api/support/create":
                return self.send_json(support_create(user, b))
            if u == "/api/support/revoke":
                return self.send_json(support_revoke(user, b))
        if u == "/api/readparams":
            return self.send_json({"ok": True, "n": logic.read_params()})
        return self.send_json({"error": "non trovato"}, 404)

    def assist_enter(self, b):
        ip = self.ip()
        fails = [t for t in login_fail.get(ip, []) if time.time() - t < 900]
        if len(fails) >= 8:
            return self.send_json({"error": "Troppi tentativi: riprova tra 15 minuti."}, 429)
        tok = str(b.get("token", ""))
        now = int(time.time())
        r = db.q("SELECT id,email,exp,revoked FROM invites WHERE token=?", (hashlib.sha256(tok.encode()).hexdigest(),), one=True) \
            if re.fullmatch(r"[A-Za-z0-9_\-]{20,100}", tok) else None
        if not r or r[3] or r[2] <= now:
            login_fail[ip] = fails + [time.time()]
            time.sleep(1)
            return self.send_json({"error": "Il link di assistenza non è valido o è scaduto. Chiedi un nuovo link."}, 403)
        name = tech_name(r[0], r[1])
        stok = secrets.token_urlsafe(32)
        db.q("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(stok.encode()).hexdigest(), name, r[2]))
        db.q("UPDATE invites SET used=used+1 WHERE id=?", (r[0],))
        audit(name, "Accesso assistenza", "", ip, "OK")
        log("accesso assistenza", r[1], ip)
        return self.send_json({"ok": True, "user": name},
                              cookie=f"cs={stok}; Path=/; Max-Age={r[2] - now}; HttpOnly; Secure; SameSite=Strict")

    def login(self, b):
        ip = self.ip()
        fails = [t for t in login_fail.get(ip, []) if time.time() - t < 900]
        if len(fails) >= 8:
            return self.send_json({"error": "Troppi tentativi: riprova tra 15 minuti."}, 429)
        name, pw = str(b.get("user", "")).strip(), str(b.get("password", ""))
        r = db.q("SELECT hash FROM users WHERE name=?", (name,), one=True)
        if not r or not check_pw(pw, r[0]):
            login_fail[ip] = fails + [time.time()]
            time.sleep(1)
            return self.send_json({"error": "Nome utente o password non corretti."}, 403)
        tok = secrets.token_urlsafe(32)
        db.q("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(tok.encode()).hexdigest(), name, int(time.time()) + 30 * 86400))
        log("login", name, ip)
        return self.send_json({"ok": True, "user": name},
                              cookie=f"cs={tok}; Path=/; Max-Age={30 * 86400}; HttpOnly; Secure; SameSite=Strict")


def state(user):
    n = dict(logic.now)
    n["online"] = bool(logic.last_sample and time.time() - logic.last_sample < OFFLINE_S)
    # «Cancella notifiche» nasconde gli avvisi fino a quel momento; restano nel database per le analisi
    since = max(int(time.time()) - 7 * 86400, int(db.get("eventsClearedAt", 0) or 0))
    ev = db.q("SELECT t,kind,sev,title,detail,tech FROM events WHERE t > ? ORDER BY t", (since,))
    au = db.q("SELECT t,user,what,old,new,result FROM audit ORDER BY id DESC LIMIT 100")
    o = opts()
    params = [{"n": int(k), "addr": f"0x{0x1C00 + int(k):04X}", "value": v, "name": PARAM_NAMES.get(int(k), ""),
               "dc15_before": PARAM_DC15.get(int(k), (None, None))[0], "dc15_after": PARAM_DC15.get(int(k), (None, None))[1],
               "lim": logic.limits.get(k)}
              for k, v in sorted(logic.params.items(), key=lambda x: int(x[0]))]
    tech = is_tech(user)
    sess_exp = None
    if tech:
        inv = re.search(r"\(#(\d+)\)$", user)
        sess_exp = db.q("SELECT exp FROM invites WHERE id=?", (int(inv.group(1)),), one=True)[0] if inv else None
    return {"user": user, "tech": tech, "techUntil": sess_exp, "support": [] if tech else support_list(),
            "assistHours": ASSIST_HOURS, "now": n, "events": [dict(zip(("t", "kind", "sev", "title", "detail", "tech"), e)) for e in ev],
            "audit": [dict(zip(("t", "user", "what", "old", "new", "result"), a)) for a in au],
            "opts": {k: ("" if tech and k == "mail" else o[k]) for k in DEFAULT_OPTS if k != "ashBase"}, "params": params,
            "ash": {"kg": logic.ash_kg(), "cap": o["ashCapKg"]}, "pelletRate": pellet_rate(), "runtime": runtime(),
            "plevelTh": {k: logic.params.get(n) for k, n in (("full", "98"), ("low", "99"), ("empty", "100"))},
            "blocks": logic.blocks, "restart": {k: logic.restart.get(k) for k in ("pending", "tries", "cause")},
            "mailReady": CFG.has_section("smtp"), "ioNames": db.get("ioNames", {}),
            "panel": [{"t": t, "addr": a, "data": d} for t, a, d in link.panel[-50:]][::-1], "counters": counters(),
            "outTest": {"outputs": [{"mask": m, **{k: o[k] for k in ("name", "max", "cold")}} for m, o in OUT_TEST.items()],
                        "coldFumi": COLD_FUMI,
                        "active": test_state()},
            "tado": tadop.public()}


def test_state():
    t = link.test_active()
    return {"mask": t["mask"], "left": max(0, int(t["until"] - time.time()))} if t else None


def history(h):
    now = int(time.time())
    if h <= 0:
        lt = time.localtime()
        since = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
    else:
        since = now - int(h * 3600)
    span = now - since
    bucket = 5 if span <= 3600 else 15 if span <= 3 * 3600 else 60 if span <= 12 * 3600 else 120 if span <= 26 * 3600 else 300 if span <= 80 * 3600 else 600
    rows = db.q(f"""SELECT (t/{bucket})*{bucket} AS b, avg(t1), avg(t2), avg(t3), avg(t5), avg(dp), avg(rpm), max(pwr), max(status), avg(plevel), avg(dpt)
                    FROM samples WHERE t >= ? GROUP BY b ORDER BY b""", (since,))
    keys = ("t", "t1", "t2", "t3", "t5", "dp", "rpm", "pwr", "status", "plevel", "dpt")
    return [{k: (round(v, 1) if isinstance(v, float) else v) for k, v in zip(keys, r)} for r in rows]


# ------------------------------------------------------------------ analisi dei dati
SCAN = list(range(0x2000, 0x2100, 8))     # 32 letture da 8 byte: tutta la zona dei valori in tempo reale


def thinner():
    """ogni ora: i campioni più vecchi di FINE_DAYS giorni restano uno ogni 30 s (lo storico lungo non serve al secondo)"""
    while True:
        try:
            old = int(time.time()) - FINE_DAYS * 86400
            n = db.q("SELECT count(*) FROM samples WHERE t < ?", (old,), one=True)[0]
            if n:
                db.q("DELETE FROM samples WHERE t < ? AND t NOT IN (SELECT min(t) FROM samples WHERE t < ? GROUP BY t / 30)", (old, old))
        except Exception as e:
            log("diradamento:", repr(e))
        time.sleep(3600)


def scanner():
    """Legge a rotazione tutti i registri 0x2000-0x20FF, una lettura ogni 10 s (giro completo ~5 minuti).
    Solo letture. I valori che cambiano finiscono nella tabella regs (vedi Link.handle)."""
    i, pruned = 0, 0
    while True:
        time.sleep(10)
        try:
            if not logic.last_sample or time.time() - logic.last_sample > 90 or link.lock.locked():
                continue
            link.read(SCAN[i % len(SCAN)])
            i += 1
            if time.time() - pruned > 6 * 3600:
                db.q("DELETE FROM regs WHERE t < ?", (int(time.time()) - 60 * 86400,))
                pruned = time.time()
        except Exception as e:
            log("scansione:", repr(e))


# nomi dei byte già capiti (indirizzo assoluto del byte)
KNOWN_BYTES = {0x2000: "obiettivo tiraggio (basso)", 0x2001: "obiettivo tiraggio (alto)", 0x2002: "contatore pellet (basso)",
               0x2003: "contatore pellet (alto)", 0x200A: "fumi (basso)", 0x200B: "fumi (alto)", 0x200E: "acqua (basso)",
               0x200F: "acqua (alto)", 0x2010: "ritorno acqua (basso)", 0x2011: "ritorno acqua (alto)", 0x2012: "stanza (basso)",
               0x2013: "stanza (alto)", 0x201C: "stato", 0x2020: "tiraggio misurato (basso)", 0x2021: "tiraggio misurato (alto)",
               0x2028: "giri ventola (basso)", 0x2029: "giri ventola (alto)", 0x202A: "potenza", 0x203A: "livello pellet cm",
               0x203C: "ingressi", 0x203E: "uscite", 0x2044: "comando accensione", 0x209A: "tempo coclea"}
# nomi presi dal codice pubblico Palazzetti (Domochip/Palazzetti, src/Palazzetti.cpp), non ancora verificati tutti qui
for _a, _n in {0x2004: "livello ventole 3/4", 0x2006: "versione pannello", 0x2008: "stato multifuoco",
               0x200C: "sonda T04 (basso)", 0x200D: "sonda T04 (alto)", 0x2014: "sensore pellet capacitivo (grezzo)",
               0x2022: "temperatura ambiente usata (basso)", 0x2024: "ventola 1 comando (basso)", 0x2025: "ventola 1 comando (alto)",
               0x2026: "ventola 2 comando (basso)", 0x2027: "ventola 2 comando (alto)", 0x2030: "sensore pellet (schede tipo 5)",
               0x2036: "ventola ambiente", 0x204C: "tipo di scheda", 0x204E: "orologio: secondi", 0x204F: "orologio: minuti",
               0x2050: "orologio: ore", 0x2051: "orologio: giorno della settimana", 0x2052: "orologio: giorno", 0x2053: "orologio: mese",
               0x2054: "orologio: anno", 0x2066: "contatore accensioni", 0x2068: "tempo in potenza (minuti)", 0x206A: "tempo in potenza (ore)",
               0x206E: "tempo di riscaldamento (minuti)", 0x2070: "tempo di riscaldamento (ore)", 0x2074: "dalla manutenzione (minuti)",
               0x2076: "dalla manutenzione (ore)", 0x207A: "errori di surriscaldamento", 0x207C: "accensioni fallite",
               0x207E: "stato cronotermostato", 0x2081: "codice secondario dell'allarme", 0x2082: "contatore sconosciuto (secondi, 0-59)",
               0x2084: "contatore sconosciuto (minuti, si azzera)", 0x2090: "velocità pompa", 0x20A2: "ventola 3"}.items():
    KNOWN_BYTES.setdefault(_a, _n + " · libreria Palazzetti")


def counters():
    """contatori interni della centralina, dall'ultima lettura a rotazione di 0x2060-0x2087 (parole basso-alto)"""
    b = {}
    for a, d in db.q("SELECT addr, data FROM regs WHERE addr BETWEEN 8288 AND 8320 GROUP BY addr HAVING t = max(t)"):
        for i, x in enumerate(bytes.fromhex(d)):
            b[a + i] = x
    w = lambda a: b[a] | b[a + 1] << 8 if a in b and a + 1 in b else None
    hm = lambda h, m: None if h is None or m is None else h * 60 + m % 100
    if w(0x2066) is None:
        return None
    return {"ignitions": w(0x2066), "powerMin": hm(w(0x206A), w(0x2068)), "heatMin": hm(w(0x2070), w(0x206E)),
            "serviceMin": hm(w(0x2076), w(0x2074)),
            "overTemp": w(0x207A), "ignFail": w(0x207C)}
IO_BITS = [(0, 0x01, "i1"), (0, 0x02, "i2"), (0, 0x04, "i3"), (0, 0x08, "i4"), (0, 0x10, "x5"),
           (2, 0x01, "o1"), (2, 0x02, "o2"), (2, 0x04, "o3"), (2, 0x08, "o4"), (2, 0x10, "o5"), (2, 0x20, "o6")]


def _bit(io, byte, mask):
    try:
        return bool(int(io.split()[byte], 16) & mask)
    except (AttributeError, IndexError, ValueError):
        return None


def _mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def _pearson(a, b):
    n = len(a)
    if n < 10:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if not va or not vb:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (va * vb) ** .5


def analysis(h):
    now = int(time.time())
    since = now - int(h * 3600)
    cols = "t,status,pwr,t3,dp,dpt,rpm,io,plevel"
    if h > 26:     # periodi lunghi: un campione ogni 20 s basta e non riempie la memoria
        S = db.q(f"SELECT {cols} FROM samples WHERE t IN (SELECT min(t) FROM samples WHERE t >= ? GROUP BY t / 20) ORDER BY t", (since,))
    else:
        S = db.q(f"SELECT {cols} FROM samples WHERE t >= ? ORDER BY t", (since,))
    run = [s for s in S if s[1] == 6 and s[3] is not None]
    gaps = sorted(b[0] - a[0] for a, b in zip(S[-300:], S[-299:]))
    step = gaps[len(gaps) // 2] if gaps else None          # secondi tra due campioni, adesso
    # la ricerca dei cali lavora su un campione ogni 20 s, come quando è stata tarata;
    # i dati fitti servono per i dettagli di ogni calo (ordine di coclea, tiraggio e ventola)
    run20, lastb = [], None
    for x in run:
        if x[0] // 20 != lastb:
            run20.append(x)
            lastb = x[0] // 20
    edges = [b[0] for a, b in zip(S, S[1:]) if b[0] - a[0] <= 5 and _bit(b[7], 2, 0x08) and not _bit(a[7], 2, 0x08)]

    # cali di fiamma: picco dei fumi seguito da un calo di almeno 30 °C entro 2 minuti e mezzo
    drops = []
    for i in range(1, len(run20) - 1):
        t0, p = run20[i][0], run20[i][3]
        if not (p >= run20[i - 1][3] and p > run20[i + 1][3]) or t0 - run20[i - 1][0] > 60:
            continue
        win = [x for x in run20[i:i + 10] if x[0] - t0 <= 150]
        low = min(x[3] for x in win)
        if p - low < 30 or (drops and t0 - drops[-1]["t"] < 180):
            continue
        before = [x for x in run if t0 - 180 <= x[0] < t0]
        around = [x for x in run if t0 - 40 <= x[0] <= t0 + 40]
        after = [x for x in run if t0 <= x[0] <= t0 + 120]
        dp_b, dp_max = _mean([x[4] for x in before]), max((x[4] for x in around if x[4] is not None), default=None)
        dpts = [x[5] for x in before[-3:] + around if x[5]]
        rpm_b, rpm_min = _mean([x[6] for x in before]), min((x[6] for x in after if x[6]), default=None)
        aug = _mean([1 if _bit(x[7], 2, 0x08) else 0 for x in before])
        feeder = any(_bit(x[7], 2, 0x20) for x in S if t0 - 600 <= x[0] <= t0)
        clean = any(x[1] == 11 or _bit(x[7], 2, 0x04) for x in S if t0 - 300 <= x[0] <= t0 + 300)
        if len(dpts) >= 2 and max(dpts) - min(dpts) >= 80:
            cause = "La centralina ha cambiato l'obiettivo di tiraggio"
        elif dp_b is not None and dp_max is not None and dp_max - dp_b >= 150:
            cause = "Il tiraggio misurato è salito di colpo, poi la centralina ha ridotto la ventola"
        elif rpm_b and rpm_min and rpm_b - rpm_min >= 300:
            cause = "La ventola è stata ridotta senza un salto del tiraggio"
        else:
            cause = "Nessuna causa visibile nei dati"
        # con dati fitti: secondi tra l'ultimo avvio della coclea e il salto del tiraggio
        lead = None
        if dp_b is not None:
            jump = next((x[0] for x in around if x[4] is not None and x[4] - dp_b >= 150), None)
            fine = [x for x in around if x[0] <= (jump or 0)]
            if jump and len(fine) >= 2 and jump - fine[-2][0] <= 5:
                prev = [e for e in edges if jump - 120 <= e <= jump]
                lead = jump - prev[-1] if prev else None
        drops.append({"t": t0, "pwr": run20[i][2], "augerLead": lead, "peak": p, "low": low, "dpBefore": round(dp_b) if dp_b else None,
                      "dpMax": dp_max, "dptBefore": dpts[0] if dpts else None, "dptAround": [min(dpts), max(dpts)] if dpts else None,
                      "rpmBefore": round(rpm_b) if rpm_b else None, "rpmMin": rpm_min,
                      "auger": round(aug * 100) if aug is not None else None, "feeder": feeder, "clean": clean,
                      "plevel": run20[i][8], "cause": cause})

    # tempo in funzione e cali per potenza
    secs = {}
    for a, b in zip(run, run[1:]):
        if b[0] - a[0] <= 60:
            secs[a[2]] = secs.get(a[2], 0) + b[0] - a[0]
    by_power = [{"pwr": pw, "hours": round(sec / 3600, 2), "drops": sum(d["pwr"] == pw for d in drops),
                 "perHour": round(sum(d["pwr"] == pw for d in drops) / (sec / 3600), 1) if sec > 600 else None,
                 "rpmMax": round(100 * _mean([1 if (x[6] or 0) >= 2797 else 0 for x in run if x[2] == pw])),
                 "t3": round(_mean([x[3] for x in run if x[2] == pw]))}
                for pw, sec in sorted(secs.items()) if pw is not None]

    # attività di ingressi e uscite
    io = []
    for byte, mask, key in IO_BITS:
        vals = [(s[0], _bit(s[7], byte, mask)) for s in S if s[7]]
        vals = [v for v in vals if v[1] is not None]
        if not vals:
            continue
        starts, runs, cur = 0, [], None
        for (ta, va), (tb, vb) in zip(vals, vals[1:]):
            if vb and not va:
                starts, cur = starts + 1, tb
            if va and not vb and cur:
                runs.append(tb - cur)
                cur = None
        runs.sort()
        io.append({"key": key, "on": round(100 * sum(v for _, v in vals) / len(vals)), "starts": starts,
                   "typical": runs[len(runs) // 2] if runs else None,
                   "last": max((t for t, v in vals if v), default=None)})

    # tutti i byte letti nella zona 0x2000-0x20FF: quali cambiano e quanto seguono i fumi
    rows = db.q("SELECT t, addr, data FROM regs WHERE t >= ? ORDER BY t", (since,))
    seq = {}
    for t, addr, data in rows:
        d = bytes.fromhex(data)
        for k, v in enumerate(d):
            seq.setdefault(addr + k, []).append((t, v))
    rt = [s[0] for s in run]
    regs = []
    for a, ev in sorted(seq.items()):
        ev.sort()
        vals = [v for _, v in ev]
        ch = [ev[k][0] for k in range(1, len(ev)) if ev[k][1] != ev[k - 1][1]]
        item = {"addr": f"0x{a:04X}", "name": KNOWN_BYTES.get(a, ""), "changes": len(ch), "min": min(vals), "max": max(vals),
                "last": vals[-1], "distinct": len(set(vals))}
        if ch and rt:
            xs, ys, j = [], [], 0          # valore del byte in vigore a ogni campione a caldaia accesa
            for s in run:
                while j + 1 < len(ev) and ev[j + 1][0] <= s[0]:
                    j += 1
                if ev[j][0] <= s[0]:
                    xs.append(ev[j][1])
                    ys.append(s[3])
            c = _pearson(xs, ys)
            item["corrT3"] = round(c, 2) if c is not None else None
            near = sum(1 for tc in ch if any(-60 <= tc - d["t"] <= 40 for d in drops))
            span = max(1, now - ev[0][0])
            base = len(ch) / span * 100 * max(1, len(drops))
            item["nearDrops"] = near
            item["dropRatio"] = round(near / base, 1) if drops and base else None
        regs.append(item)
    regs.sort(key=lambda x: (x["changes"] == 0, bool(x["name"]), -(x.get("dropRatio") or 0), -x["changes"]))
    first = db.q("SELECT min(t) FROM regs", one=True)
    return {"h": h, "samples": len(S), "step": step, "drops": drops[::-1], "byPower": by_power, "io": io, "regs": regs,
            "scanSince": first[0] if first else None}


def command(user, b):
    what, v = b.get("what"), b.get("value")
    n = logic.now
    try:
        v = int(v)
    except (TypeError, ValueError):
        return {"ok": False, "info": "Valore non valido."}
    if what == "power":
        if not 1 <= v <= 5:
            return {"ok": False, "info": "La potenza va da 1 a 5."}
        addr, label, old = 0x202A, "Potenza", n.get("pwr")
    elif what == "setp":
        if not 40 <= v <= 90:
            return {"ok": False, "info": "Temperatura fuori dai limiti."}
        addr, label, old = 0x1C33, "Temperatura acqua", n.get("setT")
    elif what == "onoff":
        if v not in (0, 1):
            return {"ok": False, "info": "Comando non valido."}
        if v == 1 and link.test_active():
            return {"ok": False, "info": "C'è un test delle uscite in corso: spegnilo prima di accendere la caldaia."}
        if v == 1 and logic.blocks:
            if not b.get("force"):
                return {"ok": False, "blocked": True, "info": " ".join(x["text"] for x in logic.blocks.values())}
        addr, label, old = 0x2044, "Accensione", "accesa" if n.get("status") not in (0, 1, None) else "spenta"
        if v == 0:
            logic.manual_off = time.time()
            db.put("manual_off", logic.manual_off)
            logic.restart.update(pending=False)
            db.put("restart", logic.restart)
        else:
            logic.restart.update(pending=False, tries=0)
            db.put("restart", logic.restart)
        wv = 2 if v == 1 else 1
        ok, info = link.write(addr, wv)
        audit(user, label, old, "accesa" if v else "spenta", "OK" if ok else info)
        return {"ok": ok, "info": "Comando ricevuto dalla caldaia." if ok else info}
    elif what == "outtest":
        return out_test(user, v, b.get("secs"))
    elif what == "param":
        p = int(b.get("n", -1))
        if not 0 <= p < 0x6A or not 0 <= v <= 255:
            return {"ok": False, "info": "Parametro non valido."}
        addr, label, old = 0x1C00 + p, f"PAR{p} {PARAM_NAMES.get(p, '')}".strip(), logic.params.get(str(p))
    else:
        return {"ok": False, "info": "Comando sconosciuto."}
    ok, info = link.write(addr, v)
    audit(user, label, old, v, "OK" if ok else info)
    if ok and 0x1C00 <= addr < 0x1C6A:
        logic.params[str(addr - 0x1C00)] = v
        db.put("params", logic.params)
    if ok and addr == 0x202A:
        logic.now["pwr"] = v
    if ok and addr == 0x1C33:
        logic.now["setT"] = v
    return {"ok": ok, "info": "Fatto: la caldaia ha confermato." if ok else f"La caldaia non ha confermato ({info})."}


def out_test(user, mask, secs):
    """test uscite: accende UNA uscita per pochi secondi, solo a caldaia spenta; lo spegnimento a tempo lo fa l'agente sul router"""
    t = link.test_active()
    if mask == 0:
        ok, info = link.out_test(0, 0)
        if ok:
            link.test = None
        audit(user, "Test uscite", OUT_TEST.get(t["mask"], {}).get("name", "") if t else "", "spento", "OK" if ok else info)
        return {"ok": ok, "info": "Uscite spente." if ok else f"La caldaia non ha confermato lo spegnimento ({info})."}
    o = OUT_TEST.get(mask)
    try:
        secs = int(secs)
    except (TypeError, ValueError):
        secs = 0
    if not o:
        return {"ok": False, "info": "Uscita non valida: se ne prova una alla volta."}
    if not 1 <= secs <= o["max"]:
        return {"ok": False, "info": f"Durata non valida (1–{o['max']} secondi)."}
    n = logic.now
    if not (logic.last_sample and time.time() - logic.last_sample < OFFLINE_S):
        return {"ok": False, "info": "La caldaia non è collegata."}
    if n.get("status") != 0:
        return {"ok": False, "info": "Il test si fa solo a caldaia spenta: aspetta che finisca lo spegnimento."}
    if o["cold"] and (n.get("t3") is None or n["t3"] >= COLD_FUMI):
        return {"ok": False, "info": f"Per {o['name'].lower()} la caldaia deve essere fredda (fumi sotto {COLD_FUMI} °C)."}
    if t and t["until"] > time.time():
        return {"ok": False, "info": f"È già in prova: {OUT_TEST.get(t['mask'], {}).get('name', '')}. Aspetta o premi «Spegni tutto»."}
    ok, info = link.out_test(mask, secs)
    if ok:
        link.test = {"mask": mask, "until": time.time() + secs, "user": user}
    audit(user, "Test uscite", "", f"{o['name']} per {secs} s", "OK" if ok else info)
    return {"ok": ok, "info": f"{o['name']} accesa per {secs} secondi." if ok else f"La caldaia non ha confermato ({info}). Le uscite sono state spente."}


def set_options(user, b):
    cur = db.get("opts", {})
    o = {**DEFAULT_OPTS, **cur}
    changes = []
    for k, v in b.items():
        if k not in DEFAULT_OPTS or k in ("ashBase", "ashCapKg"):
            continue
        if k == "tries":
            v = max(1, min(5, int(v)))
        elif k == "readMode":
            if v not in READ_MODES:
                return {"ok": False, "info": "Frequenza di lettura non valida."}
        elif k == "mail":
            if is_tech(user):
                return {"ok": False, "info": "Con l'accesso per l'assistenza non si può cambiare l'email."}
            v = str(v).strip()[:200]
            if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
                return {"ok": False, "info": "Indirizzo email non valido."}
        else:
            v = bool(v)
        if o[k] != v:
            changes.append((k, o[k], v))
        cur[k] = v
    db.put("opts", cur)
    for k, a, z in changes:
        audit(user, f"Impostazione {k}", a, z, "OK")
    if any(k == "readMode" for k, _, _ in changes):
        link.restart_agent()
    return {"ok": True}


def ash_action(user, action):
    cur = db.get("opts", {})
    kg = logic.ash_kg()
    if action == "empty":
        cur["ashBase"] = logic.now.get("pellet", cur.get("ashBase"))
        logic.blocks.pop("ash", None)
        db.put("blocks", logic.blocks)
        db.put("ash_warned", False)
        audit(user, "Cassetto cenere svuotato", f"{kg} kg", "0 kg", "OK")
    elif action == "full" and kg:
        cur["ashCapKg"] = max(1, kg)
        audit(user, "Capienza cassetto cenere", cur.get("ashCapKg"), f"{kg} kg", "OK")
    else:
        return {"ok": False}
    db.put("opts", cur)
    return {"ok": True}


def cli():
    cmd = sys.argv[1]
    if cmd == "adduser":
        name = sys.argv[2]
        pw = getpass.getpass(f"Password per {name}: ")
        if len(pw) < 8 or pw != getpass.getpass("Ripeti: "):
            sys.exit("Password troppo corta (minimo 8) o diversa.")
        db.q("INSERT OR REPLACE INTO users VALUES(?,?)", (name, hash_pw(pw)))
        db.q("DELETE FROM sessions WHERE user=?", (name,))
        print("Utente", name, "salvato.")
    elif cmd == "deluser":
        db.q("DELETE FROM users WHERE name=?", (sys.argv[2],))
        db.q("DELETE FROM sessions WHERE user=?", (sys.argv[2],))
        print("Utente rimosso.")
    elif cmd == "users":
        print("\n".join(r[0] for r in db.q("SELECT name FROM users")) or "(nessun utente)")
    elif cmd == "tado-accedi":            # da eseguire come utente caldaia: sudo -u caldaia python3 app.py tado-accedi
        f = tadop.api.start_login()
        print(f"Apri {f['link']} e conferma con il tuo account tado° (codice {f['codice']}). In attesa...", flush=True)
        tadop.api.wait_login(f)
        print("Accesso tado° riuscito: il servizio inizia a leggere entro 5 minuti.")


def main():
    if len(sys.argv) > 1:
        return cli()
    threading.Thread(target=link.run, daemon=True).start()
    threading.Thread(target=logic.watchdog, daemon=True).start()
    threading.Thread(target=scanner, daemon=True).start()
    threading.Thread(target=thinner, daemon=True).start()
    threading.Thread(target=tadop.run, daemon=True).start()

    def first_params():
        time.sleep(60)
        if not logic.params or len(logic.params) < 50:
            log("letti", logic.read_params(), "parametri")
    threading.Thread(target=first_params, daemon=True).start()
    srv = http.server.ThreadingHTTPServer(LISTEN, H)
    srv.daemon_threads = True
    log("in ascolto su", LISTEN)
    srv.serve_forever()


if __name__ == "__main__":
    main()
