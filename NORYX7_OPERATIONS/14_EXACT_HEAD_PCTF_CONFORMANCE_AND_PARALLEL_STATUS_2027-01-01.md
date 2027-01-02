# NORYX7 — Exact-head parallel closure update (2027-01-01)

## Scope and repository boundary

This update records the PCTF conformance work completed on the integration branch. It does not modify `main` or the frozen architecture baseline. The evidence below is commit-specific; workflow results from an earlier commit are not transferred to the latest head.

## PCTF v1 — semantic validator corrections

- Aligned the opaque receipt-signature structural bound with `architecture/schemas/pctf-transition-v1.schema.json`: non-empty strings up to 2048 characters are accepted by the structural validator. This does not verify a cryptographic signature or trust root.
- Added strict string-type checks for protocol enum fields. Malformed non-string values now raise the validator's controlled `ValueError` instead of leaking an unhashable-type exception.
- Added tests for the signature boundary (2048 accepted, 2049 rejected) and malformed enum types.
- Corrected `valid_indeterminate_receipt` in the published vector file by adding the schema-required signer and signature fields.
- Added a test that loads the published intent and indeterminate-receipt fixtures and passes them through the semantic validator.

Commits:
- `5793e4c1240019ece5399e2a55a9ba1dc69a4b71` — signature bound.
- `4367d35b7422abb8cf2add971f50cb2d23f6a947` — signature boundary tests.
- `603b33f2a401cec8bc6288057e7906a14c3a5db0` — strict enum type validation.
- `fcf9e848a3afe85dd2002cfe45b07a4924dddab8` — malformed enum tests.
- `0cf1fb70dd1d2a97b0f3829a7c13923188c98648` — schema-complete receipt vector.
- `70b7af1ff53c8ee60e02ec8f8a0691763d32f4cb` — published-vector validator test.

## Verification snapshot

For the exact predecessor code head `fcf9e848a3afe85dd2002cfe45b07a4924dddab8`:
- NORYX7 tests: completed successfully.
- NORYX7 Core Verification: completed successfully.
- JARVIS Polyglot Verification: completed successfully.
- Source Secrecy: completed successfully.
- Runner Smoke: completed successfully.
- Foundation Verification: still in progress at the last observation; Python compile and complete pytest steps had completed, while Android/browser verification was still running.

The latest head `70b7af1ff53c8ee60e02ec8f8a0691763d32f4cb` has no workflow runs returned yet. No CI pass is claimed for the two commits after `fcf9e84`.

## Cross-workstream status and next integration gates

- W01/W04/W10: qualification-gated operational dispatch and version-bound skill checks exist. Distributed authority, signed reviewer attestations, and cross-node lease/fencing remain open.
- W02/W03/W06: principal proof, ActionGate, verification and journal primitives exist. PCTF is still a standalone validator: it is not yet a mandatory envelope at every protected runtime/provider entrypoint. Cryptographic receipt verification and authority resolution remain separate mandatory work.
- W05/W12: provider idempotency and durable operation-ledger primitives exist, with optional strict receipt/reconciliation paths. Universal wiring across every provider path and settlement/accounting remain open.
- W07: FINCH calibration code exists with holdout gating; real-world datasets and independent validation remain open.
- W08/W09: durable egress policy/leases and encrypted persistence primitives exist. OS-level socket/radio enforcement, complete mesh transports, external KMS/HSM and cross-node key recovery remain open.
- W11: signed vote validation and durable vote journaling exist. Membership reconfiguration, consensus transport and replicated payload/state remain open.
- Defense: DefenseGate is implemented and tested as a separate boundary, but canonical runtime composition does not yet require it. Integrating it requires an authoritative principal-to-component-zone resolver and must not create a competing authorization authority alongside ActionGate and Recovery.

## Explicit non-claims

This update does not claim PCTF runtime integration, cryptographic signature verification, distributed consensus, production mesh networking, KMS/HSM readiness, or production readiness of W01–W12.
