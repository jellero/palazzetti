# Palazzetti / Fumis ALPHA 65 — note tecniche

Raccolta di informazioni verificate durante l'analisi di una caldaia Palazzetti indicata inizialmente come **CT15 o simile**, con centralina **Fumis ALPHA 65**. Il documento dei parametri ricevuto riporta **DC15** nel nome del file: la denominazione esatta resta da verificare sulla targhetta.

> **Stato di identificazione:** la sigla esatta della caldaia, la revisione hardware, il firmware e la configurazione installata **non sono ancora stati verificati**. Le indicazioni sui morsetti sono relative alla documentazione generica Fumis, **non** a uno schema Palazzetti specifico.

## Stato operativo della caldaia — 31 dicembre 2026

**Problema principale risolto.** L'utente riferisce che la caldaia funziona ora correttamente e che la causa del precedente malfunzionamento era esclusivamente il termostato non collegato. Rimangono un paio di inconvenienti minori, non ancora descritti. Non attribuire la risoluzione a interventi sui parametri o sul firmware senza ulteriori evidenze.

Lo stato operativo riportato dall'utente è distinto dalle verifiche documentali: non è una certificazione strumentale della taratura o della configurazione.

## Documenti

- [Collegamenti, ingressi/uscite e secondo caricatore pellet](docs/feeder2-e-livello-pellet.md)
- [Parametri noti, configurazione e questioni aperte](docs/parametri-e-configurazione.md)
- [Parametri modificati DC15 (valori dell'utente, non tarature consigliate)](docs/parametri-modificati-DC15.md)
- [PALAZZETTI LabTools 2.7](docs/labtools-2.7.md)
- [Identificazione OEM, hardware e firmware: stato e dati da acquisire](docs/identificazione-oem.md)
- [Fonti e verifica](docs/fonti-e-verifica.md)
- [Collegamento hardware: USB-TTL, sdoppiatore RJ45, pannello](docs/collegamento-hardware.md)
- [Bus seriale e registri osservati](docs/bus-e-registri.md)
- [Software: interfaccia web, agente sul router, servizio](software/README.md)

## Risultati principali

| Funzione | I/O Fumis | Descrizione |
| --- | --- | --- |
| Coclea principale (Feeder 1) | `O04` | Uscita a triac ON/OFF, 240 V~ / 1 A max |
| Secondo caricatore (Feeder 2) | `O06` | Uscita multifunzione a triac, 240 V~ / 1 A max, **solo se configurata** come Feeder 2 |
| Sensore livello pellet capacitivo | `I04` e `GND` | Sensore NPN open collector; ingresso digitale multifunzione |
| Sensore ultrasonico LevelTronic | `F01`, `GND`, `+16V` | Ingresso analogico |
| Regolazione Feeder 2 | `PAR91` | Durata in secondi con sensore capacitivo; rapporto percentuale dei tempi ON senza sensore |
| Soglie LevelTronic | `PAR98`–`PAR100` | Livello pieno, avviso e vuoto |

**Attenzione:** il numero **20** nella legenda delle figure del manuale indica il componente «Pellets Feeder 2», **non** identifica in modo attendibile un morsetto fisico n. 20. Per il collegamento cercare la sigla serigrafata `O06` e verificare lo schema della revisione effettiva.

L'uscita `O06` può essere impiegata anche per altri dispositivi (ventilatore 3, pompa anticondensa, pulizia camera). Perciò non collegare un secondo motore senza aver verificato configurazione e cablaggio.

## Aggiornamento verifiche documentali — 31 dicembre 2026

- L'appendice C del manuale Fumis v3.3 termina con `PAR102`. Altre documentazioni della famiglia ALPHA riportano `PAR103` (velocità minima pompa modulante), `PAR104` (massima) e `PAR105` (riservato in una tabella di configurazione). Non è dimostrato che tali voci siano presenti nel firmware Palazzetti in esame.
- Una scheda tecnica di ricambi documenta un modulo Fumis Alpha 65-230-BOX di tipo Palazzetti `002520700`; non è ancora identificato come la scheda installata.
- I parametri trascritti dal PDF DC15 presentano denominazioni non sempre equivalenti alla guida generica. Il file firmware `002_000119_45_052.hex` è segnalato nei documenti, ma il suo contenuto e l'associazione al prodotto non sono stati verificati.

## Sicurezza

Le uscite motore operano a tensione di rete. Scollegare l'alimentazione prima di qualsiasi intervento; affidare cablaggio e verifiche elettriche a personale qualificato. Il manuale riporta un limite **complessivo** di **1,2 A continuativi per le uscite O02–O06**, oltre ai limiti individuali.

## Provenienza e limiti

Fonte principale: *Fumis ALPHA Controller User Guide*, versione 3.3, aprile 2012, fornito nella conversazione come `782618862-Manual.pdf`. Questa repository contiene **note originali sintetiche**, non una copia del manuale protetto da copyright. Le ipotesi relative alla caldaia specifica sono dichiarate come non verificate.
