# Fonti, tracciabilità e correzioni

## Fonte primaria consultata

**ATech Elektronika d.o.o.**, *Fumis ALPHA — Wood biomass combustion controller — User Guide*, **versione 3.3**, aprile **2012**.

Il documento è stato fornito nella conversazione con nome **`782618862-Manual.pdf`**. I dati seguenti provengono dal testo estratto del manuale:

| Sezione / pagina stampata | Informazione utilizzata |
| --- | --- |
| p. 10–12 | Descrizione ingressi/uscite, applicazioni, configurazione PC-PRO |
| p. 15 | Funzioni Feeder 1 / Feeder 2 |
| p. 18 | Pompa asincrona/controllo O05, variabili nascoste MinPumpSpeed e MaxPumpSpeed |
| pp. 19–20 | Sensori LevelTronic e capacitivo; comportamento `I04` e `O06` |
| pp. 25–28 | Cablaggio, precauzioni e configurazione via PC-PRO |
| p. 34 | Legenda dispositivi, inclusa la voce «20. PELLETS FEEDER 2» |
| pp. 46–59 | Configurazioni tipiche delle caldaie a pellet |
| pp. 81–84 | Collegamenti e opzioni Feeder 2, esempio `PAR91`, incompatibilità, sensori |
| pp. 110–111 | Specifiche elettriche I/O, limiti di corrente |
| p. 112 | Riferimenti a `PAR101` e `PAR102` nelle fasi operative |
| pp. 115, 123–126 | Modalità di regolazione FAN1, parametri pompa, tempi e soglie di pressione |
| pp. 128–129 | Ultimi parametri ordinari (101–102) e sezione dei parametri nascosti |

## Correzioni rispetto ai messaggi precedenti

1. Il precedente riferimento a un **«morsetto 20»** per il Feeder 2 non è dimostrato dal manuale: il **20** è il numero di un componente nella legenda degli schemi. Il collegamento testuale documentato è l'uscita **`O06`**.
2. Non equiparare automaticamente il sensore di livello **capacitivo `I04`** al **LevelTronic `F01`** come sorgente del comando di ricarica. Il manuale descrive espressamente la ricarica con il sensore capacitivo.
3. `O06` **non è dedicata in modo fisso** al secondo caricatore; è un'uscita configurabile.
4. Le funzioni di `PAR103`–`PAR104` e la voce riservata `PAR105` sono state individuate in altre documentazioni Fumis; non compaiono nell'elenco della guida v3.3. La corrispondenza OEM resta non verificata.

## Copyright e ridistribuzione

Il manuale del 2012 contiene un avviso di copyright di ATech Elektronika d.o.o. Questo repository **non ripubblica il PDF originale né una trascrizione completa**. Conserva soltanto appunti originali e riferimenti puntuali a pagine e argomenti. Per il testo completo fare riferimento alla copia legittimamente ottenuta.

## Ambito

Queste note non certificano la conformità di un impianto e non sostituiscono il manuale di assistenza **Palazzetti CT15** specifico. È ancora necessario identificare il controller e le opzioni effettivamente installate.

## Verifiche documentali del 31 dicembre 2026

| Fonte | Riscontro | Limite |
| --- | --- | --- |
| [S1 — ATech, Fumis ALPHA Controller User Guide v3.3, copia consultabile](https://www.scribd.com/document/782618862/Manual), appendice C pp. 128–129 | PAR101 e PAR102; dopo 102 inizia la sezione delle variabili nascoste | Manuale generico, non schema della caldaia |
| [S2 — Manuale Alba 18, copia consultabile](https://www.scribd.com/document/700708694/Alba-18), elenco di configurazione e p. 44 | PAR103/PAR104 relativi alla modulazione della pompa; PAR105 riservato nell'esempio | Macchina differente, non trasferire valori |
| [S3 — Nota tecnica in francese, Fumis ALPHA/Palazzetti](https://conseils-thermiques.org/contenu/documents/notice-technique-palazzetti.pdf), sezione finale dei parametri | Ulteriore riscontro della funzione di PAR103 e PAR104 | Copia ospitata da terzi; revisione OEM non identificata |
| [S4 — Schede N100/O100/Fumis ALPHA, documentazione ricambi](https://www.pieces-de-poele.com/dhtml/notice.php?file=33985c84d52e276d98bb9056501d90c3147e5e#page=1) | Etichetta fotografica Fumis Alpha 65-230-BOX, tipo Palazzetti 002520700 | Non dimostra che sia il ricambio della DC15/CT15 |
| [S5 — Fumis, manuale PC-PRO/uCOM](https://www.fumis.solutions/s/u/uCOM_ENG.pdf) e [scheda uCOM](https://www.fumis.solutions/i_165_fumis-ucom-suite) | Software e convertitore di assistenza; sono necessari i file specifici del costruttore | Nessuna compatibilità OEM specifica accertata |
| [S6 — Portale ufficiale documentazione prodotti Palazzetti](https://prdocs.palazzetti.it/) | Ricerca per codice prodotto o matricola | Il codice della macchina in esame manca |
| [S7 — Palazzetti, assistenza tecnica](https://palazzetti.it/assistenza-clienti/) e [Fumis, supporto utenti finali](https://www.fumis.solutions/support/end-users) | Il riferimento per diagnosi e modifiche sulla macchina è il costruttore/CAT | Non sostituisce la documentazione di servizio OEM |
| [S8 — Blog tecnico, identificazione firmware Palazzetti](https://palazzetti-martina.blogspot.com/2021/11/identification-du-firmware.html) | Descrive associazione nel file sn.ini e identificativi del display | Fonte secondaria, non certificazione; il manuale LabTools citato non è stato accessibile durante la verifica |

I link sono riferimenti documentali: non si includono installer, file firmware di terzi, credenziali, procedure di elusione delle autorizzazioni o copie integrali dei manuali.
