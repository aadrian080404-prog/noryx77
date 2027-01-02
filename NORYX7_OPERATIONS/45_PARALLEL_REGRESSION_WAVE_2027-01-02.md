# NORYX7 — Ondata parallela di regressione e controllo cross-workstream
**Documento:** NORYX7_OPERATIONS/45_PARALLEL_REGRESSION_WAVE_2027-01-02.md  
**Data:** 2 gennaio 2027  
**Obiettivo operativo invariato:** 2 maggio 2027  
**Repository:** aadrian080404-prog/noryx77  
**Branch:** integration/postit-inventory-2026-12-02  
**PR:** #213 — open, draft, unmerged  
**HEAD esatto di questa ondata:** ea39734955f24364d54ad254504d59f453266341  
**Commit di partenza:** 946f1bb42ed814d5bbb4b91b8a01970782e20b2c  
**Base PR:** main @ 7d900bc75843ea968aa5886d251dbfac83a5d93c  
**Baseline congelata:** architecture-freeze-2026-09-06 @ 0eb4994d951327625e1fe0590f44b54d90f7dd22 — non modificata.

---

## 1. Modifiche effettive di questa ondata

È stato aggiunto `tests/test_parallel_boundary_regressions.py` per estendere i test cross-workstream senza attribuire al runtime integrazioni che non sono ancora dimostrate.

### W1/W2 — DefenseGate, identità e autorizzazione
Cinque regressioni nuove verificano:
- autorizzazione anche per il traffico same-zone, senza bypassare il DefenseController;
- revoca del principal;
- rifiuto di una zona dichiarata dal chiamante che non coincide con quella del registro autorevole;
- rilevamento del cambio di zona durante l'autorizzazione;
- rifiuto del rischio sensibile senza autorità di revisione indipendente;
- comportamento fail-closed se il registro non è disponibile.

### W4 — Network Continuity / Matrix
Sei regressioni nuove verificano:
- binding delle prove a nodo, principal, runtime, recovery epoch e state version;
- verifica dell'autenticatore sui byte canonici;
- rifiuto di epoch non aggiornati;
- rifiuto del replay;
- rilettura del contesto dopo callback potenzialmente bloccanti;
- requisiti di fencing del destinatario, ricevuta e finalità per gli effetti esterni;
- commit locale offline accodato per riconciliazione, senza fingere un commit remoto.

Questi test esercitano primitive già presenti. Non implementano trasporti radio, peer discovery, routing reale o enforcement OS-wide e non dimostrano che DefenseGate sia già collegato a tutti i percorsi runtime.

## 2. CI sullo SHA esatto

Sul commit `ea39734955f24364d54ad254504d59f453266341`, il controllo GitHub Actions ha restituito:

| Workflow | Stato rilevato |
|---|---|
| NORYX7 tests | completed / success |
| NORYX7 Core Verification | completed / success |
| NORYX7 JARVIS Polyglot Verification | completed / success |
| NORYX7 Runner Smoke | completed / success |
| NORYX7 Source Secrecy | completed / success |
| NORYX7 Foundation Verification | pytest completo success; verifica browser ancora in esecuzione all'ultimo controllo |

I passi Compile e Test della suite NORYX7 tests sono completati con successo. Anche Compile e l'intera pytest suite di Foundation Verification sono completati con successo; il passaggio separato Verify NORYX Browser non aveva ancora concluso all'ultimo controllo.

Non attribuire sei workflow verdi finché il sesto non risulta completed/success. I risultati si riferiscono esclusivamente allo SHA indicato. Non costituiscono certificazione di sicurezza, attestazione di deployment o prova di copertura globale.

## 3. Stato dei workstream dopo l'ondata

| Workstream | Avanzamento di questa ondata | Lavoro ancora vincolante |
|---|---|---|
| W0 Integrità | HEAD, PR, base e freeze ricontrollati | Registro di decisioni e prove mantenuto per ogni commit |
| W1 Difesa runtime | Regressioni DefenseGate aggiunte e suite pytest superata | Composizione obbligatoria nel percorso runtime ActionGate/Recovery |
| W2 Host e autorizzazioni | Regressioni su zona autorevole, revoca e rischio | Enrollment, scope host, autorità di approvazione e revoca in deployment |
| W3 Provider/Recovery | Contratti e gap restano espliciti | Lease dispatch binding e fencing atomico presso il destinatario reale |
| W4 Matrix/rete | Regressioni su evidence freshness, replay e offline admission | Trasporti reali, peer discovery, routing, sessioni e failover end-to-end |
| W5 PCT | Rimane distinto dalla topologia fisica | Scheduler eterogeneo, dipendenze, risorse, revoca e prove di coordinamento |
| W6 HYPERSYNTH | Nessuna modifica che alteri il ciclo canonico | Percorso verticale con commit e memoria dopo verifica indipendente |
| W7 NEXUS | Validatori e specifiche esistenti preservati | Round-trip e interoperabilità con multimodalità/Post-it/MIRROR WORLD |
| W8 Apprendimento/Post-it | Provenienza e gate anti-poisoning restano requisiti | Pipeline esperienziale completa, holdout e valutazione del transfer |
| W9 Visual cognition | Envelope multimodali esistenti preservati | Encoder, scene graph e benchmark nativi |
| W10 MIRROR WORLD | Reality Bridge resta disabilitato per default | Esperimenti riproducibili nei sette domini e fault injection |
| W11 MIF/FRL | Verifica formale indipendente resta vincolo | Proof checker, dipendenze e controesempi riproducibili |
| W12 Geometria/Gaia | Nomi e filoni storici preservati | Formalizzazione matematica e revisione indipendente |
| W13 Browser | Foundation browser check in corso | Integrazione come capability dell'host e security test |
| W14 Distribuzione | Nessun accesso automatico ammesso | Firma, autorizzazione host, rollout, revoca e rollback |
| W15 Economic Fabric | Autonomia e ricavi restano scenari, non risultati acquisiti | Contabilità, governance, budget e remunerazione verificabile |
| W16 Pilot | Scadenza invariata | Host autorizzato, audit, recovery, monitoraggio e test end-to-end |

## 4. Decisioni di sicurezza non negoziabili

- Nessuna modifica a `main` o al freeze.
- Nessun accesso all'host in seguito al solo invio di un messaggio di contatto.
- Nessuna autorità derivata da label, zona o scope forniti dal chiamante.
- Nessun effetto esterno se identità, policy, recovery, prova del destinatario o settlement non sono verificabili.
- Nessuna ripetizione automatica di un effetto con esito indeterminato.
- Nessuna promozione di output simulati, ipotesi o risultati non verificati a conoscenza certificata.
- Nessuna dichiarazione di protezione di infrastrutture critiche prima di audit, autorizzazione, qualificazione e prova sul deployment effettivo.

## 5. Sequenza immediata

1. Attendere e verificare la conclusione di Foundation Verification, compreso il controllo browser, sullo SHA esatto.
2. Integrare DefenseGate solo quando principal, component identity e zona arrivano da un registry autorevole e il controllo può essere applicato in ogni percorso ActionGate/dispatch senza bypass.
3. Collegare DurableExecutionLeaseStore al provider dispatch attraverso un contesto runtime non falsificabile dal chiamante; mantenere gli effetti disabilitati quando il destinatario non supporta fencing atomico.
4. In parallelo, avanzare trasporti Matrix, scheduler PCT, NEXUS, apprendimento, multimodalità, MIRROR WORLD, FRL, browser, supply chain ed Economic Fabric tramite specifiche/test/artefatti propri, senza aspettare la chiusura del W1.
5. Ogni nuova capacità deve avere test, failure modes, prova e stato esplicito; la scadenza del 2 maggio non viene spostata.

**Conclusione:** questa ondata ha aggiunto copertura di regressione effettiva su difesa e continuità e ha superato i passaggi pytest eseguiti. Non ha ancora chiuso la composizione DefenseGate-runtime, il fencing provider-destinatario o i trasporti Matrix reali. Il piano parallelo prosegue su tutti i workstream.
