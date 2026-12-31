# Parametri modificati DC15

Trascrizione dei valori forniti dall'utente, non raccomandazioni di taratura. Il nome del PDF indica DC15; modello da confermare sulla targhetta.

| PAR | Funzione | Prima | Ora |
|---|---|---:|---:|
|0|Fuel Ignition time|20|25|
|1|FireCheck time|3|8|
|5|Fuel Ignition feeder OFF|70|50|
|6|Fuel Ignition feeder ON|30|55|
|7|FireCheck feeder OFF|80|50|
|8|FireCheck feeder ON|20|30|
|22|FuelIgnition FAN1 pressure|70|45|
|23|FireCheck FAN1 pressure|90|55|
|24|Power 1 FAN1 pressure|40|35|
|28|Power 5 FAN1 pressure|65|55|
|57|MAX Exhaust temp|67|150|
|69|Delta T H2O max modulazione pompa|2|1|
|71|Gradient time (*5)|6|10|
|72|Delta T Gradient|2|1|
|82|MIN pressure value|10|5|
|83|delay MIN pressure (s)|30|70|

Le modifiche ai limiti di temperatura e tiraggio richiedono verifica tecnica; non sono validate come sicure.

## Materiale ricevuto
- 002_000119_45_052.hex: da analizzare; configurazione effettiva non ancora identificata.
- 782618862-Manual.pdf: Fumis ALPHA v3.3, aprile 2012.
- parametri_modificati_DC15.pdf: fonte della tabella.
- somma + 15.txt: appunto di accesso tecnico.

## Confronto con il manuale generico

La tabella sopra resta una trascrizione dei dati forniti e non è stata riscritta in base al manuale. L'appendice C della guida Fumis ALPHA v3.3 (pp. 115, 123–126) mostra differenze di interpretazione da risolvere:

| PAR | Confronto fra la trascrizione DC15 e la guida generica |
| --- | --- |
| 22, 23, 24, 28 | DC15 usa denominazioni riferite alla pressione FAN1; la guida generica prevede modalità di regolazione diverse, compresa quella a pressione. Non si può convertire il valore in giri/min, percentuale o pascal senza conoscere modalità e scala OEM. |
| 69 | DC15 descrive un differenziale termico associato alla massima modulazione della pompa; la guida v3.3 descrive invece la soglia per il ritorno/anticondensa. Non è valida una corrispondenza automatica per numero. |
| 71, 72 | La trascrizione riporta grandezze del gradiente; nella guida v3.3 sono voci associate alla pendenza in fase di caricamento, indicate come non definibili dall'utente. |
| 57, 82, 83 | Parametri associati a limiti/controlli di temperatura e pressione; richiedono le unità, soglie e temporizzazioni previste dal costruttore. |

Il confronto dimostra che la numerazione generica non basta a interpretare la tabella DC15. Non esiste qui una verifica strumentale dei valori né della sicurezza delle modifiche: per una valutazione serve il documento di taratura del firmware esatto e il tecnico autorizzato.

Fonte: [guida Fumis ALPHA v3.3](https://www.scribd.com/document/782618862/Manual). Stato dell'identificazione: [scheda OEM](identificazione-oem.md).
