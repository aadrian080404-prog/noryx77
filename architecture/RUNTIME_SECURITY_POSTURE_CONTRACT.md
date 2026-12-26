# Runtime Security Posture Contract

## Purpose

The runtime and HTTP health endpoints expose a descriptive snapshot of controls that are actually configured on the current process. The snapshot is diagnostic evidence, not an attestation, certification, authorization decision, or proof that a remote deployment has the same configuration.

The health response must not infer that a control is active merely because its module, interface, or implementation exists in the repository.

## Fields

| Field | Meaning | Does not prove |
|---|---|---|
| `worker_envelope_required` | Runtime rejects operational execution paths that do not satisfy the worker-envelope policy. | That every external caller has a valid principal proof or that the OS enforces the envelope. |
| `skill_qualification_configured` | A qualification registry instance is attached to the runtime. | That every required agent/skill is approved, current, or independently reviewed. |
| `state_journal_persistent` | A StateJournal is configured with a durable SQLite path. | Encryption, backup, tamper-proof external anchoring, or disaster recovery. |
| `state_journal_encrypted` | StateJournal payloads use the configured authenticated cipher. | Key custody, KMS/HSM protection, rotation, or availability of keys after disaster. |
| `memory_encrypted` | Memory records are encrypted by the configured authenticated cipher. | Durable persistence; encrypted in-memory storage is still ephemeral. |
| `memory_persistent` | Encrypted memory uses a durable SQLite ciphertext store. | Replication, backup, cross-database atomicity, or recovery-point guarantees. |
| `provider_executor_configured` | A provider executor is connected to the canonical tool executor. | That all external effects use it or that a provider supports idempotency. |
| `provider_operation_ledger_configured` | The configured provider executor has an operation ledger. | Signed provider receipts, settlement finality, or universal provider coverage. |
| `independent_verifier_configured` | A verifier callback is supplied to the Universal Intelligence Fabric. | Organizational, cryptographic, or infrastructure independence of that verifier. |
| `external_kms_attested` | Reserved explicit attestation flag; currently false. | Nothing while false. |
| `os_egress_enforcement_attested` | Reserved explicit attestation flag; currently false. | Nothing while false. |
| `federated_consensus_attested` | Reserved explicit attestation flag; currently false. | Nothing while false. |

## Interpretation rules

1. A false field means the capability is not established by this runtime snapshot. It must not be silently upgraded based on code availability.
2. A true field describes configuration presence only, except where its definition explicitly says otherwise.
3. Encrypted and persistent are separate properties. An in-memory encrypted store is encrypted but not persistent.
4. A verifier callback is not independent merely because it is a separate function. Independence requires separately governed identity, trust roots, execution boundary, and evidence custody.
5. Health status and security posture are separate. A process can be healthy and operational while lacking production security controls.
6. Consumers must treat missing posture fields as unknown, not as true.
7. The snapshot is local to the process and point in time. It is not signed and must not be used as remote attestation.

## Deployment boundary

The ordinary web deployment currently constructs the operational runtime without a qualification registry, proof-bound principal authority, provider ledger, or independent semantic verifier. The HTTP health endpoints expose the observed configuration so operators can see this gap; they do not enable protected mode automatically.

The protected gateway/runtime integration is covered separately by integration tests. A passing integration test demonstrates that tested configuration path, not that the hosted deployment has adopted it.

## Change control

Any new posture field must include:
- a precise runtime-observable definition;
- a negative/default test proving that absent configuration reports false;
- a positive test proving that real configured state reports true;
- an explicit list of what the field does not prove.

Do not use a generic `secure=true` or `production_ready=true` flag.
