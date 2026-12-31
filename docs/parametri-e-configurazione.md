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

## Parametri oltre 100: confronto tra documentazioni

La versione 3.3 di aprile 2012 è stata ricontrollata nell'appendice C (pp. 128–129): l'elenco ordinario si conclude con PAR102; segue la sezione dei parametri nascosti. Documenti Fumis integrati in altri manuali riportano un elenco esteso.

| Parametro | Funzione documentata | Stato delle informazioni |
| --- | --- | --- |
| `PAR101` | Durata della rimozione cenere tramite ventilazione dopo lo spegnimento, in secondi | Confermato nel manuale v3.3, p. 128; campo e valori OEM non confermati |
| `PAR102` | Temperatura minima aria per la funzione antigelo | Confermato nel manuale v3.3, p. 128; limitato alla modalità stufa con timer attivo; non è una soglia antigelo acqua della caldaia |
| `PAR103` | Velocità inferiore della pompa modulante | Presente nella documentazione Fumis estesa e nella nota tecnica in francese; non elencato nell'appendice C v3.3 |
| `PAR104` | Velocità superiore della pompa modulante | Stesse fonti di PAR103; non elencato nell'appendice C v3.3 |
| `PAR105` | Voce riservata | Presente nell'esempio di configurazione del manuale Alba 18; nessuna funzione operativa documentata e assente dall'elenco v3.3 |

Fonti precise e link: [fonti e verifica](fonti-e-verifica.md#verifiche-documentali-del-31-dicembre-2026).

Le descrizioni dei parametri 101 e 102 differiscono in alcuni dettagli tra documentazioni (ad esempio comando del ventilatore per 101). Non trasferire dettagli di funzionamento, unità di codifica, intervalli o valori tra le versioni. Non è confermata la presenza di PAR103–105 nella macchina in esame.

Il manuale (p. 18) cita le variabili nascoste `MinPumpSpeed` e `MaxPumpSpeed` per il comando della pompa asincrona su `O05`. La loro funzione è affine a quella di PAR103/PAR104 nelle liste estese, ma non è dimostrata un'equivalenza di indirizzo o implementazione nel firmware OEM. I parametri ordinari e nascosti restano categorie distinte.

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

1. Modello e codice prodotto esatti dalla targhetta Palazzetti (CT15/DC15 da chiarire; il nome del PDF dei parametri contiene DC15).
2. Codice e revisione della scheda Fumis, con foto completa della serigrafia.
3. Versione firmware / file configurazione caricato e assegnazione effettiva degli I/O.
4. Dispositivi già collegati a `O06` e `I04`.
5. Tipo di sensore pellet realmente presente e relativo cablaggio.
6. Versione integrale dell'elenco parametri oltre `PAR100` valida per il firmware OEM, con unità e intervalli ufficiali.
7. Copia in sola lettura dei dati pertinenti di `firmware/sn.ini`, identificativi firmware mostrati dal display e metadati del file HEX (vedi [identificazione OEM](identificazione-oem.md) e [LabTools](labtools-2.7.md)).

## Stato

- **Confermato sul manuale generico:** `O06`, `I04`, `F01`, `PAR91`, meccanismo proporzionale, limiti e conflitti.
- **Non confermato sulla macchina specifica:** disponibilità di `O06`, versione firmware, funzionalità OEM, pin numerici e valori concreti di taratura.

Per le differenze riscontrate fra le etichette della tabella DC15 e quelle del manuale generico, vedere [parametri modificati DC15](parametri-modificati-DC15.md#confronto-con-il-manuale-generico).

## Catalogo completo nell'interfaccia

Tutti i parametri PAR0–PAR105 hanno una spiegazione nell'app (Impostazioni → Parametri tecnici, clic sulla riga), generata da `software/strumenti/genera_params.py` in `software/server/www/params.json`. Ogni voce indica la fonte: osservazione su questa caldaia, PDF DC15, manuale Fumis ALPHA, oppure la [tabella parametri Fumis di una Ferlux Velika 12 kW](https://www.solarweb.net/forosolar/attachments/usuarios-biomasa/30928-hidroestufa-ferlux-velika-12kw-fumis-parametriok.pdf).

La numerazione Ferlux coincide con quella di questa caldaia per molti parametri (PAR0–PAR8, PAR22–PAR28, PAR51, PAR57, PAR69–PAR72, PAR82–PAR83), ma non per tutti: per esempio PAR55 vale 60 qui, fuori dal campo 150–190 della tabella. L'app lo segnala quando il valore è fuori dal campo di riferimento.

L'app legge anche i limiti che la centralina accetta per ogni parametro (`LIMMIN` 0x80A2+n, `LIMMAX` 0x810C+n). Esempi letti il 31/12/2026: PAR0 8–25, PAR51 65–80, PAR56 25–60, PAR57 50–255.

