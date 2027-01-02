# NORYX7 — Exact-HEAD Parallel Status and Cross-Fabric Findings
Date: 2026-12-31
Target: PR #213 / integration/postit-inventory-2026-12-02
Audited commit: 9b0c7203d18fb2e0999346e1ed541e672fb8da95
Base: main / 7d900bc75843ea968aa5886d251dbfac83a5d93c
Status: source-level audit and acceptance register; not a production certification.

## 1. Scope and evidence discipline

This audit reads the exact PR head, not a moving branch name. It covers the shared execution path and W01-W12 concurrently. It distinguishes source implementation, runtime composition, local tests, adversarial evidence, federation, and production authority. A passing test suite does not prove that a dependency is provisioned in deployment. A durable local SQLite store is not automatically a distributed authority. A signed statement is not proof of settlement or semantic correctness.

The previous closure-wave contract remains in force. This document corrects several stale descriptions and records the next source-level blockers found at this exact head.

## 2. Cross-fabric findings

### 2.1 Principal proof and session continuity

Confirmed in source:
- gateway/principal_proof.py provides pre-enrolled Ed25519 key records, challenge issue/verification, one-time consumption, durable SQLite mode, and key revocation checks.
- gateway/server.py exposes POST /v1/session/challenge and proof-bound POST /v1/session.
- The gateway rejects legacy bootstrap sessions when the proof authority/protected profile is enabled.
- Authenticated sessions are revalidated against active principal/key state before runtime execution; the gateway creates the server-owned AuthenticatedUserPrincipal and passes it through RuntimeAdapter.
- tests/gateway/test_gateway_e2e.py covers successful HTTP proof/session propagation, invalid/legacy proof, duplicate JSON keys, exact raw-body binding, and revoked-principal no-dispatch.

Current classification: IMPLEMENTED; INTEGRATED through the gateway ingress/runtime adapter; TESTED with HTTP end-to-end and revocation cases.
Still open: externally governed enrollment and trust-root lifecycle; deployment proof that the durable authority and protected runtime are configured on every ingress; cross-process revocation/rotation under real multi-node deployment; platform and device identity binding beyond the browser principal.

### 2.2 Canonical worker and action execution

Confirmed in source:
- core/operational_runtime.py constructs the operational agent fabric and routes HYPERSYNTH through it.
- Protected worker-envelope mode requires qualification, persistent encrypted memory, an encrypted durable StateJournal, and an independent verifier.
- core/hypersynth_runtime.py uses ActionGate and constructs/revalidates strict worker execution context; core/worker_execution.py is the canonical adapter boundary.
- The capability broker denies direct handler execution outside the canonical ActionGate path.

Current classification: IMPLEMENTED; INTEGRATED in the protected operational runtime; TESTED by worker, ActionGate, runtime-boundary, and protected-profile suites.
Still open: prove every public ingress and every provider/device adapter uses the same protected composition; remove or isolate compatibility profiles in production packaging; externally attest runtime/device identity; adversarial cross-process tests for revocation, Recovery changes, and dispatch races.

### 2.3 Persistence, memory, and cryptographic lifecycle

Confirmed in source:
- core/state_journal.py supports durable SQLite commits and authenticated encryption when a cipher/key ID is supplied; protected runtime configuration requires encryption.
- core/secure_memory.py and memory hierarchy provide encrypted persistence primitives; protected profile requires persistent encrypted memory.
- core/key_lifecycle.py persists lifecycle metadata and audit events, but explicitly does not store raw key material and is not a KMS/HSM.
- core/canonical_digest.py supplies strict deterministic Python-runtime JSON canonicalization; it is not an RFC 8785 implementation.

Current classification: IMPLEMENTED; locally durable/encrypted when correctly configured; TESTED by journal, memory, and key lifecycle suites.
Still open: external KMS/HSM adapter and custody; key provisioning, rotation, revocation and recovery in deployment; OS/filesystem access controls; backup/restore and corruption recovery; independently anchored journal heads; cross-node causal reconciliation. Never treat SQLite durability or a local digest chain as tamper-proof against a privileged storage administrator.

### 2.4 Recovery, leases, provider effects, and recipient fencing

Confirmed in source:
- core/recovery_leases.py provides durable execution leases bound to Recovery state/epoch and monotonic fencing tokens.
- core/provider_operation_ledger.py is a SQLite-backed operation journal with explicit indeterminate states and optional strict provider-receipt and independent-verifier policies.
- core/provider_receipt.py and core/verifier_attestation.py use separately provisioned Ed25519 trust stores.
- core/provider_proof_bundle.py requires distinct provider and verifier identities/keys and binds the verifier assessment to the exact provider receipt.
- core/recipient_fencing.py is explicitly a SQLite test/reference recipient, not a production provider adapter; it atomically commits a local effect and fence and has replay/stale-token/conflict tests.

Current classification: IMPLEMENTED local primitives; INTEGRATED in selected canonical provider paths; TESTED locally and adversarially for important failure modes.
Still open: production recipient/provider adapters must enforce fencing at the actual effect boundary; provider key trust and revocation must be provisioned out-of-band; reconcile timeout/indeterminate outcomes with authoritative provider evidence; test crash windows between dispatch, remote effect, receipt, verification and local commit. A test recipient cannot certify remote recipient enforcement.

### 2.5 Verification and FINCH calibration

Confirmed in source:
- independent verifier attestations bind task digest, assessment digest, execution ID and Recovery epoch to a trusted verifier key.
- provider proof bundles require provider and verifier trust to be independent.
- core/finch_calibration.py requires separated training/holdout evidence and only labels calibration validated after holdout evaluation; its own module states this is not a guarantee of future calibration.

Current classification: IMPLEMENTED and TESTED as local evidence/calibration primitives.
Still open: independent governance and rotation of verifier identities; reproducible evaluation datasets; drift monitoring and rollback; semantic verifier quality against adversarial and out-of-distribution cases; external evidence that verifier and provider operators are actually independent.

### 2.6 Egress, offline continuity, and network evidence

Confirmed in source:
- core/egress.py supports durable policy storage and guarded DNS/connection evidence checks.
- core/network_continuity.py explicitly does not implement transports, routing, peer discovery or cryptographic proofs; its authenticated evidence verifier depends on externally composed context and replay-guard authorities.
- offline queue, secure channel, and network evidence replay primitives exist elsewhere in the branch.

Current classification: IMPLEMENTED local policy/evidence primitives; TESTED at software boundary.
Still open: real mesh/LoRa/Wi-Fi Direct/Bluetooth transports; OS firewall and socket enforcement; hardware/radio identity; durable shared replay protection; routing and peer discovery; congestion/partition/reordering tests across independent devices. Software policy alone cannot prove that the operating system or radio refuses an unauthorized packet.

### 2.7 Skill qualification and agent composition

Confirmed in source:
- core/skill_qualification.py supports durable qualification records, reviewer attestations and an audit chain.
- core/operational_fabric.py selects eligible agents and captures the exact qualification revision used for dispatch.
- The qualification registry does not itself grant execution authority; the canonical ActionGate and worker boundary remain required.

Current classification: IMPLEMENTED; INTEGRATED into the operational fabric; TESTED for qualification and stale/missing records.
Still open: independently governed reviewer trust roots, cross-node qualification replication/revocation, model/skill supply-chain provenance, and end-to-end tests that change qualification between selection, dispatch and result admission.

### 2.8 Federation and membership

Confirmed in source:
- core/federation_quorum.py verifies signed votes against one fixed membership epoch.
- core/federation_vote_journal.py durably records votes and can recompute quorum after restart.
- Both modules explicitly state they are not a consensus transport or membership service.

Current classification: IMPLEMENTED local quorum evaluation and durable vote evidence; TESTED at journal/quorum boundaries.
Still open: membership governance and epoch transition; authenticated node discovery and transport; replicated proposal ordering; leader/fault model; split-brain and partition behavior; anti-equivocation across independently operated nodes; recovery and key rotation across the federation. Do not label the current fixed-epoch quorum as distributed consensus.

### 2.9 Defense control plane and deceptive/mirror environments

Confirmed in source:
- core/defense.py provides DefenseMode, revocation, isolation, segmentation, recovery catalog and immutable-manifest primitives.
- DefenseController keeps mode, revoked principals, isolated/trusted components and security events in process memory.
- core/security_integration.py exposes a separate DefenseGate requiring an authoritative component-zone resolver.
- The inspected OperationalNORYXRuntime composition does not instantiate or require DefenseGate. ActionGate/Recovery remain the canonical action controls; DefenseGate must not become a competing authorization authority.
- The existing immutable manifest is not hardware attestation of live runtime state.
- No inspected runtime evidence establishes a production-isolated deception/mirror environment.

Current classification: IMPLEMENTED policy primitives; UNIT-TESTED as a separate bridge; NOT YET INTEGRATED as a mandatory DefenseGate in the canonical protected composition.
Still open: durable defense state/event authority; a single policy composition with ActionGate and Recovery; authoritative zone/component resolver; atomic revocation/containment race handling; real OS/network isolation; attested immutable deployment; explicit deception-zone isolation and proof that decoy activity cannot reach production secrets, state, or effectors.

## 3. PCTF status

The v1 JSON Schema and structural vectors exist under architecture/schemas/. The schema explicitly says structural validity does not confer authority or prove signatures, effects, verification, or commit. core/canonical_digest.py supplies deterministic local encoding, but the inspected head does not establish a complete PCTF runtime validator/issuer/verifier that is mandatory in every W01-W12 path.

Classification: SPECIFIED STRUCTURALLY; NOT YET A SINGLE MANDATORY RUNTIME FABRIC.
Required next slice:
1. typed immutable intent/receipt contracts;
2. domain-separated digest/signature verification;
3. semantic lifecycle validator, including status/observation/verification/commit consistency;
4. authority and epoch checks at each transition;
5. journal integration and idempotent receipt reconciliation;
6. adapter integration at gateway, worker, provider, offline queue and federation boundaries;
7. cross-process adversarial tests and exact-head CI.

Do not infer that a JSON Schema file is an executable security boundary.

## 4. Parallel closure matrix

| Segment | Current evidence level | Principal remaining closure gate |
|---|---|---|
| W01 Identity | Implemented / integrated / tested | External trust governance and fleet-wide revocation |
| W02 Execution | Implemented / integrated / tested | All ingress/effect paths share mandatory protected composition |
| W03 State & memory | Durable/encrypted primitives / tested | KMS/HSM, anchored integrity, cross-node recovery |
| W04 Recovery | Durable local leases / tested | Remote recipient enforcement and multi-process race proof |
| W05 Provider effects | Durable ledger and proof primitives / tested | Real provider receipts, authoritative reconciliation/finality |
| W06 Verification | Independent attestation primitives / tested | Independent governance and semantic adversarial quality |
| W07 Calibration | Holdout-gated FINCH calibration / tested | Drift, reproducibility, external governance |
| W08 Network | Durable egress/evidence primitives / tested | Real transports and OS/radio enforcement |
| W09 Cryptography | Key lifecycle metadata / tested | External key custody and fleet rotation |
| W10 Qualification | Durable registry / operational integration / tested | Reviewer governance and federation-wide revocation |
| W11 Federation | Fixed-epoch quorum + durable vote journal / tested | Membership service, transport, consensus and partition proof |
| W12 Settlement | Provider proof/ledger primitives / tested | Counterparty finality and double-entry reconciliation |

## 5. Cross-cutting order of operations (parallel, not sequential workstreams)

Run these as concurrent implementation lanes, with shared transition identifiers and exact-head evidence:

A. PCTF executable core: typed intent/receipt, semantic lifecycle, signatures and journal.
B. Defense composition: durable defense state, one canonical policy bridge, containment and decoy isolation.
C. Effect safety: recipient-enforced fencing, provider receipts, indeterminate reconciliation and settlement.
D. Principal/agent trust: external trust roots, revocation races, worker qualification and runtime attestation.
E. State integrity: encrypted journal/memory, KMS/HSM boundary, anchored head and crash/recovery.
F. Network/federation: durable replay authority, membership epochs, real transports and partition reconciliation.
G. Verification/calibration: independent verifier governance, holdout reproducibility and drift response.

Each lane must land code plus tests where feasible; docs alone do not close a lane. Shared acceptance requires no-dispatch/no-effect/no-commit/no-memory-write assertions on missing, stale, revoked, replayed, substituted or indeterminate evidence.

## 6. Exact-head change control

- Audited PR head: 9b0c7203d18fb2e0999346e1ed541e672fb8da95.
- PR #213 remains the integration target; main is the base and is not modified by this audit.
- Frozen architecture baseline remains read-only.
- CI results apply only to the exact commit SHA that ran them; do not transfer a green result to a later commit.
- No production-ready or globally federated claim is made by this register.
