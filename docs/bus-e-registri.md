# Bus seriale e registri osservati

Osservazioni del 31 dicembre 2026 sulla caldaia in esame. Gli adattatori sono un USB-TTL CH343 su un router GL.iNet. Le letture sono state fatte sul bus del pannello.

## Bus

- 38400 baud, 8N1.
- Frame di 11 byte: `[tipo][8 byte dati][0x80][checksum]`. Il checksum è la somma dei primi 10 byte modulo 256.
- Tipi di frame:
  - `0x00`: poll della centralina.
  - `0x01`: scrittura.
  - `0x02`: lettura o risposta.
  - `0x04`: display a 7 segmenti.
- Per leggere un registro si aspetta un poll `0x00` valido e si invia `02 lo hi 00…`. La risposta `02` porta 8 byte a partire dall'indirizzo, come nella libreria Domochip/Palazzetti.
- Per scrivere si invia `01 lo hi valore 00…` dopo un poll, poi si rilegge il registro.

## Registri

| Indirizzo | Contenuto | Note |
| --- | --- | --- |
| `0x2000` | word: obiettivo deltaP; word `0x2002`: contatore pellet | Obiettivo osservato tra 820 e 1180. Contatore: +5 unità in circa 2 h 13 min a P5 (stimato in kg) |
| `0x200A` | T3 fumi (°C), T1 acqua ×10, T2 ×10 | Byte 0–1 T3, 4–5 T1, 6–7 T2 |
| `0x2012` | T5 stanza ×10 | |
| `0x201C` | stato (word), deltaP in `0x2020` | 6 accesa, 11 pulizia braciere, >200 allarme |
| `0x2026` | giri ventola fumi in `0x2028`, potenza in `0x202A` | |
| `0x202A` | potenza 1..5 | Scrivibile |
| `0x203C` | ingressi/uscite | Valori visti: `13/03 00 12/1a 00…`. Il bit `0x10` del byte 0 e il bit `0x08` del byte 2 cambiano ogni ~20–60 s a caldaia accesa (probabilmente uscite). Bit `0x04` del byte 0 = termostato: 1 = non chiede calore (passato da 0 a 1 allo spegnimento da termostato del 31/12/2026, sempre 0 a caldaia accesa; da confermare alla riaccensione) |
| `0x2044` | comando accensione/spegnimento | 2 = accendi, 1 = spegni, poi torna a 0 |
| `0x2081` | codice di allarme dettagliato (FSTATUS) | Da leggere quando lo stato è > 200 |
| `0x209A` | tempo coclea ÷10 (s) | Visto tra 1,0 e 2,8 s |
| `0x1C00`+n | PARn | PAR51 = setpoint acqua (80) |
| `0x80A2`+n / `0x810C`+n | limiti minimo / massimo di PARn | |

## Stati (convenzione ConnectionBox, non tutti verificati)

| Codice | Stato |
| --- | --- |
| 0 | spenta |
| 1 | timer |
| 2 | prova fuoco |
| 3 | preriscaldo |
| 4 | carico pellet |
| 5 | controllo fiamma |
| 6 | accesa |
| 9 | raffreddamento acqua |
| 10 | spegnimento |
| 11 | pulizia braciere |
| 12 | raffreddamento |
| 241 | canna fumaria |
| 243 | griglia o braciere |
| 244 | sonda NTC2 |
| 245 | sonda NTC3 |
| 247 | sportello |
| 248 | pressione/aria |
| 249 | sonda NTC1 |
| 250 | termocoppia fumi |
| 252 | fumi troppo caldi |
| 253 | pellet esaurito |
