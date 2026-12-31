# Collegamento hardware: router, adattatore USB-TTL e sdoppiatore RJ45

Come è collegato il sistema di monitoraggio alla caldaia in esame, al 31 dicembre 2026.

## Schema

```
centralina Fumis ALPHA ──cavo RJ45── sdoppiatore RJ45 ──cavo RJ45── pannello (display)
                                          │
                                          └──cavo RJ45── adattatore USB-TTL ──USB── router GL.iNet
                                                                                       │ Wi-Fi/LAN di casa
                                                                                       │ tunnel WireGuard
                                                                                     server
```

## Componenti

| Componente | Modello usato | Note |
| --- | --- | --- |
| Router | GL.iNet GL-MT300N-V2 «Banana», OpenWrt 19.07 | Alimentato in modo stabile; l'adattatore compare come `/dev/ttyACM0` |
| Adattatore USB-TTL | basato su CH343 | Lo stesso usato con PALAZZETTI LabTools |
| Sdoppiatore RJ45 | sdoppiatore passivo 1 ingresso / 2 uscite | Mette in parallelo pannello e adattatore sullo stesso bus |
| Cavi | RJ45 | Quello originale verso il pannello resta in uso |

## Regole

- **Il pannello deve restare collegato.** L'adattatore si aggiunge al bus del pannello, non lo sostituisce. L'agente trasmette solo subito dopo un poll `0x00` della centralina, inserendosi nel dialogo centralina–pannello; tutto il software è stato provato solo con il pannello collegato.
- Lo sdoppiatore va sul cavo **tra centralina e pannello**.
- Parametri della seriale: 38400 baud, 8N1, nessun controllo di flusso. Vedi [Bus seriale e registri osservati](bus-e-registri.md).
- Collegare e scollegare **a caldaia spenta e senza alimentazione**: sul connettore del pannello c'è anche l'alimentazione del display.

## Piedinatura ricavata (da confermare)

Non è stata misurata su questa caldaia. È ricavata dallo schema elettrico pubblico di [WPalaControl](https://github.com/Domochip/WPalaControl) (scheda V2.0, file `schematic/WPalaControl.kicad_sch`), un modulo che si collega allo stesso bus Fumis con un connettore RJ11/RJ12 a 4 contatti.

| Contatto (dei 4 usati) | Segnale, visto dalla caldaia | Collegare all'adattatore USB-TTL |
| --- | --- | --- |
| 1 | TX caldaia (dati in uscita dalla centralina) | RX |
| 2 | RX caldaia (dati verso la centralina) | TX |
| 3 | GND | GND |
| 4 | alimentazione fornita dalla caldaia | **non collegare** (l'adattatore si alimenta dall'USB) |

Come lo si ricava dallo schema:

- il contatto 1 entra, tramite una resistenza da 220 Ω, nell'ingresso dell'isolatore Si8621: è la linea su cui la centralina trasmette;
- il contatto 2 è pilotato dall'uscita dell'isolatore tramite un diodo Schottky, con resistenze di pull-up verso l'alimentazione: è la linea su cui il modulo trasmette alla centralina;
- il contatto 3 va alla massa del lato caldaia;
- il contatto 4, tramite un LED, alimenta il lato caldaia dell'isolatore. L'isolatore accetta da 2,5 a 5,5 V, quindi la linea seriale è a livello logico TTL di qualche volt, non RS-232 né RS-485. La tensione esatta non è indicata.

Note:

- Lo sdoppiatore di WPalaControl collega i tre connettori **pin a pin** (1 con 1, 2 con 2, …), quindi l'adattatore vede gli stessi segnali del pannello.
- WPalaControl avverte che il cavo è **incrociato** per la scheda V1.x e **dritto** per la V2.x: con un cavo incrociato l'ordine dei contatti si rovescia. Per questo la tabella va verificata sul cavo reale.
- La tabella usa la numerazione dei 4 contatti centrali di una presa RJ11/RJ12. Se il connettore della caldaia o del pannello è davvero un RJ45 a 8 contatti, la posizione dei fili sarà diversa: annotare qui quale filo va a TX, RX e GND.

## Da verificare

- Tipo di connettore reale (RJ11/RJ12 o RJ45) e colore dei fili su ciascun contatto.
- Tensione tra il contatto 4 e GND, a caldaia accesa (misura col tester).
- Che sull'adattatore siano collegati solo TX, RX e GND.
