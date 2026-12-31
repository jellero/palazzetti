"""Genera www/params.json: catalogo dei parametri PAR0..PAR105 con spiegazione.
Fonti (campo src):
  O = osservato su questa caldaia      D = nome nel PDF parametri DC15 dell'utente
  M = manuale Fumis ALPHA v3.3         F = tabella Fumis di un'altra caldaia (Ferlux Velika)
  ? = nessuna fonte
range = campo indicato dalla tabella F (per segnalare se il valore attuale è fuori: significato forse diverso).
"""
import json, sys

G_ACC, G_COC, G_FAN, G_AMB, G_H2O, G_FUMI, G_PUL, G_PEL, G_CONF, G_SPE, G_LIV, G_ALTRO = (
    "Accensione", "Coclea in funzionamento", "Ventola fumi / tiraggio", "Ventilatori ambiente",
    "Acqua e pompa", "Fumi", "Pulizia", "Tipo di pellet", "Configurazione", "Spegnimento e mantenimento",
    "Livello pellet", "Altro")

UNK = ("Funzione non documentata per questa caldaia.", "Non modificarlo: senza sapere a cosa serve, un valore sbagliato può causare allarmi o funzionamento anomalo.")
P = {}

def p(n, name, group, help_, use, src, rng=None, unit=""):
    P[n] = {"name": name, "group": group, "help": help_, "use": use, "src": src, "range": rng, "unit": unit}

# --- accensione
p(0, "Durata massima dell'accensione (Fuel Ignition)", G_ACC,
  "Tempo massimo che la caldaia si concede per accendere il pellet. Se allo scadere la fiamma non c'è, va in allarme mancata accensione.",
  "Alzalo di 1–2 se l'allarme di mancata accensione arriva con pellet umido o candeletta stanca. Abbassarlo non serve.",
  "D F", [8, 20], "min")
p(1, "Tempo di verifica fiamma (FireCheck)", G_ACC,
  "Dopo l'accensione, per quanto tempo la caldaia controlla che la fiamma sia stabile prima di passare al funzionamento normale.",
  "Di solito non si tocca. Se la fiamma si spegne subito dopo l'accensione, il problema di solito è il pellet o l'aria, non questo tempo.",
  "D F", [2, 6], "min")
p(2, "Non documentato", G_ACC, *UNK, "?")
for n, ph, use in ((3, "riscaldamento (HeatUp)", None), (5, "accensione (Fuel Ignition)", None), (7, "verifica fiamma (FireCheck)", None)):
    p(n, f"Coclea: pausa in {ph}", G_ACC,
      f"Quanto resta ferma la coclea tra un carico e l'altro durante la fase di {ph}. Unità: decimi di secondo.",
      "Più alto = meno pellet in quella fase. Se all'accensione il braciere si riempie troppo e fa fumo, alza di poco; se la fiamma fatica a partire, abbassa di poco.",
      "D F", [0, 200], "0,1 s")
    p(n + 1, f"Coclea: carico in {ph}", G_ACC,
      f"Per quanto gira la coclea a ogni carico durante la fase di {ph}. Unità: decimi di secondo.",
      "Più alto = più pellet in quella fase. Cambia di 2–5 alla volta e guarda la prossima accensione.",
      "D F", [10, 30] if n != 3 else [90, 130], "0,1 s")
# --- coclea in funzionamento
for k in range(5):
    p(9 + 2 * k, f"Coclea: pausa a potenza {k + 1}", G_COC,
      f"Quanto resta ferma la coclea tra un carico e l'altro alla potenza {k + 1}. Unità: decimi di secondo.",
      "Insieme al carico decide quanto pellet brucia a questa potenza. Più pausa = meno pellet.",
      "F", None, "0,1 s")
    p(10 + 2 * k, f"Coclea: carico a potenza {k + 1}", G_COC,
      f"Per quanto gira la coclea a ogni carico alla potenza {k + 1}. Unità: decimi di secondo.",
      "È la regolazione principale del pellet a questa potenza. Se la fiamma è debole e i fumi calano, alza di 1–2; se il braciere si riempie di pellet incombusto, abbassa.",
      "F", [6, 12] if k == 0 else [19, 23] if k == 4 else None, "0,1 s")
# --- ventola fumi
for n, ph in ((19, "spegnimento (StopFire)"), (20, "prova fuoco (TestFire)"), (21, "riscaldamento (HeatUp)"),
              (22, "accensione (Fuel Ignition)"), (23, "verifica fiamma (FireCheck)")):
    p(n, f"Tiraggio in {ph}", G_FAN,
      f"Quanta aria aspira la ventola dei fumi durante la fase di {ph}. Nel PDF DC15 è indicato come pressione (depressione obiettivo).",
      "Più alto = più aria. Troppa aria all'accensione raffredda il braciere e la fiamma non parte; troppo poca fa fumo.",
      "D F" if n in (22, 23) else "F", None)
for k in range(5):
    p(24 + k, f"Tiraggio a potenza {k + 1}", G_FAN,
      f"Quanta aria aspira la ventola dei fumi alla potenza {k + 1}. Su questa caldaia è un obiettivo di depressione: la ventola cambia giri per mantenerlo.",
      "Fiamma alta, lunga e gialla scura con braciere che si riempie = poca aria: alza di 2–3. Fiamma corta e nervosa che spegne il pellet = troppa aria: abbassa.",
      "D F" if k in (0, 4) else "F", None)
# --- ventilatori ambiente (stufe ad aria)
for n in range(29, 50):
    fan = "2" if n <= 39 else "3"
    p(n, f"Ventilatore ambiente {fan}", G_AMB,
      "Velocità di un ventilatore che soffia aria calda nella stanza, nelle varie fasi. Serve alle stufe ad aria.",
      "Su una caldaia ad acqua di solito non c'è questo ventilatore: non serve modificarlo.",
      "F", [0, 255])
# --- acqua
p(50, "Raffreddamento acqua: uscita", G_H2O,
  "Di quanti gradi deve scendere l'acqua sotto l'obiettivo per uscire dalla fase di raffreddamento acqua.",
  "Di solito non si tocca.", "F", [1, 20], "°C")
p(51, "Temperatura dell'acqua (obiettivo)", G_H2O,
  "La temperatura a cui la caldaia porta l'acqua dei termosifoni. Su questa caldaia è confermato: è lo stesso valore del controllo «Temperatura acqua».",
  "Cambialo dalla pagina Comandi. Più alto = termosifoni più caldi e più consumo.",
  "O", None, "°C")
p(52, "Temperatura acqua massima per la modulazione", G_H2O,
  "Sopra questa temperatura la caldaia riduce la potenza per non surriscaldare l'acqua.",
  "Di solito non si tocca.", "F", [45, 80], "°C")
p(53, "Raffreddamento acqua: ingresso", G_H2O,
  "Di quanti gradi l'acqua deve superare l'obiettivo per entrare nella fase di raffreddamento acqua.",
  "Di solito non si tocca.", "F", [0, 10], "°C")
# --- fumi
p(54, "Fumi: uscita dalla verifica fiamma", G_FUMI,
  "Temperatura dei fumi che conferma la fiamma accesa e fa passare al funzionamento normale.",
  "Se l'accensione fallisce anche con fiamma visibile, la soglia potrebbe essere alta.", "F", [40, 80], "°C")
p(55, "Fumi: massimo per la modulazione", G_FUMI,
  "Sopra questa temperatura dei fumi la caldaia riduce la potenza.",
  "Non alzarlo per avere più potenza: protegge scambiatore e canna fumaria.", "F", [150, 190], "°C")
p(56, "Fumi: fine dello spegnimento", G_FUMI,
  "Lo spegnimento finisce quando i fumi scendono sotto questa temperatura.",
  "Di solito non si tocca.", "F", [35, 60], "°C")
p(57, "Fumi: temperatura massima", G_FUMI,
  "Temperatura massima dei fumi: oltre questa la caldaia va in allarme fumi troppo caldi.",
  "È una sicurezza: non alzarlo. Se scatta, pulisci scambiatore e canna fumaria.", "D F", [200, 255], "°C")
p(58, "Non documentato (gruppo fumi)", G_FUMI, *UNK, "F")
p(59, "Fumi: minimo durante il funzionamento", G_FUMI,
  "Se a caldaia accesa i fumi restano sotto questa temperatura, la caldaia considera la fiamma spenta.",
  "Di solito non si tocca. Se va in allarme con fiamma debole, il problema è la fiamma, non questa soglia.", "F", [40, 60], "°C")
# --- pulizia
p(60, "Pulizia braciere: intervallo", G_PUL,
  "Ogni quanti minuti di funzionamento la caldaia fa una pulizia del braciere (aria forte per soffiare via la cenere).",
  "Con pellet che fa molta cenere abbassalo: pulizie più frequenti. 0 = probabilmente disattivata.", "F", [0, 60], "min")
p(61, "Pulizia braciere: durata", G_PUL,
  "Quanto dura ogni pulizia del braciere.", "Di solito non si tocca.", "F", [0, 120])
p(62, "Pulizia braciere: tiraggio", G_PUL,
  "Quanta aria aspira la ventola fumi durante la pulizia del braciere.", "Più alto = pulizia più energica.", "F", [100, 255])
for n in (63, 64, 65, 66):
    p(n, "Non documentato (gruppo pulizia)", G_PUL, *UNK, "?")
# --- pompa
p(67, "Pompa: fine dell'anticondensa", G_H2O,
  "Temperatura media mandata/ritorno sopra la quale la pompa passa dal funzionamento anticondensa a quello normale.",
  "Di solito non si tocca.", "F", [30, 70], "°C")
p(68, "Pompa: temperatura di avvio", G_H2O,
  "Temperatura dell'acqua a cui parte la pompa dei termosifoni.",
  "Più basso = i termosifoni si scaldano prima ma la caldaia resta più fredda a lungo (più condensa).", "F", [30, 70], "°C")
p(69, "Pompa: differenza mandata/ritorno per la modulazione", G_H2O,
  "Differenza di temperatura tra mandata e ritorno che la pompa cerca di mantenere.", "Di solito non si tocca.", "D F", [0, 15], "°C")
p(70, "Durata del riscaldamento (HeatUp)", G_ACC,
  "Quanto dura la fase di riscaldamento all'inizio dell'accensione.", "Di solito non si tocca.", "F", [20, 120])
p(71, "Calcolo del gradiente: tempo", G_FUMI,
  "Ogni quanto la caldaia misura di quanto salgono i fumi, per capire se la fiamma prende. Unità ×5 s nel PDF DC15.",
  "Di solito non si tocca.", "D F", [0, 255])
p(72, "Calcolo del gradiente: aumento richiesto", G_FUMI,
  "Di quanti gradi devono salire i fumi nell'intervallo precedente per considerare la fiamma in crescita.",
  "Di solito non si tocca.", "D F", [0, 255], "°C")
for n in (73, 74, 75):
    p(n, "Correzione per tipo di pellet", G_PEL,
      "Percentuali di correzione usate per i diversi tipi di pellet selezionabili.",
      "Si cambia scegliendo il tipo di pellet, non qui.", "F", None, "%")
p(76, "Configurazione dell'impianto", G_CONF,
  "Tipo di impianto (configurazione Fumis 0–4). Cambia il modo in cui la caldaia usa pompa, termostati e sonde.",
  "Non modificarlo: una configurazione sbagliata cambia il comportamento di tutta la caldaia.", "F", [0, 4])
p(77, "Non documentato (configurazione)", G_CONF, *UNK, "F")
for n in (78, 79, 80):
    p(n, "Sensore di fiamma in verifica fiamma", G_ACC,
      "Soglie usate durante la verifica fiamma.", "Di solito non si tocca.", "F")
p(81, "Non documentato", G_ALTRO, *UNK, "?")
p(82, "Depressione minima in accensione", G_FAN,
  "Tiraggio minimo che la caldaia deve misurare durante l'accensione. Sotto, va in allarme pressione/aria.",
  "Se l'allarme aria scatta con canna fumaria pulita, controlla prima guarnizioni e sportello.", "D F", [0, 100])
p(83, "Attesa prima del controllo della depressione", G_FAN,
  "Dopo quanti secondi dall'accensione la caldaia inizia a controllare la depressione minima.",
  "Di solito non si tocca.", "D F", [0, 120], "s")
p(84, "Non documentato (gruppo pressione)", G_FAN, *UNK, "F")
p(85, "Accumulo: differenza minima per avviare la pompa", G_H2O,
  "Con un accumulo (puffer), differenza mandata/ritorno minima per avviare la pompa.", "Serve solo con puffer.", "F", [0, 30], "°C")
p(86, "Accumulo: differenza massima per la modulazione", G_H2O,
  "Con un accumulo (puffer), differenza mandata/puffer per modulare la pompa.", "Serve solo con puffer.", "F", [0, 30], "°C")
p(87, "Mantenimento fiamma: ventola", G_SPE,
  "Velocità della ventola fumi nella modalità di mantenimento della brace (Keep Fire), se attiva.", "Di solito non si tocca.", "F")
p(88, "Mantenimento fiamma: coclea", G_SPE,
  "Carico di pellet nella modalità di mantenimento della brace (Keep Fire).", "Di solito non si tocca.", "F")
p(89, "Mantenimento fiamma: ventola (2)", G_SPE,
  "Secondo valore di ventola nella modalità di mantenimento della brace. In versioni precedenti di questa app era indicato come tolleranza del tiraggio: non confermato.",
  "Di solito non si tocca.", "F")
p(90, "Mantenimento fiamma: ripetizioni", G_SPE,
  "Ogni quanto si ripete il ciclo di mantenimento della brace.", "Di solito non si tocca.", "F")
p(91, "Secondo caricatore pellet (Feeder 2)", G_CONF,
  "Comando del secondo caricatore: con sensore capacitivo è la durata in secondi del carico; senza sensore è la percentuale del tempo della coclea principale.",
  "Serve solo se è installato un secondo caricatore.", "M")
p(92, "Tipo di pellet predefinito", G_PEL, "Tipo di pellet usato all'avvio (1–3).", "Scegli quello più simile al tuo pellet.", "F", [1, 3])
p(93, "Non documentato", G_ALTRO, *UNK, "?")
p(94, "Giorni per l'avviso di manutenzione", G_ALTRO,
  "Dopo quanti giorni la caldaia mostra l'avviso di manutenzione.", "Puoi adattarlo a ogni quanto fai fare la manutenzione.", "F", [84, 255], "giorni")
for n in (95, 96, 97):
    p(n, "Non documentato (gruppo acqua avanzato)", G_H2O, *UNK, "F")
p(98, "Sensore livello: serbatoio pieno", G_LIV,
  "Distanza in cm tra il sensore a ultrasuoni e il pellet quando il serbatoio è pieno.",
  "Va tarata: riempi il serbatoio e guarda la lettura del sensore nella pagina Adesso.", "M O", None, "cm")
p(99, "Sensore livello: livello basso", G_LIV,
  "Distanza in cm a cui la caldaia avvisa che il pellet sta finendo (e può avviare il carico).",
  "Più alto = avviso più tardi.", "M O", None, "cm")
p(100, "Sensore livello: serbatoio vuoto", G_LIV,
  "Distanza in cm che la caldaia considera serbatoio vuoto.", "Va tarata a serbatoio quasi vuoto.", "M O", None, "cm")
p(101, "Pulizia dopo lo spegnimento", G_SPE,
  "Per quanti secondi la ventola soffia dopo lo spegnimento per togliere la cenere dal braciere.", "Di solito non si tocca.", "M F", [0, 255], "s")
p(102, "Temperatura di riaccensione", G_SPE,
  "Temperatura usata per decidere la riaccensione dopo uno spegnimento.", "Di solito non si tocca.", "M F")
p(103, "Pompa modulante: velocità minima", G_H2O,
  "Velocità minima della pompa modulante, se presente.", "Serve solo con pompa modulante.", "M")
p(104, "Pompa modulante: velocità massima", G_H2O,
  "Velocità massima della pompa modulante, se presente.", "Serve solo con pompa modulante.", "M")
p(105, "Riservato", G_ALTRO, *UNK, "M")

missing = [n for n in range(106) if n not in P]
assert not missing, missing
json.dump({str(n): P[n] for n in range(106)}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("ok", len(P))
