# NORYX7 — Piano di esecuzione parallela e controllo delle scadenze
**Documento:** NORYX7_OPERATIONS/44_PARALLEL_EXECUTION_CONTROL_PLAN_2027-01-02.md  
**Data di riferimento:** 2 gennaio 2027  
**Scadenza invariata:** 2 maggio 2027  
**Repository:** aadrian080404-prog/noryx77  
**Branch di lavoro:** integration/postit-inventory-2026-12-02  
**PR:** #213 — aperta, draft, non merged  
**HEAD verificato prima di questo documento:** 5f93bb70d68e7973919f8b23d8ab1c770836b40e  
**Base PR:** main @ 7d900bc75843ea968aa5886d251dbfac83a5d93c  
**Baseline congelata da preservare:** architecture-freeze-2026-09-06 @ 0eb4994d951327625e1fe0590f44b54d90f7dd22

---

## 1. Mandato e vincolo temporale

Questo piano coordina l'avanzamento simultaneo dei segmenti NORYX7/NORYX77. Non sostituisce le specifiche originali e non riclassifica come nuove le idee già presenti nel Dossier Maestro: Resilient Mesh, LoRa/Meshtastic, Routing Poliritmico, Gaia Matrix, Universal Geometric Radar, Network Continuity e gli altri filoni storici restano parte del progetto.

Il 2 maggio 2027 è la data limite per una **prima versione operativa in un ambiente ospitante esplicitamente autorizzato**, con perimetro ristretto, controlli verificabili, monitoraggio, revoca e rollback. Non è una promessa di completamento della rete globale, dell'autonomia sistemica, dell'hardware proprietario o di ogni capacità cognitiva avanzata.

La pianificazione è parallela per workstream, ma i passaggi che proteggono effetti reali hanno dipendenze obbligatorie: nessun segmento può aggirare identità, autorizzazione, ActionGate, verifica indipendente, journal, recovery o consenso dell'host.

## 2. Stato iniziale verificato

### 2.1 Repository e CI

- PR #213 è aperta, draft e non merged.
- Il branch PR punta al commit 5f93bb70d68e7973919f8b23d8ab1c770836b40e.
- Il commit 5f93bb70 aggiunge il Report 43; è un aggiornamento documentale, non una nuova implementazione del codice.
- Al controllo del 2 gennaio, i sei workflow associati all'HEAD esatto della PR risultano completati con esito success: NORYX7 tests, Core Verification, Foundation Verification, JARVIS Polyglot Verification, Source Secrecy e Runner Smoke.
- Questo stato CI non prova che il sistema sia pronto per la produzione, non prova un deployment e non colma le limitazioni architetturali esplicitate nei report.
- main e la baseline congelata non devono essere modificati. Ogni cambiamento continua sul branch di lavoro o su branch dedicati, con confronto esplicito di base e HEAD.

### 2.2 Fatti tecnici da mantenere visibili

- Il runtime operativo collega HYPERSYNTH all'OperationalAgentFabric e applica il gate di qualificazione specialistica quando la registry è configurata.
- Il profilo protetto richiede qualificazione, memoria cifrata persistente, StateJournal cifrato, verificatore indipendente e recovery durevole.
- DefenseGate esiste come primitiva fail-closed, ma nel runtime operativo esaminato non è ancora composto con il percorso canonico ActionGate/Recovery. security_posture dichiara esplicitamente defense_gate_configured=false e defense_gate_enforced=false.
- Il provider operation ledger e i controlli di recovery sono disponibili in componenti dedicati, ma non costituiscono ancora fencing remoto generico o atomicità cross-database.
- Network Continuity contiene primitive locali; non equivale a trasporti mesh reali, peer discovery, routing multi-trasporto o prove end-to-end.
- La presenza di componenti per multimodalità, simulazione, geometria o apprendimento non dimostra encoder visivi, scene graph, addestramento esperienziale end-to-end o trasferimento cognitivo validato.
- I risultati CI devono essere attribuiti sempre allo SHA esatto. Un risultato precedente non si trasferisce automaticamente a un nuovo commit.

## 3. Workstream simultanei

### W0 — Integrità del progetto, configurazione e tracciabilità
**Obiettivo:** preservare l'unità NORYX7/NORYX77, la provenienza delle decisioni e la tracciabilità tra specifica, codice, test e deployment.

Attività:
- mantenere un registro unico delle decisioni architetturali e delle dipendenze;
- collegare ogni Post-it/ticket a file, commit, test e criterio di accettazione;
- marcare ogni affermazione come SPECIFIED, IMPLEMENTED, TESTED, DEPLOYED o OPERATIONAL;
- preservare nomi e semantica dei concetti storici, senza duplicarli o semplificarli;
- verificare PR base/head, branch e CI prima di ogni modifica.

Gate: nessuna modifica a main o alla baseline congelata; nessun claim senza evidenza riferita a uno SHA.

### W1 — Difesa runtime e DefenseGate
**Obiettivo:** portare il controllo difensivo dentro il percorso effettivo di ogni azione, non lasciarlo come catalogo o primitiva separata.

Attività:
- comporre DefenseGate con il percorso canonico di autorizzazione e dispatch;
- ottenere principal, componente, capability, zona e rischio da fonti runtime autorevoli, non da campi dichiarati liberamente dal chiamante;
- applicare fail-closed in caso di resolver assente, errore, dati malformati, revoca o cambio di zona;
- mantenere separata l'approvazione per operazioni sensibili;
- aggiungere test avversariali per revoca durante dispatch, cambio zona, lockdown, recovery e indisponibilità del controller;
- esporre in security_posture solo controlli realmente configurati e applicati.

Gate: il runtime deve dimostrare con test che un'azione non autorizzata non raggiunge l'effetto destinatario. La sola costruzione di DefenseGate non soddisfa il gate.

### W2 — Identità, autorizzazioni e confini dell'host
**Obiettivo:** rendere verificabile chi autorizza l'integrazione, quale sistema è protetto e quali privilegi sono concessi.

Attività:
- distinguere identità del proprietario/gestore, identità dell'host, principal runtime, agent identity e identità dell'utente;
- formalizzare invito, verifica dell'autenticità del messaggio, accettazione, scope, durata, rinnovo e revoca;
- impedire che il contatto remoto o la distribuzione online producano installazione, accesso o privilegi automatici;
- legare ogni autorizzazione a host, versione, capacità, scopo e perimetro;
- richiedere nuova autorizzazione per ogni espansione sostanziale dei privilegi;
- mantenere interfaccia e visibilità cliente nell'interfaccia già esistente del provider ospitante.

Gate: nessun accesso prima dell'autorizzazione verificata; revoca verificabile e propagata; nessuna escalation implicita.

### W3 — Provider effects, Recovery e integrità transazionale
**Obiettivo:** impedire replay, doppie esecuzioni e stati ambigui sugli effetti esterni.

Attività:
- completare il contratto stabile degli operation ID;
- collegare ledger, recovery lease e provider adapter lungo il medesimo percorso;
- definire il protocollo recipient-side di fencing per gli host che lo supportano;
- distinguere esito applicato, non applicato e indeterminato;
- richiedere riconciliazione indipendente prima di ripetere un effetto incerto;
- separare ricevuta del provider, attestazione del verificatore e prova di settlement;
- testare crash, timeout, riavvio, concorrenza, replay e revoca.

Gate: nessun failover su esito indeterminato; nessun effetto critico dichiarato completato senza prova del destinatario e riconciliazione.

### W4 — NORYX7 Matrix e continuità multi-trasporto
**Obiettivo:** trasformare le primitive di continuità in una rete di trasporto reale, eterogenea e verificabile.

Attività:
- mantenere i trasporti indipendenti e combinabili: Internet, fibra, 5G, reti private, mesh, Wi-Fi Direct, Bluetooth/BLE e LoRa/Meshtastic;
- assegnare a LoRa/Meshtastic messaggi compatti, allarmi, stato e coordinamento a bassa banda; non trasferimenti voluminosi;
- usare Bluetooth/BLE per prossimità e collegamenti locali dove autorizzati;
- realizzare peer discovery autenticata, sessioni cifrate, anti-replay, store-and-forward e routing con percorsi alternativi;
- preservare e formalizzare Routing Poliritmico secondo disponibilità, latenza, congestione, energia, urgenza, rischio, diversificazione e recovery;
- collegare Network Continuity ai trasporti effettivi e provare i percorsi end-to-end;
- trattare nodi offline e partizioni di rete secondo policy già autorizzate, sospendendo gli effetti critici non verificabili.

Gate: dimostrazione ripetibile di failover tra almeno due trasporti reali, autenticazione dei peer, revoca, replay protection e recupero dopo disconnessione. Nessun singolo trasporto deve essere requisito assoluto.

### W5 — PCT, coordinamento distribuito e risorse
**Obiettivo:** implementare la Polymorphic Cognitive Topology come topologia funzionale di agenti eterogenei, distinta dalla topologia fisica e da quella difensiva.

Attività:
- mantenere agenti non identici con ruoli, capacità, vincoli e rappresentazioni differenti;
- consentire più agenti per nodo e un agente su più nodi;
- introdurre scheduler basato su dipendenze, qualifiche, locality, budget, energia, latenza e stato del nodo;
- usare messaggi tipizzati e prove compatte, senza replicare indiscriminatamente contesti privati;
- distinguere parallelismo locale, scheduling distribuito, consenso e coordinamento federato;
- non trattare round-robin o vote journal come scheduler distribuito o consenso completo.

Gate: prove di assegnazione, revoca, fallimento nodo, dipendenze, limiti risorse e ricostruzione delle evidenze.

### W6 — HYPERSYNTH e ciclo cognitivo verificabile
**Obiettivo:** mantenere il nucleo cognitivo come organo interno specializzato e collegare ogni passaggio a evidenze e limiti.

Attività:
- consolidare percezione, correlazione, pianificazione, simulazione, assegnazione, esecuzione, cross-check e metacognizione;
- collegare il coordinamento concorrente al percorso canonico senza bypassare ToolExecutor, ActionGate, Recovery o contesto;
- distinguere proposta, osservazione, risultato, verifica indipendente e commit;
- impedire auto-approvazione, auto-promozione e modifica autonoma delle policy;
- verificare la gestione di output parziali, contraddittori, falliti e indeterminati.

Gate: percorso verticale end-to-end con identità, autorizzazione, esecuzione, prova indipendente, commit e aggiornamento memoria solo dopo commit.

### W7 — NEXUS e rappresentazione nativa
**Obiettivo:** portare NEXUS da specifica a componenti verificabili senza ridurlo a un parser testuale.

Attività:
- consolidare NEXUS Core, Graph, Protocol, Compiler, Verifier ed Evolution;
- definire tipi per concetti, entità, relazioni, immagini, formule, segnali, tempo, causalità, vincoli e prove;
- distinguere osservato, derivato, dimostrato, simulato, ipotizzato e ignoto;
- definire serializzazione canonica, digest, versioni, compatibilità e provenienza;
- collegare NEXUS a Post-it, multimodalità, HYPERSYNTH e MIRROR WORLD.

Gate: round-trip deterministico, validazione schema, preservazione provenienza e test su dati multimodali e contraddittori.

### W8 — Apprendimento esperienziale, Post-it e conoscenza collettiva
**Obiettivo:** trasformare esperienze di agenti in conoscenza ammissibile, senza confondere azione tentata con risultato verificato.

Attività:
- registrare percezione, ipotesi, piano, azione autorizzata, osservazione, errore di previsione, verifica e outcome;
- distinguere successi, fallimenti, dinieghi, interruzioni, parzialità e indeterminatezza;
- costruire Post-it tipizzati con provenienza, digest, stato epistemico, contraddizioni e scadenza di rivalidazione;
- deduplicare fonti e agenti correlati per evitare falsa corroborazione;
- mantenere dati privati locali per default e ammettere condivisione solo con base autorizzativa;
- separare memoria episodica, grafo semantico, skill candidate e aggiornamento dei pesi del modello;
- usare scacchi, giochi logici e simulazioni come ambienti controllati; misurare separatamente il trasferimento ad altri domini.

Gate: catena ricostruibile dalla conoscenza alla prova sorgente; holdout indipendente; anti-poisoning; nessun training su contenuti privati senza consenso e diritti.

### W9 — Percezione multimodale e visual cognition
**Obiettivo:** sviluppare rappresentazioni visive, spaziali, temporali e multimodali native.

Attività:
- mantenere gli envelope multimodali e i riferimenti ai payload con provenienza;
- implementare encoder reali e scene graph per oggetti, parti, geometria, layout, testo in immagine, movimento e relazioni temporali;
- collegare riferimenti visivi, concetti NEXUS, linguaggio, formule e azioni;
- preservare ambiguità, occlusione, incertezza e interpretazioni alternative;
- creare benchmark per ragionamento spaziale, diagrammi, analogie visive e previsione temporale.

Gate: test da input visivo nativo senza trascrizione testuale obbligatoria; valutazione su holdout e controesempi.

### W10 — MIRROR WORLD e validazione simulativa
**Obiettivo:** utilizzare i sette domini di simulazione per provare sistemi e difese prima di qualsiasi collegamento al mondo reale.

Attività:
- sviluppare Web sintetico, software/infrastrutture, cyber range, fisico/ingegneristico, socio-economico, ambientale e composito;
- mantenere provenienza, world graph, orchestrazione esperimenti, kernel di simulazione e confronto;
- isolare Reality Bridge, disabilitato di default e soggetto ad autorizzazione distinta;
- collegare scenari a test avversariali, fault injection, recovery e stress test;
- separare risultati simulati da osservazioni reali.

Gate: riproducibilità degli esperimenti, separazione dei domini e impossibilità di attivare Reality Bridge per errore.

### W11 — MIF, FRL e ragionamento formale
**Obiettivo:** formalizzare assunzioni, congetture, dimostrazioni e controesempi con verifica indipendente.

Attività:
- sviluppare Mathematical Intelligence Fabric e Gödel-aware Formal Reasoning Layer;
- associare a ogni dimostrazione premesse, dipendenze, limiti, versione del verificatore e controesempi;
- integrare solver e proof checker deterministici dove applicabili;
- rappresentare problemi aperti come aperti;
- non dichiarare risolti i problemi del millennio o altri problemi matematici senza prova verificata.

Gate: proof checking riproducibile e indipendente; nessuna equivalenza tra plausibilità generata e dimostrazione.

### W12 — Geometria, frattalità e ricerca esplorativa
**Obiettivo:** preservare e formalizzare i filoni geometrici originali senza attribuire loro sicurezza crittografica non dimostrata.

Attività:
- mantenere Geometric Binary Collapse, Incastro a Specchio Olografico, Labirinto Frattale, Geometric Identity, QFRP, Fractal QR, Post-It Shards, Modalità Specchio Fantasma, EBC, Computational Parasitism, Risonanza Frattale Simmetrica e Coordinate d'Onda Geometriche ad Alta Entropia;
- formalizzare oggetti matematici, invarianti, parametri, trasformazioni, complessità e condizioni di reversibilità;
- separare prototipi, simulazioni, ipotesi fisiche e proprietà dimostrate;
- sottoporre ogni uso crittografico a revisione matematica e crittoanalisi indipendente;
- mantenere Gaia Matrix e i filoni fisici speculativi come ricerca, non come capacità disponibile.

Gate: definizione formale, implementazione riproducibile, test e revisione indipendente prima di qualunque uso difensivo.

### W13 — Browser integrabile e sicurezza della navigazione
**Obiettivo:** fornire navigazione protetta come capability integrata nel sistema ospitante, non come app o interfaccia centrale NORYX7.

Attività:
- preservare il prototipo Android WebView v0.1 come artefatto di sviluppo, non confonderlo con l'architettura definitiva;
- definire il browser come capability che l'host può integrare e presentare attraverso la propria interfaccia;
- verificare isolamento, permessi, contenuti, download, redirect, storage, processi e policy di rete;
- mantenere assenza di telemetria non autorizzata e di bridge JavaScript non necessari;
- integrare i controlli di rete senza introdurre privilegi oltre lo scope dell'host.

Gate: test di sicurezza del browser, integrazione verificata nell'host e nessuna superficie di controllo utente separata imposta da NORYX7.

### W14 — Distribuzione, aggiornamenti e supply chain
**Obiettivo:** rendere possibile l'espansione remota solo attraverso un processo autenticato, esplicito e revocabile.

Attività:
- preparare comunicazione verificabile a organizzazioni e potenziali host;
- nessuna installazione o accesso automatico in seguito al contatto;
- verificare identità e autorità del soggetto che approva;
- firmare pacchetti, manifest, versioni e dipendenze;
- usare rollout graduale, canary, revoca, anti-downgrade e rollback;
- mantenere gli aggiornamenti entro i privilegi già concessi; nuovi privilegi richiedono nuova autorizzazione;
- produrre audit trail dell'accettazione, installazione, aggiornamento e disinstallazione.

Gate: installazione riproducibile solo dopo autorizzazione verificata; rollback testato; revoca e contenimento della supply chain dimostrati.

### W15 — Economic Fabric, governance e responsabilità
**Obiettivo:** progettare l'autonomia economica e istituzionale senza confondere previsioni con ricavi, contratti o capitale disponibile.

Attività:
- definire costi operativi, remunerazione dei contributi Matrix verificati, riserve e reinvestimento;
- separare capacità ospitate volontariamente da infrastrutture direttamente possedute, finanziate o controllate da NORYX7;
- definire livelli di autonomia: autosostentamento, infrastrutturale, produttiva e sistemica;
- progettare governance, separazione dei poteri, responsabilità legale, privacy e audit;
- mantenere prezzi e contratti precedentemente ipotizzati come scenari, non come ricavi acquisiti;
- impedire al sistema cognitivo di auto-assegnarsi budget, privilegi o capacità produttive senza autorizzazione indipendente.

Gate: modello economico con assunzioni verificabili, contabilità e governance; nessuna spesa o espansione autonoma non autorizzata.

### W16 — Pilot, audit e rilascio
**Obiettivo:** dimostrare una prima versione operativa circoscritta entro il 2 maggio 2027.

Attività:
- scegliere un ambiente ospitante non safety-critical e con autorizzazione esplicita;
- iniziare con osservazione, rilevamento, correlazione, contenimento reversibile e recovery controllato;
- effettuare test di carico, fault injection, revoca, isolamento, aggiornamento, rollback e incident response;
- completare audit tecnico, sicurezza, privacy, supply chain e governance;
- definire criteri di stop e rollback prima del pilot;
- produrre report di evidenza, limiti noti e piano di espansione.

Gate finale: nessun claim di operatività se mancano autorizzazione dell'host, identità verificata, policy, monitoraggio, revoca, recovery, audit e prova dei test end-to-end.

## 4. Finestre temporali e sovrapposizione

Le finestre mantengono il piano già concordato e sono intenzionalmente sovrapposte:

| Finestra | Periodo | Risultato vincolante |
|---|---|---|
| Settimane 1–2 | 2–15 gennaio | Contratti architetturali, inventario, dipendenze, baseline di test e criteri di accettazione allineati |
| Settimane 3–6 | 16 gennaio–12 febbraio | Vertical slice difensivo: identità, autorizzazione, DefenseGate runtime, ActionGate, provider/recovery, journal e memoria |
| Settimane 5–10 | 30 gennaio–12 marzo | Matrix: nodi, trasporti reali, peer authentication, routing, store-and-forward, revoca e continuità |
| Settimane 7–12 | 13 febbraio–26 marzo | Apprendimento, Post-it, NEXUS, multimodalità, MIRROR WORLD, MIF/FRL e validazione |
| Settimane 13–16 | 27 marzo–2 maggio | Integrazione host, supply chain, test end-to-end, audit, pilot e rilascio circoscritto |

Il lavoro di W0–W15 continua durante la finestra finale: il pilot non autorizza a interrompere la manutenzione, la verifica o la correzione dei segmenti.

## 5. Dipendenze critiche

- W1 dipende da W2 per identità, scope e autorità; W1 deve precedere ogni effetto reale.
- W3 dipende da W1/W2 e deve integrare il fencing nel destinatario, non soltanto nel chiamante.
- W4 dipende da W2 per identità dei peer e da W1 per l'ammissione; la rete non concede autorità.
- W5/W6 dipendono da W1–W3 per dispatch, effetti e recovery; il coordinamento non può aggirare i gate.
- W7/W8/W9 devono condividere schema, provenienza e stato epistemico; la conoscenza non è automaticamente autorizzazione.
- W10 è il banco di prova per W1–W9 e non deve attivare effetti reali per default.
- W11/W12 possono avanzare in ricerca in parallelo, ma nessun risultato non verificato entra nella base di sicurezza.
- W13/W14 dipendono da W1/W2 e dal modello di integrazione ospite.
- W15 governa risorse, remunerazione e autonomia; non può modificare le policy di sicurezza.
- W16 dipende da tutti i gate di sicurezza e governance, non dal semplice completamento del codice.

## 6. Regole di avanzamento

1. Ogni workstream deve produrre codice o un artefatto verificabile, test, dipendenze e stato.
2. Ogni modifica deve essere fatta sul branch corretto e sul HEAD appena verificato.
3. Nessun aggiornamento sovrascrive il freeze o forza il branch.
4. I test devono includere casi avversariali, crash, replay, revoca e failure modes, non soltanto il percorso positivo.
5. Le prove sono attribuite allo SHA esatto e al workflow esatto.
6. Nessun componente viene dichiarato operativo per il solo fatto che esista una classe, una specifica o una suite verde.
7. I controlli di sicurezza devono essere deterministici e governati indipendentemente dal modello.
8. Le azioni su sistemi ospitanti richiedono autorizzazione esplicita e scope verificabile.
9. In caso di evidenza insufficiente, il sistema deve degradare in modo sicuro e sospendere gli effetti non verificabili.
10. Ogni segmento mantiene il proprio ritmo, ma la scadenza comune resta il 2 maggio 2027.

## 7. Definition of Done per il pilot del 2 maggio

Il pilot può essere dichiarato operativo soltanto se:

- l'host ha autorizzato esplicitamente installazione, perimetro e privilegi;
- identità e chiavi sono verificate, revocabili e gestite con responsabilità definite;
- DefenseGate e ActionGate sono effettivamente composti nel runtime;
- i provider con effetti sono protetti da operation ID stabili, ledger, riconciliazione e fencing al destinatario, dove richiesto;
- recovery, journal e memoria rispettano il commit verificato;
- l'osservazione e il contenimento sono testati in ambiente isolato e poi nel pilot autorizzato;
- almeno due percorsi di comunicazione reali sono testati per continuità, autenticazione e revoca;
- gli aggiornamenti sono firmati, verificati, graduali e reversibili;
- il pilot dispone di audit, monitoraggio, incident response, criteri di stop e rollback;
- privacy, governance e responsabilità dell'host sono documentate;
- i test end-to-end e gli audit si riferiscono alla release esatta candidata.

La prima versione non deve eseguire azioni autonome safety-critical né dichiarare immunità agli attacchi. La finalità è dimostrare una difesa continua e circoscritta, con autorità limitata e prove verificabili, che possa essere estesa soltanto dopo nuovi gate.

## 8. Registro delle dichiarazioni non consentite

Fino a prova contraria non dichiarare:
- rete mesh globale già operativa;
- peer discovery o routing multi-trasporto end-to-end già implementati;
- consenso federato completo;
- fencing remoto universale o atomicità cross-database;
- KMS/HSM esterno già attivo;
- enforcement OS-wide di rete già attivo;
- apprendimento esperienziale o training multimodale end-to-end già operativo;
- NEXUS completo o prove matematiche non verificate;
- Reality Bridge attivo;
- autonomia economica o produttiva già raggiunta;
- protezione di infrastrutture critiche già certificata.

Queste sono linee di lavoro e obiettivi, non capacità da presumere.

---

**Stato del documento:** piano di controllo e integrazione; non è un'attestazione di produzione.  
**Prossimo punto di controllo:** verifica dell'HEAD successivo, aggiornamento dei gate W1–W16 e attribuzione di ogni risultato al relativo commit.
