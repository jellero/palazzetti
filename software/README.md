# Software di monitoraggio e comando

Interfaccia web per vedere e comandare la caldaia: stato, storico, avvisi in parole semplici, accensione e spegnimento, potenza, temperatura dell'acqua, parametri tecnici, riavvio automatico e notifiche email.

```
caldaia (Fumis ALPHA, bus 38400 8N1)
   │  adattatore USB-TTL
router GL.iNet (OpenWrt) ── router/fumis_agent.lua
   │  ssh dentro un tunnel WireGuard
server ── server/app.py (systemd, SQLite, 127.0.0.1:8100)
   │  Apache, proxy HTTPS
browser ── server/www/
```

Il collegamento fisico (adattatore USB-TTL, sdoppiatore RJ45, pannello sempre collegato) è descritto in [docs/collegamento-hardware.md](../docs/collegamento-hardware.md).

## Cartelle

| Cartella | Contenuto |
| --- | --- |
| `router/fumis_agent.lua` | Agente sul router: legge i registri ogni ~20 s e scrive solo i valori ammessi, rileggendoli per conferma |
| `router/fumis_read.lua` | Lettura manuale di registri (solo lettura): `lua fumis_read.lua 201C 202A` |
| `router/fumis_power.lua` | Imposta la potenza 1..5 dalla riga di comando |
| `router/fumis_ponte.lua` | Ponte verso il bus per un programma di servizio sul PC (LabTools); si usa solo con il servizio caldaia fermo |
| `server/app.py` | Servizio: collegamento con l'agente, storico, eventi, email, riavvio automatico, login, API, pagine |
| `server/www/` | Interfaccia web (HTML/JS senza dipendenze) e catalogo allarmi in parole semplici |
| `server/caldaia.service` | Unità systemd |
| `server/set_mail_password.py` | Salva la password SMTP senza mostrarla |
| `strumenti/` | Monitor passivo del bus e sorveglianza da PC, usati durante l'analisi |
| `strumenti/ponte_com.py` | Collega una COM virtuale (com0com) al bus attraverso server e router, per usare LabTools a distanza, e registra tutto il traffico |

Solo libreria standard: Python 3.10+ sul server, Lua 5.1 e `coreutils-stty` sul router.

## Scritture ammesse dall'agente

L'agente rifiuta qualunque altra scrittura.

| Registro | Valori | Significato |
| --- | --- | --- |
| `0x202A` | 1..5 | Potenza |
| `0x2044` | 2 = accendi, 1 = spegni | La centralina esegue e riporta il registro a 0 |
| `0x1C00`+n (PAR0..PAR105) | dentro `LIMMIN` (`0x80A2`+n) e `LIMMAX` (`0x810C`+n) | Limiti letti dalla centralina subito prima della scrittura |

## Installazione (riassunto)

1. Router: copiare `fumis_agent.lua` in `/root/` e autorizzare la chiave RSA del server in `/etc/dropbear/authorized_keys`. Dropbear 2019 non accetta chiavi ed25519.
2. Server: utente di sistema `caldaia`, file in `/opt/caldaia`, dati in `/var/lib/caldaia`, configurazione in `/etc/caldaia/caldaia.ini`:

   ```ini
   [web]
   port = 8100

   [router]
   host = 10.77.0.2
   key = /opt/caldaia/.ssh/router_rsa
   poll = 20

   [smtp]
   host = smtp.esempio.it
   port = 465
   user = utente@esempio.it
   from = Caldaia <utente@esempio.it>
   password =
   ```
3. `systemctl enable --now caldaia`. Apache: `ProxyPass / http://127.0.0.1:8100/`.
4. Utenti: `sudo -u caldaia python3 /opt/caldaia/app.py adduser NOME` (oppure `deluser`, `users`).

## Riavvio automatico

È spento di default. Si attiva da Impostazioni e non riaccende mai la caldaia se:

- il cassetto cenere risulta pieno (capienza tarata con «È pieno adesso»);
- la fiamma si è spenta mentre la coclea caricava (fumi calati di almeno 50 °C in stato 6): il braciere è pieno di pellet;
- c'è un allarme della centralina (stato > 200);
- sono finiti i tentativi.

Il caso «dopo una mancanza di corrente» si riconosce da un'interruzione dei dati seguita da caldaia spenta. Il caso «spenta senza motivo» resta inattivo finché non è identificato il bit del termostato in `0x203C`.

## Limiti noti

- I significati dei codici di allarme vengono da documentazione Palazzetti/ConnectionBox e non sono ancora stati verificati su questa caldaia: nel catalogo sono marcati «da verificare».
- L'unità del contatore pellet (`0x2002`) è stimata in kg dal consumo osservato.
