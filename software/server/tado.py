"""Client tado° (V3/V3+) in sola lettura, solo libreria standard.

- accesso con OAuth 2.0 Device Code Flow (come la libreria PyTado, client_id pubblico di tado°)
- il token di aggiornamento è monouso: a ogni rinnovo tado° ne dà uno nuovo, che viene salvato subito
- conta le richieste all'API del giorno e si ferma prima del limite (account gratuito: 100 al giorno)
- letture (GET) e, solo su comando esplicito, le tre scritture della zona usate da PyTado:
  impostazione manuale (PUT .../overlay), spento (PUT .../overlay con potenza OFF), torna al programma (DELETE .../overlay)

Il token non finisce mai nei log né nelle eccezioni.
"""
import json, os, threading, time, urllib.error, urllib.parse, urllib.request

API = "https://my.tado.com/api/v2/"
DEVICE_AUTHORIZE = "https://login.tado.com/oauth2/device_authorize"
TOKEN = "https://login.tado.com/oauth2/token"
CLIENT_ID = "1bb50063-6b0c-4d11-bd99-387f4a91cc46"
SCOPE = "offline_access"
HEADERS = {"Referer": "https://app.tado.com/", "User-Agent": "caldaia-tado/1.0"}


class TadoError(Exception):
    pass


class QuotaExceeded(TadoError):
    pass


class NeedLogin(TadoError):
    pass


def _post_form(url, data, timeout=20):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={**HEADERS, "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def _write_private(path, obj):
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


class Tado:
    """state_dir contiene token.json (segreto) e contatore.json (richieste del giorno)."""

    def __init__(self, state_dir, max_per_day=90, log=print):
        self.dir = state_dir
        os.makedirs(state_dir, exist_ok=True)
        self.token_path = os.path.join(state_dir, "token.json")
        self.count_path = os.path.join(state_dir, "contatore.json")
        self.max_per_day = max_per_day
        self.log = log
        self._access = None
        self._access_exp = 0
        self.rate = {}          # ultimo RateLimit comunicato da tado°
        self.lock = threading.RLock()   # il token di aggiornamento è monouso: un rinnovo alla volta

    # ---------------------------------------------------------------- contatore
    def _counter(self):
        today = time.strftime("%Y-%m-%d")
        try:
            c = json.load(open(self.count_path, encoding="utf-8"))
        except (OSError, ValueError):
            c = {}
        if c.get("giorno") != today:
            c = {"giorno": today, "api": 0, "login": 0}
        return c

    def used_today(self):
        return self._counter()["api"]

    def _count(self, kind):
        c = self._counter()
        c[kind] = c.get(kind, 0) + 1
        _write_private(self.count_path, c)
        return c

    # ---------------------------------------------------------------- token
    def has_token(self):
        return os.path.exists(self.token_path)

    def _save_refresh(self, data):
        _write_private(self.token_path, {"refresh_token": data["refresh_token"], "salvato": int(time.time())})
        self._access = data["access_token"]
        self._access_exp = time.time() + float(data.get("expires_in", 600)) - 30

    def start_login(self):
        """Avvia il Device Code Flow. Restituisce il link da aprire, il codice e i dati per attendere."""
        self._count("login")
        st, d = _post_form(DEVICE_AUTHORIZE, {"client_id": CLIENT_ID, "scope": SCOPE})
        if st != 200 or "device_code" not in d:
            raise TadoError(f"avvio accesso rifiutato (HTTP {st})")
        link = d["verification_uri"] + "?" + urllib.parse.urlencode({"user_code": d["user_code"]})
        return {"link": d.get("verification_uri_complete") or link, "codice": d["user_code"],
                "device_code": d["device_code"], "interval": int(d.get("interval", 5)),
                "scade": time.time() + int(d.get("expires_in", 300))}

    def wait_login(self, flow):
        """Attende che l'utente confermi nel browser; salva il token di aggiornamento."""
        interval = flow["interval"]
        while time.time() < flow["scade"]:
            time.sleep(interval)
            self._count("login")
            st, d = _post_form(TOKEN, {"client_id": CLIENT_ID, "device_code": flow["device_code"],
                                       "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
            if st == 200:
                self._save_refresh(d)
                return True
            err = d.get("error")
            if err == "authorization_pending":
                continue
            if err == "slow_down":
                interval += 5
                continue
            raise TadoError(f"accesso non riuscito: {err or 'HTTP %d' % st}")
        raise TadoError("codice scaduto: l'accesso non è stato confermato in tempo")

    def _refresh(self):
        try:
            rt = json.load(open(self.token_path, encoding="utf-8"))["refresh_token"]
        except (OSError, ValueError, KeyError):
            raise NeedLogin("manca il token: serve l'accesso con codice dispositivo")
        self._count("login")
        st, d = _post_form(TOKEN, {"client_id": CLIENT_ID, "grant_type": "refresh_token",
                                   "scope": SCOPE, "refresh_token": rt})
        if st == 200 and "access_token" in d:
            self._save_refresh(d)
            return
        if st in (400, 401):
            raise NeedLogin(f"token rifiutato da tado° ({d.get('error', st)}): rifare l'accesso")
        raise TadoError(f"rinnovo token non riuscito per ora (HTTP {st})")

    # ---------------------------------------------------------------- API
    def get(self, path):
        """GET su my.tado.com/api/v2/<path>. Conta la richiesta e rispetta il limite."""
        return self._call("GET", path)

    # ------------------------------------------------------------ scritture (solo zona, come PyTado)
    def set_overlay(self, home, zone, celsius=None, termination="NEXT_TIME_BLOCK", minutes=None):
        """Impostazione manuale della zona di riscaldamento.
        celsius=None: spento (potenza OFF). termination: NEXT_TIME_BLOCK (fino al prossimo cambio del programma),
        TIMER (per `minutes` minuti), MANUAL (finché non si torna al programma)."""
        if termination not in ("NEXT_TIME_BLOCK", "TIMER", "MANUAL"):
            raise ValueError("terminazione non valida")
        setting = {"type": "HEATING", "power": "OFF" if celsius is None else "ON"}
        if celsius is not None:
            setting["temperature"] = {"celsius": float(celsius)}
        term = {"typeSkillBasedApp": termination}
        if termination == "TIMER":
            term["durationInSeconds"] = int(minutes) * 60
        return self._call("PUT", f"homes/{int(home)}/zones/{int(zone)}/overlay", {"setting": setting, "termination": term})

    def resume_schedule(self, home, zone):
        """Cancella l'impostazione manuale: la zona torna al programma orario."""
        return self._call("DELETE", f"homes/{int(home)}/zones/{int(zone)}/overlay")

    def _call(self, method, path, body=None):
        with self.lock:
            if self.used_today() >= self.max_per_day:
                raise QuotaExceeded(f"raggiunto il tetto di {self.max_per_day} richieste oggi: mi fermo")
            if not self._access or time.time() > self._access_exp:
                self._refresh()
            self._count("api")
            h = {**HEADERS, "Authorization": "Bearer " + self._access}
            data = None
            if body is not None:
                data = json.dumps(body).encode()
                h["Content-Type"] = "application/json;charset=UTF-8"
            req = urllib.request.Request(API + path.lstrip("/"), data=data, method=method, headers=h)
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    self._rate(r.headers)
                    raw = r.read()
                    return json.loads(raw) if raw else {"ok": True}
            except urllib.error.HTTPError as e:
                self._rate(e.headers)
                if e.code == 429:
                    raise QuotaExceeded("tado° risponde 429: limite giornaliero raggiunto")
                if e.code == 401:
                    self._access = None
                raise TadoError(f"{method} {path.split('?')[0]}: HTTP {e.code}")

    def _rate(self, headers):
        # RateLimit-Policy: "perday";q=100;w=86400   RateLimit: "perday";r=42;t=1301
        pol, lim = headers.get("RateLimit-Policy"), headers.get("RateLimit")
        if pol and lim:
            p = dict(x.split("=", 1) for x in pol.split(";")[1:] if "=" in x)
            q = dict(x.split("=", 1) for x in lim.split(";")[1:] if "=" in x)
            self.rate = {"quota": p.get("q"), "rimaste": q.get("r"), "azzeramento_s": q.get("t")}
