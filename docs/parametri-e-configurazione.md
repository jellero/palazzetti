# Parametri e configurazione Fumis ALPHA

**Contesto del progetto:** la persona che ha fornito i dati riferisce di conoscere già i parametri **1–100** della propria caldaia e cercava in particolare i successivi e le funzioni del livello pellet. Non sono stati condivisi dump dei valori né la versione del firmware.

**Fonte verificata:** *Fumis ALPHA Controller User Guide*, v3.3, aprile 2012. I riferimenti `PAR...` sono quelli del **manuale generico**; eventuali rimappature o limitazioni del firmware OEM Palazzetti non sono state accertate.

## Parametri collegati al pellet

| Parametro | Funzione dal manuale | Condizioni |
| --- | --- | --- |
| `PAR3`–`PAR18` | Tempi OFF/ON Feeder 1 nelle fasi accensione, test e combustione | Tempi espressi in unità di 100 ms nel manuale |
| `PAR91` | Comando Feeder 2 | Con sensore capacitivo: **tempo di funzionamento in secondi** dopo ingresso inattivo; senza: **% del tempo ON Feeder 1** |
| `PAR98` | Soglia LevelTronic di **pieno** | Solo con LevelTronic, soglie in cm |
| `PAR99` | Soglia LevelTronic di **avviso livello basso** | Solo con LevelTronic, soglie in cm |
| `PAR100` | Soglia LevelTronic di **vuoto** | Solo con LevelTronic, soglie in cm |

Le soglie LevelTronic impostano pieno, avviso e vuoto; lo stato «vuoto» può arrestare la combustione secondo la funzione descritta nel manuale (pp. 19–20). L'ingresso capacitivo `I04` è una funzione distinta.

## Parametri oltre 100 citati nella documentazione raccolta

| Parametro | Funzione indicata nei materiali raccolti | Stato delle informazioni |
| --- | --- | --- |
| `PAR101` | Durata della pulizia a soffio (*blow cleaning*) dopo lo spegnimento (*Stop Fire*) | Citato esplicitamente nell'appendice B, p. 112; **valore predefinito e campo non confermati** |
| `PAR102` | Soglia di temperatura antigelo (*anti-freeze temperature*) | Citato esplicitamente nell'appendice B, p. 112; **campo e condizioni dettagliate non confermati** |
| `PAR103`, `PAR104` | Velocità minima/massima della pompa modulante, secondo una precedente ricostruzione | **Da verificare sulla lista completa dell'appendice C**; non usare numerazioni o valori come definitivi |
| `PAR105` | Precedentemente descritto come riservato | **Non verificato** nei passaggi del manuale attualmente analizzati |

Il manuale (p. 18) cita anche le variabili nascoste **MinPumpSpeed** e **MaxPumpSpeed** per il comando della pompa asincrona su `O05`. **Non è ancora dimostrato** che la loro numerazione sia `PAR103`/`PAR104`; parametri ordinari e *hidden parameters* non vanno confusi.

## Configurazione e firmware

L'ALPHA è altamente configurabile. Il manuale elenca 12 profili predefiniti e una configurazione personalizzata. Per una caldaia a pellet sono pertinenti principalmente:

| Profilo Fumis | Descrizione |
| --- | --- |
| 4 | Pellet Boiler (Simple) |
| 5 | Pellet Boiler (With Chimney Fan) |
| 6 | Pellet Boiler (With Back Water Control) |
| 7 | Pellet Boiler (With Ash Auger Cleaning) |

**Nessuno di questi profili è stato identificato come firmware effettivo della CT15 in oggetto.** Il fabbricante OEM può personalizzare anche un profilo predefinito.

Il manuale (pp. 26–28) indica che:
- il controller viene programmato con file **`.hex`**;
- **Fumis PC-PRO** permette configurazione/lettura e modifica di opzioni e parametri;
- un file **`.map`** rappresenta la mappa del controller;
- un file **`.vsc`** descrive le variabili / **hidden parameters**;
- per la comunicazione occorre un convertitore dedicato **uCOM Fumis V2 Suite** con isolamento galvanico; il manuale indica **38400 baud**;
- una configurazione personalizzata non è realizzabile dalla sola tastiera.

Non eseguire aggiornamenti firmware né variazioni ai parametri della combustione senza backup verificato e procedura del costruttore: possono alterare protezioni e dosaggi.

## Dati mancanti da raccogliere

1. Modello esatto dalla targhetta Palazzetti (CT15 da confermare).
2. Codice e revisione della scheda Fumis, con foto completa della serigrafia.
3. Versione firmware / file configurazione caricato e assegnazione effettiva degli I/O.
4. Dispositivi già collegati a `O06` e `I04`.
5. Tipo di sensore pellet realmente presente e relativo cablaggio.
6. Versione integrale dell'elenco parametri oltre `PAR100` valida per il firmware OEM.

## Stato

- **Confermato sul manuale generico:** `O06`, `I04`, `F01`, `PAR91`, meccanismo proporzionale, limiti e conflitti.
- **Non confermato sulla macchina specifica:** disponibilità di `O06`, versione firmware, funzionalità OEM, pin numerici e valori concreti di taratura.
