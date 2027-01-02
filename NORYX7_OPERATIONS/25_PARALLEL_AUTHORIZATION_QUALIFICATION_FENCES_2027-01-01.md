# NORYX7 — Parallel continuation 25: authorization and qualification fences
## 2027-01-01 · PR #213

### Repository boundary
- Starting verified HEAD: `fcfa1adb2635758b6a562b636fc0afbe90a5d4ac`.
- Test-wave commits: `0e0ac4d92ffc7f8788ec8924908b0e4d5b3e787b`, then `ba72ad9feafb0af3dd4d71903cd0f5609d0c901e`.
- Current report is committed on `integration/postit-inventory-2026-12-02`.
- PR #213 remains open, draft and unmerged; base remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- `main` and frozen baseline `0eb4994d951327625e1fe0590f44b54d90f7dd22` remain untouched.

### New executable regression coverage

**W04 — Defense / authoritative zone resolution**
- Added `core/test_security_integration.py` regression for resolver outputs `True`, integer `1`, and a `str` subclass.
- These values must not be accepted as canonical zone identifiers.
- The DefenseController authorization method must not be invoked when the authoritative zone result is malformed.
- This protects the resolver boundary; it does not claim DefenseGate has been composed into the production runtime.

**W09 — Agent skill qualification**
- Added `core/test_skill_qualification.py` cross-instance SQLite regression.
- One registry instance captures an approved qualification snapshot.
- A second instance suspends that skill.
- The first instance must re-read the persisted revision and reject its commit callback; the callback must not execute.
- This verifies a local durable qualification fence across registry instances; it does not make qualification itself an execution grant.

### Parallel workstream ledger

| Workstream | Verified local capability / next gate |
|---|---|
| W01 Identity | Ed25519 principal proof, session binding and revocation; production enrollment and key lifecycle authority remain open. |
| W02 ActionGate | Canonical protected dispatch and one-shot authorization; all protected effect paths must remain on this route. |
| W03 PCTF | Strict semantic intent/receipt validation and digest binding; runtime-owned generation, cryptographic authority resolution and durable commit composition remain open. |
| W04 Defense | Resolver and DefenseGate primitives; runtime composition and trusted zone registry remain open. |
| W05 Recovery | Durable epoch and lease store; provider dispatch binding and recipient-side fencing remain open. |
| W06 Provider | Durable operation ledger, stable IDs and indeterminate reconciliation; no claim of generic atomic recipient fencing. |
| W07 Egress | Durable policy and authenticated resolver evidence primitives; OS-wide firewall/socket enforcement remains external. |
| W08 Continuity | Authenticated evidence and conservative offline/federated admission primitives; real mesh/radio transports and deployment trust roots remain open. |
| W09 Agent fabric | Qualification revision pinning, reviewer evidence and eligibility; production governance and monitoring remain open. |
| W10 Federation | Signed fixed-epoch vote validation and quorum calculation; consensus transport and membership reconfiguration authority remain open. |
| W11 FINCH / finance | Analysis/calibration primitives; dataset provenance and independent settlement finality remain unattested. |
| W12 Device / deployment | Android/gateway components; proof-bound device enrollment, KMS/HSM and deployment attestations remain open. |

### CI evidence
- Immediately before this wave, exact HEAD `fcfa1adb2635758b6a562b636fc0afbe90a5d4ac` had six of six workflows completed successfully: Source Secrecy, Runner Smoke, Core Verification, JARVIS Polyglot Verification, tests and Foundation Verification.
- The resulting test-wave HEAD `ba72ad9feafb0af3dd4d71903cd0f5609d0c901e` was queried; no workflow runs had yet been returned for that SHA at report creation.
- Therefore the new W04/W09 tests are committed but are not yet claimed as CI-passing. Poll CI against the exact latest PR HEAD.

### Execution boundary
The next high-value implementation task is still the W05/W06 provider-recipient contract. A local lease check before dispatch is not atomic with a remote effect. Do not enable external side effects on the strength of a preflight lease alone. The recipient must enforce the resource, operation, action digest, Recovery epoch and monotonic fencing token in the same atomic boundary as the effect, or a provider-native equivalent must be independently demonstrated.

All work remains confined to the PR integration branch. The bounded pilot target remains evidence-gated; local unit tests do not establish production deployment, external authority, OS enforcement, transport availability or financial finality.
