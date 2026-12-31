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

## Da completare

Dati non ancora registrati in questo documento:

- piedinatura del connettore RJ45 del pannello (quali pin portano TX, RX, GND e alimentazione);
- livello di tensione della linea seriale;
- collegamento interno del cavo RJ45 ↔ adattatore USB-TTL (pin RJ45 → morsetti TX/RX/GND dell'adattatore);
- se l'adattatore deve o non deve ricevere l'alimentazione dal bus.

Prima di replicare il collegamento su un'altra caldaia, verificare questi punti con un tester: un'inversione TX/RX non fa danni, un collegamento all'alimentazione del bus sì.
