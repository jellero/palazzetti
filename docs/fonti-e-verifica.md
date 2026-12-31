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

## Correzioni rispetto ai messaggi precedenti

1. Il precedente riferimento a un **«morsetto 20»** per il Feeder 2 non è dimostrato dal manuale: il **20** è il numero di un componente nella legenda degli schemi. Il collegamento testuale documentato è l'uscita **`O06`**.
2. Non equiparare automaticamente il sensore di livello **capacitivo `I04`** al **LevelTronic `F01`** come sorgente del comando di ricarica. Il manuale descrive espressamente la ricarica con il sensore capacitivo.
3. `O06` **non è dedicata in modo fisso** al secondo caricatore; è un'uscita configurabile.
4. Numerazione, descrizioni dettagliate e valori di `PAR103`–`PAR105` **richiedono verifica**; non sono da impiegare come taratura affidabile.

## Copyright e ridistribuzione

Il manuale del 2012 contiene un avviso di copyright di ATech Elektronika d.o.o. Questo repository **non ripubblica il PDF originale né una trascrizione completa**. Conserva soltanto appunti originali e riferimenti puntuali a pagine e argomenti. Per il testo completo fare riferimento alla copia legittimamente ottenuta.

## Ambito

Queste note non certificano la conformità di un impianto e non sostituiscono il manuale di assistenza **Palazzetti CT15** specifico. È ancora necessario identificare il controller e le opzioni effettivamente installate.
