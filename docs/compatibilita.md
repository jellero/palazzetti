# Compatibilità delle centraline

Analisi del 1° gennaio 2027: quali stufe, termostufe e caldaie a pellet si possono collegare al nostro sistema. I dati per la pagina prodotto sono in [`compatibilita.json`](compatibilita.json): ogni riga ha marchio, serie, tipo, centralina, stato, certezza, note e fonti.

## Cosa serve al nostro sistema

Dal [bus e registri](bus-e-registri.md), dal [collegamento hardware](collegamento-hardware.md) e dall'agente `software/router/fumis_agent.lua`:

| Requisito | Valore verificato |
|---|---|
| Centralina | Fumis ALPHA (ATech Elektronika); verificata solo su una caldaia Palazzetti (DC15/CT15) |
| Collegamento | in parallelo al pannello, sdoppiatore sul cavo centralina–pannello; il pannello resta collegato |
| Livelli | seriale TTL di pochi volt (TX, RX, GND), adattatore USB‑TTL CH343; l'alimentazione del pannello non si collega |
| Velocità | 38400 baud, 8N1, nessun controllo di flusso |
| Frame | 11 byte `[tipo][8 dati][marcatore][checksum]`; tipi `0x00` poll, `0x01` scrittura, `0x02` lettura, `0x04` display; l'agente trasmette solo dopo un poll `0x00` |
| Registri | `0x2000`–`0x20FF` stato/temperature/contatori, `0x1C00`+n parametri, `0x80A2`/`0x810C` limiti |

Una stufa è «nostra» solo se ha **tutte** queste cose. Oggi il collegamento è fatto col router; il prodotto sarà la scheda ESP32 (vedi sotto). Una centralina diversa (Micronova, Tiemme, Duepi, MCZ Maestro, Edilkamin) vuole un altro driver e, se il collegamento è via cavo, una variante dello stadio d'ingresso: non basta cambiare cavo. La consideriamo comunque se ha un canale bidirezionale: seriale, RS485, Wi-Fi locale o radio/Bluetooth.

## Stati

- **Compatibile**: stessa centralina Fumis e stesso bus, fonte affidabile o prova sul campo.
- **Probabile**: stessa famiglia Fumis secondo fonti pubbliche; va provata sul campo prima di venderla come compatibile.
- **In sviluppo**: altra centralina, ma con un canale bidirezionale (seriale TTL, RS232, RS485, Wi-Fi locale, Bluetooth/RF) e un protocollo documentato o ricavato dalla community; servono un driver nel firmware ESP32 e, per i cavi, una variante dello stadio d'ingresso.
- **Non previsto**: nessun canale bidirezionale utilizzabile (solo cloud chiuso o solo contatto on/off). Al momento nessun marchio analizzato è in questo stato.

Riepilogo: 1 compatibile, 14 probabili, 20 in sviluppo, 0 non previsti.

## Tabella

| Marchio | Serie | Tipo | Centralina | Stato | Certezza | Fonti |
|---|---|---|---|---|---|---|
| Palazzetti | Caldaie a pellet con centralina Fumis ALPHA (verificata su DC15/CT15) | caldaia | Fumis ALPHA 65 | **Compatibile** | alta | [S4](https://www.pieces-de-poele.com/dhtml/notice.php?file=33985c84d52e276d98bb9056501d90c3147e5e#page=1), [WPALA](https://github.com/Domochip/WPalaControl) |
| Palazzetti | Stufe ad aria predisposte Connection Box | stufa | Fumis (famiglia ALPHA) | **Probabile** | media | [WPALA](https://github.com/Domochip/WPalaControl), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/), [S4](https://www.pieces-de-poele.com/dhtml/notice.php?file=33985c84d52e276d98bb9056501d90c3147e5e#page=1) |
| Palazzetti | Termostufe (Idro) predisposte Connection Box | termostufa | Fumis (famiglia ALPHA) | **Probabile** | media | [WPALA](https://github.com/Domochip/WPalaControl), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/), [S4](https://www.pieces-de-poele.com/dhtml/notice.php?file=33985c84d52e276d98bb9056501d90c3147e5e#page=1) |
| Palazzetti | Ecofire (stufe e Ecofire Idro) | stufa | Fumis (famiglia ALPHA), da confermare | **Probabile** | media | [ECOFIRE](https://cdn.palazzetti.it/website/pimcore/documenti_commerciali/504b/504bfe57af26d6927bf39f6bdd68ab92.pdf), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/) |
| Royal (Royal 1915) | Stufe a pellet predisposte Connection Box | stufa | Fumis (famiglia ALPHA), da confermare | **Probabile** | media | [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/) |
| Fonte Flamme | Modelli con FFBox / FFBox2 | stufa | Fumis | **Probabile** | media | [WPALA](https://github.com/Domochip/WPalaControl), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/), [AGUA](https://github.com/jipem01/py-agua-iot), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| Jøtul | Stufe a pellet con Jøtul Connection Box | stufa | Fumis | **Probabile** | media | [WPALA](https://github.com/Domochip/WPalaControl), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/) |
| TurboFonte | Stufe a pellet con Connection Box | stufa | Fumis | **Probabile** | media | [WPALA](https://github.com/Domochip/WPalaControl), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094) |
| Godin | Stufe con Kit Wi-Fi C-Box | stufa | Fumis | **Probabile** | media | [WPALA](https://github.com/Domochip/WPalaControl), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/) |
| Invicta | Stufe con Kit Wi-Fi C-Box | stufa | Fumis | **Probabile** | media | [WPALA](https://github.com/Domochip/WPalaControl), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/) |
| Casatelli | Stufe con Kit Wi-Fi | stufa | Fumis | **Probabile** | media | [WPALA](https://github.com/Domochip/WPalaControl), [HA_PALA](https://www.home-assistant.io/integrations/palazzetti/) |
| Alpis | non specificata | stufa | Fumis | **Probabile** | bassa | [WPALA](https://github.com/Domochip/WPalaControl) |
| Faizen | non specificata | stufa | Fumis | **Probabile** | bassa | [WPALA](https://github.com/Domochip/WPalaControl) |
| HETA | non specificata | stufa | Fumis | **Probabile** | bassa | [WPALA](https://github.com/Domochip/WPalaControl), [HA_FUMIS](https://www.home-assistant.io/integrations/fumis/) |
| Austroflamm / HAAS+SOHN / EcoSpar | Modelli con modulo Fumis WiRCU | stufa | Fumis (firmware e bus non documentati) | **Probabile** | bassa | [HA_FUMIS](https://www.home-assistant.io/integrations/fumis/), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094) |
| Extraflame | Stufe e termostufe (Total Control 3.0) | stufa | Micronova | **In sviluppo** | alta | [ESPH_MN](https://esphome.io/components/micronova/), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094) |
| La Nordica | Stufe a pellet (gruppo La Nordica-Extraflame) | stufa | Micronova | **In sviluppo** | media | [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| Piazzetta | Stufe a pellet (app MyPiazzetta) | stufa | Micronova | **In sviluppo** | media | [AGUA](https://github.com/jipem01/py-agua-iot), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| Ravelli | Stufe con modulo Wi-Fi T009 Navel 2.0 / WiNET | stufa | Micronova (probabile) | **In sviluppo** | media | [RAVELLI_HA](https://community.home-assistant.io/t/ravelli-pellet-stove-t009-navel-2-0-wifi-module/234508), [ENI23_8](https://github.com/eni23/micronova-controller/issues/8), [AGUA](https://github.com/jipem01/py-agua-iot), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094) |
| Jolly Mec | Stufe e termocamini a pellet | stufa | Micronova | **In sviluppo** | media | [AGUA](https://github.com/jipem01/py-agua-iot), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| Karmek | Stufe a pellet | stufa | Micronova | **In sviluppo** | media | [AGUA](https://github.com/jipem01/py-agua-iot), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| Laminox | Stufe e termostufe (Remote Control 2.0) | stufa | Micronova | **In sviluppo** | media | [AGUA](https://github.com/jipem01/py-agua-iot), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| Nobis | Stufe con app Nobis-Fi | stufa | Micronova (probabile) | **In sviluppo** | bassa | [AGUA](https://github.com/jipem01/py-agua-iot) |
| Eva Calòr | Stufe a pellet (EvaCalòr - PuntoFuoco) | stufa | Micronova | **In sviluppo** | media | [AGUA](https://github.com/jipem01/py-agua-iot), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| Kalor | Stufe a pellet (gruppo AMG) | stufa | Micronova | **In sviluppo** | media | [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094) |
| Cadel | Stufe a pellet | stufa | Micronova | **In sviluppo** | media | [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| Lincar | Stufe a pellet (app My Corisit) | stufa | Micronova | **In sviluppo** | media | [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller), [CORISIT](https://apps.apple.com/it/app/my-corisit/id1485204777), [AGUA](https://github.com/jipem01/py-agua-iot) |
| Thermorossi | Stufe con modulo WiNET / iControl | stufa | Micronova (probabile) | **In sviluppo** | media | [THR_HACF](https://forum.hacf.fr/t/integration-poele-a-granules-thermorossi-winet/79702), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094) |
| MCZ | Modelli Easy Connect (non Maestro) | stufa | Micronova | **In sviluppo** | bassa | [AGUA](https://github.com/jipem01/py-agua-iot), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller) |
| MCZ | Maestro / Maestro+ | stufa | Elettronica MCZ Maestro | **In sviluppo** | media | [MCZ_GW](https://github.com/Chibald/maestrogateway), [HOMEY_MN](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094) |
| Moretti Design (Moretti Fire) | Stufe e termostufe | stufa | Micronova o Tiemme secondo il modello | **In sviluppo** | bassa | [AGUA](https://github.com/jipem01/py-agua-iot), [LECTRONZ](https://lectronz.com/products/micronova-pellet-stove-controller), [TIEMME_HA](https://community.home-assistant.io/t/tiemme-4heat-stove-wifi-controller/374040) |
| Edilkamin | Stufe e termostufe (The Mind, scheda Leonardo) | stufa | Edilkamin (Leonardo) | **In sviluppo** | bassa | [EK_PY](https://github.com/AndreMiras/edilkamin.py), [EK_HA](https://community.home-assistant.io/t/edilkamin-pellet-stove-controlled-with-the-mind/471872), [EK_FIBRA](https://forum.fibra.click/d/46384-collegamento-stufa-pellet-edilkamin-modulo-inngenso) |
| Tiemme (marchi vari) | Centraline Tiemme con modulo 4Heat (es. Carinci, Milkuz, Oranier) | stufa | Tiemme | **In sviluppo** | media | [TIEMME_ESPH](https://github.com/leoshusar/4heat-esphome), [TIEMME_HA](https://community.home-assistant.io/t/tiemme-4heat-stove-wifi-controller/374040) |
| Duepi (marchi vari) | Centraline Duepi EVO (es. De Dietrich, Duroflame) | stufa | Duepi EVO | **In sviluppo** | bassa | [DUEPI](https://github.com/aceindy/Duepi_EVO) |
| Sideros | Stufe a pellet | stufa | Micronova (probabile) | **In sviluppo** | bassa | [SETTOREZERO](https://www.settorezero.com/wordpress/archivio/servizi/pellet-stove-web-control-controllo-remoto-stufe-a-pellet-tramite-wifi/), [STUFASMART](https://stufasmart.it/) |

La colonna «Certezza» dice quanto è solida l'attribuzione della centralina, non se il collegamento funziona.

## Cosa servirebbe per le altre centraline

Il dispositivo di riferimento è la **scheda ESP32 rev A** (ESP32‑S3 con Wi‑Fi e Bluetooth LE, in progettazione in `hardware/scheda-esp32/`): prende il posto di router, adattatore e sdoppiatore, ha il passante RJ45 centralina/pannello, la presa RJ12 opzionale per la porta Connection Box e uno stadio d'ingresso open drain tollerante ai 5 V. Per ogni centralina:

| Centralina | Protocollo noto | Cosa cambia sulla scheda ESP32 |
|---|---|---|
| Fumis su cavo del pannello | quello attuale | niente: è il caso di partenza |
| Fumis su porta Connection Box | stesso protocollo (libreria Domochip/Palazzetti) | variante con J3 RJ12 montato; verificare piedinatura (cavo incrociato o dritto secondo WPalaControl) e se anche lì la centralina manda i poll `0x00` a cui il firmware si aggancia |
| Micronova | 1200 baud 8N2, una sola linea dati, lettura RAM/EEPROM per indirizzo ([ESPHome](https://esphome.io/components/micronova/)); indirizzi diversi tra schede | stesso ESP32 (ESPHome lo fa già su ESP32); serve una variante dello stadio d'ingresso per la linea half-duplex (la scheda Micronova espone GND, 5 V, 20 V, DATA), altro connettore, driver e mappa registri per famiglia di scheda |
| Tiemme | RS232 9600 baud su RJ11 6P4C ([4heat-esphome](https://github.com/leoshusar/4heat-esphome)) | variante con transceiver RS232 (es. MAX3232) e presa RJ11, driver nuovo; esclusi i modelli a comandi AT |
| Duepi EVO | ricavato dall'app e dal modulo Wi-Fi ([Duepi_EVO](https://github.com/aceindy/Duepi_EVO)) | driver nuovo; livelli e connettore da misurare |
| MCZ Maestro | WebSocket locale del modulo Wi-Fi, porta 81 ([maestrogateway](https://github.com/Chibald/maestrogateway)) | nessun cavo: l'ESP32 parla col modulo Maestro sulla Wi-Fi di casa; driver WebSocket nel firmware, formato che cambia col firmware MCZ |
| Edilkamin (The Mind) | Bluetooth LE e API ricavati ([edilkamin.py](https://github.com/AndreMiras/edilkamin.py)) | nessun cavo: l'ESP32‑S3 ha già il BLE; driver BLE nel firmware; da verificare se funziona senza login al cloud |

## Cosa verificare col cliente prima della vendita

1. Foto dell'**etichetta della centralina** (marca, modello, codice ricambio): «Fumis ALPHA» o codice Palazzetti tipo 002520700 per la famiglia compatibile.
2. Foto della **targhetta** della stufa o caldaia (modello e codice prodotto; la matricola si può coprire).
3. Se esiste o è prevista una **Connection Box** / FFBox / C-Box e quale app usa il cliente (app Palazzetti = indizio Fumis; app Agua IOT, Navel, WiNET = Micronova; 4Heat = Tiemme; MyDPremote = Duepi).
4. **Connettore** tra centralina e pannello (RJ45, RJ11/RJ12) e se il pannello è un display con tasti separato dalla centralina.
5. Per i modelli «Probabile», una prova di lettura sul campo prima di segnarli come «Compatibile».

## Fonti

| Sigla | Fonte | Cosa dice |
|---|---|---|
| WPALA | [Domochip/WPalaControl](https://github.com/Domochip/WPalaControl) | Modulo per stufe con controller Fumis: Palazzetti, Jotul, TurboFonte, Godin, Fonte Flamme, Invicta, Casatelli, Alpis, Faizen, HETA; connettore RJ12 |
| HA_PALA | [Home Assistant, integrazione Palazzetti](https://www.home-assistant.io/integrations/palazzetti/) | Connection Box di Palazzetti, Royal 1915, TurboFonte, Jøtul; C-Box Godin/Invicta; FFBox Fonte Flamme; Kit Wi-Fi Casatelli; porta seriale RJ11/RJ12 |
| HA_FUMIS | [Home Assistant, integrazione Fumis](https://www.home-assistant.io/integrations/fumis/) | Fumis WiRCU (cloud): Austroflamm, EcoSpar, HAAS+SOHN, Heta; le Fumis Alpha senza WiRCU (Palazzetti, Jotul, …) usano la seriale |
| S4 | [Scheda ricambi N100/O100/Fumis](https://www.pieces-de-poele.com/dhtml/notice.php?file=33985c84d52e276d98bb9056501d90c3147e5e#page=1) | Fumis Alpha 65-230-BOX, tipo Palazzetti 002520700; nello stesso documento anche schede N100/O100 |
| ECOFIRE | [Catalogo Palazzetti Ecofire](https://cdn.palazzetti.it/website/pimcore/documenti_commerciali/504b/504bfe57af26d6927bf39f6bdd68ab92.pdf) | Tutta la gamma Ecofire si collega all'app Palazzetti tramite Connection Box |
| ESPH_MN | [ESPHome, MicroNova](https://esphome.io/components/micronova/) | 1200 baud 8N2, interfaccia optoisolata; provato su Extraflame Ketty Evo 2.0 e Ilary Top |
| LECTRONZ | [Micronova pellet stove controller](https://lectronz.com/products/micronova-pellet-stove-controller) | Elenco di marchi con schede Micronova (AMG/Kalor, Cadel, Corisit/Lincar, EvaCalor, Jolly Mec, Karmek, Laminox, La Nordica/Extraflame, MCZ, Moretti Design, Piazzetta…) |
| AGUA | [py-agua-iot](https://github.com/jipem01/py-agua-iot) | Marchi sulla piattaforma cloud Agua IOT di Micronova |
| HOMEY_MN | [App Homey Micronova](https://community.homey.app/t/app-pro-micronova-nordic-fire-amg-extraflame-jolly-mec-piazzetta-ravelli-thermorossi-and-more-pellet-stoves/163094) | App Agua IOT per marchio; WiNET per Thermorossi e Ravelli; MCZ Maestro ed Extraflame Total Control 2.0 su cloud diversi |
| RAVELLI_HA | [Forum HA, Ravelli T009 Navel 2.0](https://community.home-assistant.io/t/ravelli-pellet-stove-t009-navel-2-0-wifi-module/234508) | Modulo Wi-Fi Ravelli prodotto da Micronova |
| ENI23_8 | [micronova-controller, issue 8](https://github.com/eni23/micronova-controller/issues/8) | «Ravelli sembra usare elettronica Micronova», non garantito |
| THR_HACF | [Forum HACF, Thermorossi WiNET](https://forum.hacf.fr/t/integration-poele-a-granules-thermorossi-winet/79702) | Integrazione locale per Thermorossi con modulo WiNET/Micronova |
| CORISIT | [App My Corisit](https://apps.apple.com/it/app/my-corisit/id1485204777) | App per Lincar, Arce, Vulcania, sviluppata da Micronova |
| MCZ_GW | [maestrogateway](https://github.com/Chibald/maestrogateway) | MCZ Maestro comunica via WebSocket |
| EK_HA / EK_FIBRA | [Forum HA, Edilkamin The Mind](https://community.home-assistant.io/t/edilkamin-pellet-stove-controlled-with-the-mind/471872), [forum fibra.click](https://forum.fibra.click/d/46384-collegamento-stufa-pellet-edilkamin-modulo-inngenso) | Cloud/Bluetooth; porta seriale usata solo come contatto on/off |
| TIEMME_ESPH / TIEMME_HA | [4heat-esphome](https://github.com/leoshusar/4heat-esphome), [forum HA Tiemme 4Heat](https://community.home-assistant.io/t/tiemme-4heat-stove-wifi-controller/374040) | RS232 9600 su RJ11; utenti con Carinci, Milkuz, Moretti Design Aqua Vision, Oranier |
| DUEPI | [Duepi_EVO](https://github.com/aceindy/Duepi_EVO) | Protocollo ricavato per centraline Duepi EVO |
| EK_PY | [edilkamin.py](https://github.com/AndreMiras/edilkamin.py) | Client open source dell'API The Mind con supporto Bluetooth (BLE) |
| SETTOREZERO | [Settorezero, Pellet Stove Web Control](https://www.settorezero.com/wordpress/archivio/servizi/pellet-stove-web-control-controllo-remoto-stufe-a-pellet-tramite-wifi/) | Telecomando Micronova usato su molte stufe, Sideros compresa |
| STUFASMART | [StufaSmart](https://stufasmart.it/) | Modulo Wi-Fi per schede Micronova; Sideros nell'elenco di compatibilità |

## Limiti

- Quasi tutte le fonti sono progetti open source, forum e app store, non documenti dei costruttori. Nessun costruttore pubblica un elenco «modello → centralina».
- Un'app Wi-Fi Micronova (Agua IOT, Navel, WiNET) dimostra il modulo Wi-Fi, non sempre la scheda dentro la stufa.
- Lo stesso marchio può usare centraline diverse secondo serie e anno (es. Fonte Flamme, MCZ, Moretti Design, forse Palazzetti).
- **Sideros**: solo fonti commerciali di moduli Micronova, nessun documento del costruttore. **Moretti Fire**: non è verificato che sia lo stesso marchio di Moretti Design.
- Per Royal ed Ecofire la centralina è dedotta dalla Connection Box Palazzetti, non letta su una scheda.
