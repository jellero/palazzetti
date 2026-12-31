# Secondo caricatore pellet (Feeder 2) e sensori di livello

**Fonte:** ATech, *Fumis ALPHA Controller User Guide*, v3.3 (aprile 2012), pp. 15, 19–20, 81–84, 110–111.

## Mappa I/O confermata dal manuale Fumis

| Segnale | Connettore / I/O | Caratteristiche | Note |
| --- | --- | --- | --- |
| Feeder 1, coclea principale | `O04` | Uscita a triac ON/OFF, 240 V~ / 1 A max | Alimentazione pellet verso la camera di combustione |
| Feeder 2, secondo caricatore | `O06` | Uscita a triac multifunzione, 240 V~ / 1 A max | Disponibile solo attivando **Feeder-2 Enabled** |
| Sensore livello pellet capacitivo | `I04` + `GND` | Ingresso digitale; sensore NPN open collector | Richiede **Pellets Level Enabled** |
| Sensore ultrasonico LevelTronic | `F01` + `GND` + `+16V` | Ingresso analogico F01 0–5 V | Richiede **LevelTronic Enabled** |
| Alimentazione rete | `L` / `N` | 230 V~ nominali | Fare riferimento allo schema effettivo della scheda e alle protezioni |

**Limiti elettrici:** il manuale riporta 1 A massimo su O06 e un assorbimento combinato **O02–O06 non superiore a 1,2 A continuativi**. La voce `O06` nelle specifiche è «motor voltage controlled [0–100%], multipurpose triac», ma per il funzionamento come Feeder 2 la logica di comando descritta è ON/OFF; non interpretarla come un'uscita logica a bassa tensione.

**Correzione della precedente conversazione:** «20. PELLETS FEEDER 2» in *Figure 4: Configuration symbols legend* (p. 34) è il **numero della voce della legenda**, non una prova che sia il morsetto/pin fisico n. 20. Non è stato identificato alcun pin numerico del connettore diverso dalla sigla I/O `O06`.

## Opzione 1 — caricamento automatico con sensore capacitivo

La configurazione del manuale (p. 82) prescrive:

1. Collegamento del secondo caricatore a `O06`.
2. Sensore capacitivo NPN open collector a `I04` e `GND`.
3. Abilitazione **Feeder-2 Enabled** e **Pellets Level Enabled**.
4. Impostazione di `PAR91`.

Quando il segnale del sensore è **inattivo/aperto**, il Feeder 2 si attiva per il periodo in secondi definito da `PAR91`. Il documento descrive inoltre l'allarme di livello basso per ingresso aperto e, se il contenitore non viene rabboccato, l'errore «No fuel» dopo **5 minuti** (p. 20). **Non è documentato qui che tale comportamento di timeout sia uguale in tutte le configurazioni custom.**

### Nota su LevelTronic

Il LevelTronic ultrasonico misura il livello con risoluzione di 0,5 cm; ingresso `F01`, `GND`, `+16V`. Le soglie sono `PAR98`–`PAR100`. Il manuale documenta esplicitamente l'attivazione automatica di Feeder 2 tramite il **sensore capacitivo I04**; non dimostra che le soglie LevelTronic possano pilotare direttamente `O06` nella configurazione della caldaia in esame. **Da verificare**, non considerare equivalenti i due sensori.

## Opzione 2 — secondo dosatore proporzionale senza sensore capacitivo

Secondo il manuale (pp. 82–83):
- abilitare **Feeder-2 Enabled** e collegare il secondo dosatore a `O06`;
- `PAR91` definisce in percentuale la durata ON del Feeder 2 rispetto al Feeder 1;
- il periodo OFF del secondo dosatore resta uguale a quello del primo.

Esempio documentato: Feeder 1 = **6 s ON / 6 s OFF**. Con `PAR91=50`, Feeder 2 = **3 s ON / 6 s OFF**. Con `PAR91=150`, Feeder 2 = **9 s ON / 6 s OFF** (figura 18, p. 83). Questa modalità è illustrata per miscelare combustibili diversi, non come sostituto di un sistema a sensore per riempire un serbatoio.

## Conflitti di configurazione

Se Feeder 2 occupa `O06`, il manuale (p. 83) esclude l'attivazione contemporanea di:
- **Ash and Chamber Cleaning Enabled**;
- **Anti-Condensation Pump Enabled**;
- **Air Pulse Cleaning Enabled**;
- **Fan 3 Enabled**.

La ragione è che `O06` è un'uscita **multifunzione** assegnabile a una sola funzione compatibile alla volta. `I04` è a sua volta un ingresso multifunzione: può essere occupato dal contatto porta o dal sensore per pulizia camera.

## Applicazione alla caldaia Palazzetti CT15/DC15: non verificata

Mancano foto della serigrafia, codice scheda/revisione, schema elettrico Palazzetti specifico, firmware/configurazione effettiva e prova dell'assegnazione `O06` come Feeder 2. Il manuale Fumis generale **non basta** a certificare la disponibilità di `O06` sulla caldaia installata.

**Avvertenza:** lavori su rete elettrica e impianti a combustione richiedono un tecnico qualificato. Non ponticellare sensori di sicurezza né alimentare motori per prova con connessioni improvvisate.

Il nome del documento dei parametri riporta DC15; la sigla di prodotto e il firmware sono ancora da confermare. Il fatto che esista una variante Palazzetti della scheda ALPHA 65 non identifica né l'hardware installato né le associazioni funzionali di I/O. Consultare [identificazione OEM](identificazione-oem.md) e [fonti e verifica](fonti-e-verifica.md).
