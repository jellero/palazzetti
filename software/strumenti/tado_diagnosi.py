#!/usr/bin/env python3
"""Diagnosi tado° V3/V3+ (Internet Bridge + Termostato Intelligente), in sola lettura.

Uso:
  python tado_diagnosi.py accedi                          # login con codice dispositivo (lo conferma l'utente)
  python tado_diagnosi.py raccogli --termostato RU... --bridge IB...   [--authkey XXXX]
  python tado_diagnosi.py report   --termostato RU... --bridge IB...   # rifà il report dall'ultima raccolta, 0 richieste

Token, risposte JSON e report vanno nella cartella dati (--dati, predefinita ../../../tado-dati accanto al repo,
oppure variabile TADO_DATI): contengono dati personali e numeri di serie, quindi MAI dentro il repo.
I numeri di serie si passano come argomenti e non sono scritti nel codice.
Solo GET su endpoint usati dalla libreria PyTado (github.com/wmalgadey/PyTado): nessuna scrittura.
"""
import argparse, datetime, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import tado  # noqa: E402

for _s in (sys.stdout, sys.stderr):      # console Windows: niente errori sui caratteri accentati
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DEFAULT_DATI = os.environ.get("TADO_DATI", os.path.join(os.path.dirname(REPO), "tado-dati"))


def out(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ raccolta
def raccogli(t, dati, args):
    run = os.path.join(dati, "raccolte", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    os.makedirs(run, exist_ok=True)

    def get(name, path):
        try:
            d = t.get(path)
            ok = True
        except tado.QuotaExceeded:
            raise
        except tado.TadoError as e:
            d, ok = {"_errore": str(e)}, False
        json.dump(d, open(os.path.join(run, name + ".json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        out(f"  {'ok ' if ok else 'ERR'} {name:<34} (richieste oggi: {t.used_today()}/{t.max_per_day})")
        return d if ok else None

    me = get("me", "me")
    if not me or not me.get("homes"):
        out("Nessuna casa trovata nell'account.")
        return run
    for h in me["homes"]:
        hid = h["id"]
        p = f"homes/{hid}"
        get(f"casa_{hid}", p)
        get(f"casa_{hid}_devices", p + "/devices")
        get(f"casa_{hid}_deviceList", p + "/deviceList")
        zones = get(f"casa_{hid}_zones", p + "/zones") or []
        get(f"casa_{hid}_zoneStates", p + "/zoneStates")
        get(f"casa_{hid}_state", p + "/state")
        for z in zones:
            if z.get("type") == "HEATING":
                tt = get(f"casa_{hid}_zona_{z['id']}_activeTimetable", f"{p}/zones/{z['id']}/schedule/activeTimetable")
                if tt and "id" in tt:
                    get(f"casa_{hid}_zona_{z['id']}_blocks", f"{p}/zones/{z['id']}/schedule/timetables/{tt['id']}/blocks")
    if args.termostato:
        get("termostato_temperatureOffset", f"devices/{args.termostato}/temperatureOffset")
    if args.authkey and args.bridge:   # authKey stampato sul Bridge: stato del cablaggio caldaia visto dal Bridge
        get("bridge_boilerWiringInstallationState",
            f"homeByBridge/{args.bridge}/boilerWiringInstallationState?authKey={args.authkey}")
    json.dump({"ratelimit": t.rate, "richieste_oggi": t.used_today()},
              open(os.path.join(run, "_limite.json"), "w", encoding="utf-8"), indent=2)
    return run


# ------------------------------------------------------------------ analisi
def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def _load(run):
    d = {}
    for f in sorted(os.listdir(run)):
        if f.endswith(".json"):
            d[f[:-5]] = json.load(open(os.path.join(run, f), encoding="utf-8"))
    return d


def _devices(data):
    """Tutti i dispositivi trovati in devices/deviceList/zones, uniti per numero di serie."""
    found = {}
    for name, obj in data.items():
        for o in _walk(obj):
            sn = o.get("serialNo")
            if isinstance(sn, str) and "deviceType" in o:
                found.setdefault(sn, {}).update({k: v for k, v in o.items() if v is not None})
                found[sn].setdefault("_fonti", set()).add(name)
    # zona in cui compare ogni dispositivo
    for name, zones in data.items():
        if name.endswith("_zones") and isinstance(zones, list):
            for z in zones:
                for dv in z.get("devices", []):
                    if dv.get("serialNo") in found:
                        found[dv["serialNo"]]["_zona"] = f"{z.get('name')} (id {z.get('id')}, {z.get('type')})"
    return found


def _match(found, sn):
    if not sn:
        return None
    s = sn.upper()
    for k, v in found.items():
        if k.upper() == s or str(v.get("shortSerialNo", "")).upper() == s:
            return v
    return None


def _age(ts):
    try:
        t = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None, "sconosciuto"
    d = datetime.datetime.now(datetime.timezone.utc) - t
    h = d.total_seconds() / 3600
    txt = f"{int(d.total_seconds() // 60)} min fa" if h < 1 else f"{h:.1f} ore fa" if h < 48 else f"{h / 24:.0f} giorni fa"
    return h, f"{t.astimezone().strftime('%d/%m/%Y %H:%M')} ({txt})"


def _dev_lines(label, dv):
    if not dv:
        return [f"- **{label}**: NON presente nell'account tado°."]
    cs = dv.get("connectionState") or {}
    _, when = _age(cs.get("timestamp"))
    L = [f"- **{label}** `{dv.get('deviceType')}`",
         f"  - collegato: **{'sì' if cs.get('value') else 'no'}** — ultimo cambio di stato: {when}",
         f"  - firmware: {dv.get('currentFwVersion', '—')}"]
    if "batteryState" in dv:
        L.append(f"  - batterie: {dv['batteryState']}")
    if "inPairingMode" in dv:
        L.append(f"  - modalità abbinamento attiva: {'sì' if dv['inPairingMode'] else 'no'}")
    if dv.get("mountingState"):
        L.append(f"  - montaggio: {dv['mountingState'].get('value')}")
    if dv.get("duties"):
        L.append(f"  - ruoli: {', '.join(dv['duties'])}")
    caps = (dv.get("characteristics") or {}).get("capabilities")
    if caps:
        L.append(f"  - funzioni: {', '.join(caps)}")
    if dv.get("_zona"):
        L.append(f"  - stanza/zona: {dv['_zona']}")
    return L


def diagnosi(bridge, term, others):
    """Restituisce (titolo, spiegazione, passi, serve_hardware)."""
    pairing_url = "https://support.tado.com/en/articles/3387242"
    if not bridge:
        return ("Il Bridge non risulta nella casa tado°",
                "Senza Bridge registrato e collegato il termostato non ha a chi abbinarsi: l'E0 è atteso.",
                ["Nell'app tado°: Impostazioni → Stanze e dispositivi → Aggiungi dispositivo, registra l'Internet Bridge "
                 "con numero di serie e codice di autorizzazione stampati sotto.",
                 "Poi ripeti l'abbinamento del termostato."], False)
    bcs = (bridge.get("connectionState") or {}).get("value")
    if not bcs:
        return ("Il Bridge è registrato ma NON è collegato a tado°",
                "Il problema è a monte del termostato: il Bridge non parla con i server (rete, alimentazione o "
                "blocco del router). Finché il Bridge è offline l'abbinamento non può riuscire.",
                ["Controlla i LED del Bridge (alimentazione, router, internet/cloud) e il cavo di rete.",
                 "Riavvia il Bridge: tieni premuto il tasto di abbinamento ~10 s finché si spengono i LED.",
                 "Nel router: nessun filtro verso app.tado.com; eventualmente IP riservato per il Bridge.",
                 "Quando il Bridge torna in linea, rifai la raccolta."], False)
    if not term:
        return ("Bridge in linea, ma il termostato NON è registrato nella casa",
                "Il Bridge accetta solo dispositivi della propria casa: se il termostato non è stato aggiunto "
                "all'account, la ricerca del Bridge fallisce e compare E0. È un problema di configurazione, non di hardware.",
                ["Nell'app: Impostazioni → Stanze e dispositivi → Aggiungi dispositivo → Termostato Intelligente, "
                 "con numero di serie e codice di autorizzazione del termostato.",
                 "Attiva la modalità abbinamento del Bridge dall'app (dura fino a 12 ore).",
                 "Sul termostato, a 3–8 m dal Bridge: tasto premuto 3 s; due anelli uniti = abbinato."], False)
    tcs = term.get("connectionState") or {}
    hours, _ = _age(tcs.get("timestamp"))
    if tcs.get("value"):
        return ("Per tado° il termostato è collegato",
                "I server vedono il termostato in linea: se il display mostra ancora E0 è un'indicazione rimasta "
                "dal tentativo precedente.",
                ["Riavvia il termostato: tasto in basso a destra premuto ~10 s finché il display si spegne.",
                 "Se dopo il riavvio riappare E0, rifai la raccolta per vedere se lo stato cambia."], False)
    steps = []
    if str(term.get("batteryState", "")).upper() == "LOW":
        steps.append("Batterie del termostato scariche: sostituiscile per prime (con batterie scariche la radio "
                     "può non completare l'abbinamento).")
    if not bridge.get("inPairingMode"):
        steps.append("Il Bridge adesso NON è in modalità abbinamento: attivala dall'app (Impostazioni → Stanze e "
                     "dispositivi → Internet Bridge → Attiva abbinamento). È una scrittura: la fai tu dall'app.")
    steps += [f"Azzera l'abbinamento del termostato ({pairing_url}): tasto 3 s → rilascia → tasto 3 s (chiave e "
              "cacciavite) → frecce fino al simbolo degli anelli con la freccia → conferma.",
              "Tieni il termostato a 3–8 m dal Bridge, lontano da metallo e dal router Wi-Fi, durante l'abbinamento.",
              "Se dopo 2–3 tentativi corretti resta E0 con Bridge in linea e in abbinamento, è quasi certamente un "
              "guasto radio di uno dei due: prova ad abbinare al Bridge un altro dispositivo tado° (se ne hai) per "
              "capire quale; poi assistenza tado° (garanzia)."]
    never = tcs.get("timestamp") is None
    return ("Termostato registrato ma non collegato al Bridge",
            ("Il termostato non si è mai collegato" if never else
             f"Il termostato ha perso il collegamento ({_age(tcs.get('timestamp'))[1]})") +
            ". Bridge in linea: il problema è nel collegamento radio Bridge↔termostato, che di solito si risolve "
            "rifacendo l'abbinamento nell'ordine giusto.", steps, False)


def report(run, serial_t, serial_b):
    data = _load(run)
    found = _devices(data)
    bridge = _match(found, serial_b) or next((v for v in found.values() if str(v.get("deviceType", "")).startswith("IB")), None)
    term = _match(found, serial_t) or next((v for v in found.values() if str(v.get("deviceType", "")).startswith("RU")), None)
    others = [v for v in found.values() if v is not bridge and v is not term]
    title, why, steps, _ = diagnosi(bridge, term, others)
    lim = data.get("_limite", {})
    errs = [k for k, v in data.items() if isinstance(v, dict) and "_errore" in v]
    L = [f"# Diagnosi tado° — {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}", "",
         f"Raccolta: `{os.path.basename(run)}` — richieste API usate oggi: {lim.get('richieste_oggi', '?')}"
         + (f", rimaste secondo tado°: {lim['ratelimit'].get('rimaste')}/{lim['ratelimit'].get('quota')}"
            if lim.get("ratelimit") else ""), "",
         "## Esito", "", f"**{title}**", "", why, "", "## Cosa fare, in ordine", ""]
    L += [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    L += ["", "## Dispositivi", ""]
    L += _dev_lines("Internet Bridge", bridge) + _dev_lines("Termostato Intelligente", term)
    for o in others:
        L += _dev_lines("Altro dispositivo", o)
    zs = next((v for k, v in data.items() if k.endswith("_zoneStates")), None)
    if isinstance(zs, dict):
        L += ["", "## Stanze", ""]
        for zid, s in (zs.get("zoneStates") or {}).items():
            sd = s.get("sensorDataPoints") or {}
            temp = (sd.get("insideTemperature") or {}).get("celsius")
            hum = (sd.get("humidity") or {}).get("percentage")
            L.append(f"- zona {zid}: temperatura {temp if temp is not None else '—'} °C, umidità "
                     f"{hum if hum is not None else '—'} %, collegamento {((s.get('link') or {}).get('state'))}")
    if errs:
        L += ["", "## Richieste non riuscite", ""] + [f"- {e}: {data[e]['_errore']}" for e in errs]
    L += ["", "## Limiti di questa diagnosi", "",
          "- L'API pubblica di tado° (V3/V3+) non offre dati radio (segnale, tentativi di abbinamento, log del "
          "Bridge): lo stato disponibile è solo collegato sì/no con l'ora dell'ultimo cambio, firmware, batterie e "
          "modalità abbinamento del Bridge. Non ci sono endpoint documentati per la diagnostica radio.",
          "- Nessuna scrittura è stata fatta: l'attivazione dell'abbinamento si fa dall'app tado°.",
          "- Fonti: PyTado (github.com/wmalgadey/PyTado, ex home-assistant-libs/python-tado); supporto tado° "
          "articoli 3405530 (E0), 3387235, 3387242, 3387243, 3453117, 8565472 (accesso API), 12165739 (limite 100/giorno)."]
    path = os.path.join(run, "report.md")
    open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")
    return path, "\n".join(L)


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("azione", choices=["accedi", "raccogli", "report"])
    ap.add_argument("--termostato", help="numero di serie del termostato (RU...)")
    ap.add_argument("--bridge", help="numero di serie dell'Internet Bridge (IB...)")
    ap.add_argument("--authkey", help="codice di autorizzazione del Bridge (facoltativo, per il cablaggio caldaia)")
    ap.add_argument("--dati", default=DEFAULT_DATI, help="cartella fuori dal repo per token e risposte")
    ap.add_argument("--max", type=int, default=90, help="tetto di richieste API al giorno (tado° gratuito: 100)")
    args = ap.parse_args()
    dati = os.path.abspath(args.dati)
    if os.path.commonpath([dati, REPO]) == REPO:
        sys.exit("La cartella dati non può stare dentro il repo (è pubblico).")
    t = tado.Tado(dati, max_per_day=args.max, log=out)

    if args.azione == "accedi":
        f = t.start_login()
        out(f"\nApri questo link e conferma l'accesso con il tuo account tado°:\n  {f['link']}\n"
            f"Codice: {f['codice']}\n(in attesa, scade tra {int(f['scade'] - __import__('time').time()) // 60} min)")
        t.wait_login(f)
        out("Accesso riuscito: token salvato in", os.path.join(dati, "token.json"))
        return
    if args.azione == "raccogli":
        out(f"Raccolta (richieste già usate oggi: {t.used_today()}/{args.max})")
        try:
            run = raccogli(t, dati, args)
        except tado.NeedLogin as e:
            sys.exit(f"{e}\nEsegui prima: python tado_diagnosi.py accedi")
        except tado.QuotaExceeded as e:
            sys.exit(str(e))
    else:
        base = os.path.join(dati, "raccolte")
        runs = sorted(os.listdir(base)) if os.path.isdir(base) else []
        if not runs:
            sys.exit("Nessuna raccolta: esegui prima 'raccogli'.")
        run = os.path.join(base, runs[-1])
    path, text = report(run, args.termostato, args.bridge)
    out("\n" + text + f"\nReport salvato in {path}")


if __name__ == "__main__":
    main()
