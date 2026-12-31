# Identificazione OEM Palazzetti: hardware, firmware e configurazione

Stato delle verifiche: 31 dicembre 2026. Questo documento registra ciò che risulta dagli appunti del progetto e dalle fonti consultabili; non è uno schema di intervento o una certificazione di compatibilità.

## Evidenze disponibili

| Elemento | Riscontro | Stato |
| --- | --- | --- |
| Modello caldaia | Indicazione iniziale CT15 o simile; nome del PDF parametri DC15 | Sigla commerciale e codice prodotto da identificare |
| Famiglia scheda | Fumis ALPHA 65 indicata nel progetto | Non verificata dalla targhetta della macchina |
| Variante Palazzetti documentata | Fumis Alpha 65-230-BOX, type Palazzetti 002520700, visibile nella [scheda ricambi N100/O100/Fumis](https://www.pieces-de-poele.com/dhtml/notice.php?file=33985c84d52e276d98bb9056501d90c3147e5e#page=1) | Variante realmente documentata, non identificazione della macchina in esame |
| LabTools | 2.7.0 indicato nel setup.ini descritto negli appunti | Versione del pacchetto documentata; nessuna prova della versione in esecuzione |
| File HEX | 002_000119_45_052.hex nominato negli appunti | Binario non disponibile in questa repository, associazione non verificata |
| Parametri | Valori trascritti da parametri_modificati_DC15.pdf | Dati utente, non taratura certificata; [confronto con guida generica](parametri-modificati-DC15.md#confronto-con-il-manuale-generico) |
| Feeder 2 / livello | Funzioni presenti nella documentazione generica ALPHA | Assegnazioni O06 e I04 sulla scheda in esame ancora sconosciute |
| PAR101–105 | Guida v3.3 e liste Fumis estese documentano funzioni diverse/aggiuntive | Nessuna lista OEM verificata |

## Dati da raccogliere senza modificare la configurazione

- [ ] Foto della targhetta prodotto o trascrizione della denominazione e del codice prodotto; oscurare la matricola completa prima di pubblicare.
- [ ] Foto dell'etichetta della centralina, codice ricambio, modello e revisione hardware; ispezione interna solo a cura di personale qualificato.
- [ ] Foto/trascrizione delle informazioni di sistema relative a versione controller, display e identificativo firmware, senza accedere a funzioni riservate né modificare parametri.
- [ ] Estratto pertinente di `firmware/sn.ini` con il solo codice prodotto e relativo gruppo; non pubblicare eventuali credenziali.
- [ ] Metadati del file HEX posseduto legittimamente (nome, dimensione e hash SHA-256); analisi del contenuto e associazione al prodotto da verificare separatamente. Non caricarlo sulla centralina per tentativi.
- [ ] Schema elettrico e mappa delle opzioni OEM della revisione effettiva; in particolare l'assegnazione di O06/I04 e il tipo di sensore.
- [ ] Lista parametri del firmware in esame con descrizioni, unità, intervalli, impostazioni di fabbrica ed eventuali restrizioni. Non trasferire valori da altri modelli.

## Fonti per ottenere la documentazione specifica

- [Portale documentazione prodotti Palazzetti](https://prdocs.palazzetti.it/): ricerca per codice prodotto o numero di serie, da effettuare in privato.
- [Assistenza Palazzetti / CAT](https://palazzetti.it/assistenza-clienti/): chiedere schema elettrico, codice della scheda, mappa firmware/parametri e compatibilità documentata del secondo caricatore.
- [Fumis — supporto utenti finali](https://www.fumis.solutions/support/end-users): indirizza al produttore dell'apparecchio per la diagnosi e l'assistenza specifiche.
- [Fumis — manuale PC-PRO/uCOM](https://www.fumis.solutions/s/u/uCOM_ENG.pdf): richiede file specifici dell'apparecchio, forniti dal suo costruttore.

Riferimenti e limiti delle fonti: [fonti e verifica](fonti-e-verifica.md).
