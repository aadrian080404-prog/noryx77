# NORYX7 — Parallel execution gates 23
## 2027-01-01 · PR #213 · exact source snapshot

### Snapshot identity
- Audited source HEAD: `a9c00f9dba0b08ef1e2fdbad9169a429a1631b03`.
- Integration branch: `integration/postit-inventory-2026-12-02`.
- PR #213: open, draft, unmerged.
- Base: `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- No source-code change is included in this report-only commit. It records acceptance gates and prevents a planning artifact from being mistaken for implementation.

### CI at exact source HEAD
| Workflow | State | Conclusion |
|---|---|---|
| NORYX7 Core Verification | completed | success |
| NORYX7 Runner Smoke | completed | success |
| NORYX7 Source Secrecy | completed | success |
| NORYX7 JARVIS Polyglot Verification | completed | success |
| NORYX7 tests | completed | success |
| NORYX7 Foundation Verification | in_progress | not yet concluded |

Five of six workflows have completed successfully. Foundation Verification remains in progress; this is not an all-green CI state.

### Concurrent workstream acceptance gates

#### W01 — Principal identity and revocation
- Require proof-bound principal identity, key ID, challenge nonce and one-time consumption at the session boundary.
- Acceptance: replayed challenge, revoked principal, revoked key, unknown key and legacy bootstrap under protected profile all deny.
- Deployment gate: enrollment authority, key rotation/revocation propagation and recovery procedures have operational evidence.

#### W02 — ActionGate and capability boundary
- Require canonical ActionGate admission before any protected capability or provider dispatch.
- Acceptance: caller-supplied authorization callbacks, handler shortcuts, stale grants and mismatched execution IDs cannot bypass the canonical decision.
- Preserve explicit separation between policy approval and execution receipt.

#### W03 — PCTF intent/receipt/transition
- Runtime owns intent creation and transition evidence; callers cannot supply terminal status, signer identity, receipt authority or commit claims.
- Bind authenticated principal, exact action/policy digest, Recovery epoch, provider operation ID, provider receipt, independent verifier attestation and journal sequence.
- Acceptance: every field substitution, replay, cross-operation receipt and commit-without-verifier vector rejects.
- Memory publication is downstream of verified durable commit only.

#### W04 — Defense and segmentation
- Compose DefenseGate on the canonical protected dispatch path.
- Zone resolver must be backed by an authoritative registry/deployment authority; no inference from user-supplied zone labels.
- Acceptance: resolver unavailable, stale zone, source-zone mismatch, sensitive risk without separate review, and zone mutation during authorization all deny.

#### W05 — Recovery and execution leases
- Share one durable Recovery state/epoch authority with lease admission.
- Lease acquisition, assertion and settlement bind execution, resource, action digest, provider operation, epoch and monotonically increasing fencing token.
- Acceptance: concurrent claims, epoch changes, expiry, indeterminate outcomes and stale settlement remain fail-closed.
- Lease expiry alone never means the external operation did not happen.

#### W06 — Provider execution and recipient fencing
- Provider dispatch must bind the durable lease to the exact provider operation.
- Define a versioned recipient contract carrying operation ID, resource ID, action digest, Recovery epoch and fencing token.
- Recipient must atomically validate/advance the fence with the effect, or expose a provider-native idempotency/reconciliation primitive with equivalent guarantees.
- Acceptance: stale token, duplicate operation, changed resource/action, wrong epoch and lost response cannot cause an untracked replay.
- Current gateway does not yet consume DurableExecutionLeaseStore; SQLite recipient remains a reference, not a generic production adapter. Do not mark this gate complete.

#### W07 — Egress and OS boundary
- Bind resolver evidence to the actual socket peer and enforce destination policy at the OS/network boundary.
- Acceptance: DNS rebinding, peer mismatch, policy change, proxy bypass and unavailable policy authority deny.
- Deployment evidence must identify the firewall/socket enforcement point and its attestation; module presence is insufficient.

#### W08 — Network continuity and offline operation
- Separate local read/compute/commit from federated coordination and external effects.
- Require authenticated peer identity, membership epoch, replay protection, trusted time and reconciliation evidence on reconnect.
- Acceptance: partition, replay, peer spoofing, stale snapshot, incomplete reconciliation and unauthenticated transport cannot escalate offline authority.
- Actual mesh/LoRa/Wi-Fi Direct transports and partition testbeds remain deployment work.

#### W09 — Agent qualification and execution fabric
- Qualification records must be bound to exact agent/version/skill revision and reviewer authority.
- Acceptance: expired/revoked qualification and registry-only identity cannot independently authorize execution.
- Preserve ActionGate as the sole protected execution boundary.

#### W10 — Federation and membership
- Bind signed votes to proposal digest, membership digest and epoch; persist vote history.
- Add authenticated consensus transport, authoritative membership/reconfiguration service and partition-safe epoch transitions.
- Acceptance: duplicate/non-member/stale-epoch votes, split membership and equivocation are detected or fail closed.
- Existing quorum calculation and vote journal are not by themselves a distributed consensus deployment.

#### W11 — FINCH and financial finality
- Keep calibration evaluation separated from training/holdout and record dataset provenance.
- External settlement requires independently verifiable authority/receipt and explicit finality semantics.
- Acceptance: missing provenance, invalid holdout separation, unsigned receipt, duplicate settlement and ambiguous finality cannot be marked committed.
- No settlement finality is claimed from local ledger status.

#### W12 — Device, Android and deployment
- Device identity must be proof-bound; a client label or browser pairing flag is not an identity credential.
- Require external KMS/HSM evidence, deployment key lifecycle, OS egress evidence and independent runtime attestation.
- Acceptance: unpaired/untrusted device, stale enrollment, revoked key and missing deployment attestation cannot enter protected profile.
- Android build success alone does not close device enrollment or production deployment.

### Shared end-to-end release gate
No external effect may be called operationally verified until this complete chain is evidenced:
1. proof-bound principal and active key;
2. canonical ActionGate decision for the exact action;
3. Defense/segmentation decision from trusted zone authority;
4. durable Recovery epoch and resource lease;
5. provider dispatch bound to operation/resource/action/epoch/fencing token;
6. recipient-side atomic fence or provider-native equivalent;
7. signed provider effect receipt;
8. independent verifier attestation;
9. PCTF transition-pair validation;
10. durable journal commit;
11. memory publication after commit only;
12. independently inspectable audit evidence.

### Pilot scope and scheduling
The 12–16 week objective is a bounded controlled pilot, not global Matrix completion. The critical path is W01–W06 and W03's commit evidence; W07–W12 proceed concurrently behind named adapter/authority gates. Each pilot capability must have an explicit effect class, named provider/recipient, authority owner, rollback/reconciliation procedure, test fixture and evidence artifact. Capabilities without these remain disabled or read-only.

### Truthful status
- This commit is documentation and acceptance criteria only.
- It does not implement the gates above or change runtime enforcement.
- CI results above apply to source HEAD `a9c00f9dba0b08ef1e2fdbad9169a429a1631b03`, not to this documentation commit.
- `main` and frozen baseline `0eb4994d951327625e1fe0590f44b54d90f7dd22` remain untouched.
