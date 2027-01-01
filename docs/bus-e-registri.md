# Bus seriale e registri osservati

Osservazioni del 31 dicembre 2026 sulla caldaia in esame. Gli adattatori sono un USB-TTL CH343 su un router GL.iNet. Le letture sono state fatte sul bus del pannello.

## Bus

- 38400 baud, 8N1.
- Frame di 11 byte: `[tipo][8 byte dati][marcatore][checksum]`. Il marcatore cambia con la fase della centralina: `0x80` in funzione, `0x40` spenta (stato 0), `0x90` negli ultimi minuti dello spegnimento e all'inizio di una nuova accensione, `0xC0` a fine spegnimento (visti il 31/12/2026 e l'1/1/2027). Con un marcatore sconosciuto l'agente perdeva tutte le trame; ora accetta qualsiasi marcatore con i 4 bit bassi a zero e segnala quelli mai visti. Le richieste con marcatore `0x80` ricevono risposta anche a caldaia spenta. Il checksum è la somma dei primi 10 byte modulo 256.
- Tipi di frame:
  - `0x00`: poll della centralina.
  - `0x01`: scrittura.
  - `0x02`: lettura o risposta.
  - `0x04`: display a 7 segmenti. I segmenti arrivano ruotati di 180° (a↔d, b↔e, c↔f): senza rotazione 6 e 9 si scambiano e «4» sembra «h». Esempio: «59°4 128°» = acqua 59°, potenza 4, fumi 128°.
- Per leggere un registro si aspetta un poll `0x00` valido e si invia `02 lo hi 00…`. La risposta `02` porta 8 byte a partire dall'indirizzo, come nella libreria Domochip/Palazzetti.
- Per scrivere si invia `01 lo hi valore 00…` dopo un poll, poi si rilegge il registro.

## Registri

| Indirizzo | Contenuto | Note |
| --- | --- | --- |
| `0x2000` | word: obiettivo deltaP; word `0x2002`: contatore pellet | Obiettivo osservato tra 820 e 1180. Contatore: +5 unità in circa 2 h 13 min a P5 (stimato in kg) |
| `0x200A` | T3 fumi (°C), T1 acqua ×10, T2 ×10 | Byte 0–1 T3, 4–5 T1, 6–7 T2 |
| `0x2012` | T5 stanza ×10 | |
| `0x201C` | stato (word), deltaP in `0x2020` | 6 accesa, 11 pulizia braciere, >200 allarme |
| `0x2026` | giri ventola fumi in `0x2028`, potenza in `0x202A` | |
| `0x202A` | potenza 1..5 | Scrivibile |
| `0x203C` | byte 0 = ingressi digitali, byte 2 = uscite digitali (un bit ciascuno) | Valori visti: `13/03 00 12/1a 00…`. Il bit `0x10` del byte 0 e il bit `0x08` del byte 2 cambiano ogni ~20–60 s a caldaia accesa (probabilmente uscite). Byte 2, uscite: `0x02` ventola fumi, `0x08` coclea (si accende e spegne col ciclo di carico, ferma durante lo spegnimento), `0x10` pompa; a caldaia spenta il byte 2 vale `00`. Ordine ipotizzato o01..o06 = bit `0x01`..`0x20`, come nella tabella I/O Fumis. Byte 0, ingressi: `0x02` attivo a caldaia in funzione e spento a caldaia ferma (pressostato/sicurezza, i02). Bit `0x04` del byte 0 = termostato: 1 = non chiede calore (passato da 0 a 1 allo spegnimento da termostato del 31/12/2026, sempre 0 a caldaia accesa; da confermare alla riaccensione) |
| `0x2040` | comando del test uscite (byte, maschera di bit) | Verificato il 01/01/2027 con LabTools a caldaia spenta e fredda: `0x01` resistenza, `0x02` ventola fumi, `0x04` ventola aria, `0x08` coclea, `0x10` pompa, `0x00` tutto spento. La centralina conferma alla rilettura. Le uscite restano accese finché non si scrive `0x00` |
| `0x2042` | livello d'uscita del test uscite (byte) | LabTools lo scrive prima di ogni comando in `0x2040`; valore predefinito 150 (`0x96`) |
| `0x2044` | comando accensione/spegnimento | 2 = accendi, 1 = spegni, poi torna a 0 |
| `0x2081` | codice di allarme dettagliato (FSTATUS) | Da leggere quando lo stato è > 200 |
| `0x209A` | tempo coclea ÷10 (s) | Visto tra 1,0 e 2,8 s |
| `0x1C00`+n | PARn | PAR51 = setpoint acqua (80) |
| `0x80A2`+n / `0x810C`+n | limiti minimo / massimo di PARn | |

## Stati (convenzione ConnectionBox, non tutti verificati)

| Codice | Stato |
| --- | --- |
| 0 | spenta |
| 1 | timer |
| 2 | prova fuoco |
| 3 | preriscaldo |
| 4 | carico pellet |
| 5 | controllo fiamma |
| 6 | accesa |
| 9 | raffreddamento acqua |
| 10 | spegnimento |
| 11 | pulizia braciere |
| 12 | raffreddamento |
| 241 | canna fumaria |
| 243 | griglia o braciere |
| 244 | sonda NTC2 |
| 245 | sonda NTC3 |
| 247 | sportello |
| 248 | pressione/aria |
| 249 | sonda NTC1 |
| 250 | termocoppia fumi |
| 252 | fumi troppo caldi |
| 253 | pellet esaurito |

## Ingressi e uscite (tabella Fumis di riferimento)

Da una tabella Fumis di un'altra caldaia (Ferlux Velika), non ancora tutti verificati su questa:

| Sigla | Funzione |
| --- | --- |
| i01 | sensore porta |
| i02 | pressostato / termostati di sicurezza |
| i03 | termostato esterno |
| i04 | non collegato |
| o01 | candeletta di accensione — **confermato** (bit `0x01` acceso solo all'inizio dell'accensione, 1/1/2027) |
| o02 | ventola estrattore fumi |
| o03 | sulla DC15 si accende ~2 minuti insieme a una pulizia del braciere: probabile motore di pulizia |
| o04 | coclea |
| o05 | circolatore acqua |
| o06 | caricatore pellet / coclea esterna (Feeder 2): ~2 minuti, dopo i quali il sensore a ultrasuoni vede il serbatoio più pieno |

Il registro per **comandare** le uscite (test uscite) è `0x2040`, con il livello in `0x2042`: vedi «Test delle uscite».

## Analisi automatica nell'app

- Ogni campione salva anche l'obiettivo di tiraggio (`0x2000`, colonna `dpt`).
- Il servizio legge a rotazione tutta la zona `0x2000`–`0x20FF` (una lettura da 8 byte ogni 10 s, giro completo in circa 5 minuti, solo letture) e salva nella tabella `regs` ogni registro che cambia, per 60 giorni.
- `GET /api/analysis?h=24` calcola: cali di fiamma (fumi −30 °C in meno di 3 minuti) con tiraggio, obiettivo, ventola, coclea, caricatore e pulizia attorno a ogni calo; cali all'ora per potenza; attività di ogni ingresso e uscita; per ogni byte della zona, quante volte cambia, quanto segue i fumi e quanto più spesso cambia vicino ai cali.

Primi risultati (31/12/2026–1/1/2027): a potenza 5 circa 6 cali all'ora con la ventola al massimo il 69% del tempo; a potenza 4 circa 2,7 cali all'ora con la ventola al massimo il 12% del tempo. Nei cali la centralina riduce la ventola da ~2.700 a ~2.000 giri; in una parte dei casi subito prima il tiraggio misurato sale di colpo.

## Contatori della centralina (dal codice pubblico Palazzetti)

Letti dalla scansione a rotazione, parole a 16 bit basso-alto. Significato preso da `Domochip/Palazzetti` (`src/Palazzetti.cpp`, `getCounters`).

| Indirizzo | Significato | Valore letto il 1/1/2027 |
|---|---|---|
| `0x2066` | accensioni | 5 |
| `0x206A` / `0x2068` | tempo in potenza, ore / minuti | 18 h 53 min |
| `0x2070` / `0x206E` | tempo di riscaldamento, ore / minuti | 14 h 37 min |
| `0x2076` / `0x2074` | dall'ultima manutenzione, ore / minuti | 14 h 37 min |
| `0x207A` | errori di surriscaldamento | 0 |
| `0x207C` | accensioni fallite | 0 |
| `0x2084` / `0x2082` | **non è il tempo con corrente**: minuti / secondi che salgono di 1 al minuto e si azzerano (visto a circa 295 min il 01/01/2027, con corrente mancata il giorno prima alle 12). Significato sconosciuto | — |

I valori bassi fanno pensare che i contatori siano stati azzerati di recente.

## Test delle uscite

Il test delle uscite non è nei manuali né nel codice Palazzetti pubblico (che legge `0x203C` ma non scrive mai le uscite). È stato ricavato il 01/01/2027 registrando il test uscite di Palazzetti LabTools 2.7 attraverso il ponte (`software/strumenti/ponte_com.py` e `software/router/fumis_ponte.lua`), a caldaia spenta e fredda.

Per ogni comando LabTools scrive prima il livello, poi le uscite, e rilegge ciascun registro per verificarlo:

```
01 42 20 96 00 00 00 00 00 00 f9   scrivi 0x2042 = 0x96 (livello 150)
01 40 20 01 00 00 00 00 00 00 62   scrivi 0x2040 = 0x01 (resistenza)
02 42 20 00 00 00 00 00 00 00 64   leggi 0x2042 -> 02 96 00 ...
02 40 20 00 00 00 00 00 00 00 62   leggi 0x2040 -> 02 01 00 96 ...
```

| `0x2040` | Uscita |
| --- | --- |
| `0x01` | resistenza di accensione |
| `0x02` | ventola fumi |
| `0x04` | ventola aria |
| `0x08` | coclea |
| `0x10` | pompa |
| `0x00` | tutto spento |

LabTools ha acceso un'uscita alla volta; non è stato provato se più bit insieme accendono più uscite. Le uscite **restano accese** finché non si scrive `0x00`: durante la prova la pompa è rimasta accesa per circa 30 minuti perché il collegamento era caduto. La centralina non risponde alle scritture (nessun frame `0x02`); la conferma viene solo dalla rilettura.

### Come LabTools parla con la centralina

Letto dal codice di comunicazione di LabTools (fumiscom), utile per chiunque voglia collegarlo a distanza:

- porta 38400 baud, 8 bit, nessuna parità, 2 bit di stop; la porta deve essere nella classe «Ports» di Windows, altrimenti LabTools non la elenca;
- legge a blocchi fissi di 11 byte finché trova un frame che inizia con `0x00` e ha il checksum giusto (poll);
- svuota il buffer di ricezione e manda la richiesta;
- per una lettura, i **primi 11 byte** ricevuti devono essere la risposta (`0x02`, checksum giusto), altrimenti errore -601 subito; per la risposta aspetta fino a 3 s; riprova fino a 5 volte;
- dopo una scrittura aspetta il poll successivo e rilegge il registro.

Per questo il ponte non inoltra il bus a LabTools: gli manda solo un poll ogni 100 ms e, dopo una richiesta, solo la risposta della centralina.

### Test delle uscite nell'app

Nelle Impostazioni, «Ingressi, uscite e test delle uscite», ogni uscita ha un pulsante «Prova» con una durata. Regole, controllate dal server e dall'agente:

- una sola uscita alla volta (un solo bit in `0x2040`), livello sempre 150 in `0x2042`;
- solo a caldaia spenta (stato 0); resistenza e coclea solo con i fumi sotto 50 °C;
- durata massima: resistenza 60 s, coclea 30 s, ventole 120 s, pompa 300 s (l'agente rifiuta oltre 300 s);
- lo spegnimento a tempo lo fa l'**agente sul router** (`T <maschera> <secondi>`), non il server: se la connessione cade l'agente muore, ma un controllo in background lanciato all'inizio della prova spegne comunque dopo il tempo previsto + 20 s (`lua fumis_agent.lua off`); ogni agente, all'avvio, spegne un test trovato acceso;
- durante una prova l'accensione della caldaia dall'app è bloccata; ogni prova finisce nel registro delle modifiche.
