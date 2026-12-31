# PALAZZETTI LabTools 2.7

Il setup.ini fornito conferma Distribution Version=2.7.0 e Path=bin\dp\LabTools 2.7.msi. Dipendenze National Instruments CVI e VC2008.

Il cfg.ini indica fwpath e snpath in .\firmware, docspath in .\docs, aggiornamenti abilitati. Le credenziali presenti nel file sono omesse.

Il pacchetto è identificato con certezza; non è ancora verificato quale versione sia stata eseguita sulla caldaia né la compatibilità con 3.1.89. Prossimo documento utile: firmware/sn.ini per verificare l'associazione del file 002_000119_45_052.hex al prodotto.

## Identificazione del firmware: verifiche aggiuntive

- Il nome dell'installer conferma la versione del pacchetto, non la versione software della centralina.
- Una [fonte tecnica secondaria](https://palazzetti-martina.blogspot.com/2021/11/identification-du-firmware.html) descrive `firmware/sn.ini` come tabella di associazione fra identificativo del firmware e codici prodotto nelle installazioni LabTools 2.7. Il manuale citato da tale fonte non era accessibile alla data della verifica: non applicare la convenzione di nome al file in esame come se fosse certificata.
- Nel progetto è citato `002_000119_45_052.hex`. I gruppi numerici fanno parte del nome; non è stato acquisito il file HEX né è stata verificata la sua associazione al modello o al firmware installato.
- Il manuale ufficiale [Fumis PC-PRO/uCOM](https://www.fumis.solutions/s/u/uCOM_ENG.pdf) conferma che servono file specifici dell'apparecchio forniti dal costruttore e che eventuali modifiche del software sono riservate a personale qualificato.
- Acquisire in sola lettura la sezione pertinente di sn.ini, la versione visualizzata dal display e il codice prodotto; conservare i dati identificativi personali e le credenziali fuori dal repository pubblico.

Non modificare sn.ini per forzare un'associazione, non aggirare autorizzazioni e non caricare firmware deducendone la compatibilità dal solo nome. Vedere [identificazione OEM](identificazione-oem.md).
