# 38 — Parallel Execution Backlog and Release Gates
Date: 2027-01-02
Repository: `aadrian080404-prog/noryx77`
PR #213 branch: `integration/postit-inventory-2026-12-02`
Source baseline audited: `76d50089b6c187fd9569cfa3f8cda2ae3d684cc0`
PR base: `7d900bc75843ea968aa5886d251dbfac83a5d93c`
PR state at inspection: open, draft, unmerged.

## Exact-head CI snapshot
At the final check for this report, five workflows had completed successfully and Foundation Verification remained in progress:
- NORYX7 Source Secrecy — success
- NORYX7 JARVIS Polyglot Verification — success
- NORYX7 Runner Smoke — success
- NORYX7 tests — success
- NORYX7 Core Verification — success
- NORYX7 Foundation Verification — in progress

Do not call this 6/6 green until Foundation Verification completes successfully on this exact SHA.

## Execution rule
Work in parallel across W01–W12, but integrate shared enforcement boundaries in dependency order. A segment is not complete because a primitive, design note, test fixture, or constructor option exists. Completion requires production-path composition, negative tests, crash/race tests, exact-head CI, and deployment evidence where applicable.

## Parallel work packages

### WP01 — Identity, enrollment, and key lifecycle (W01/W12)
- Preserve proof-bound principal sessions and revocation checks.
- Define device enrollment attestation separately from browser/client labels.
- Add rotation, revocation, compromise recovery, and key-version rollback tests.
- Release evidence: independently verifiable key custody and lifecycle; KMS/HSM or equivalent attested boundary; no secret material in source, logs, or build artifacts.

### WP02 — Canonical authorization and provider execution (W02/W04)
- Keep the ActionGate/JARVIS marker mandatory.
- Derive provider action digest from canonical serialized action data, not caller-provided digest.
- Bind authenticated principal, capability, target, effect class, provider contract version, and stable operation ID.
- Add tests proving no alternate direct handler can execute an effect.
- Release evidence: every protected effect crosses the same audited boundary; denied/revoked requests produce no provider call or effect.

### WP03 — Recovery lease and recipient fencing (W03/W04)
- Integrate DurableExecutionLeaseStore only after trusted resource identity, action digest, operation ID, owner identity, and Recovery epoch are available from canonical runtime context.
- Acquire lease before dispatch reservation; revalidate persisted lease and Recovery epoch immediately before the provider boundary.
- Define recipient-side atomic compare-and-apply contract: fencing token check and side effect must share one transaction/linearization point at the recipient. A sender-side preflight cannot prevent a stale sender from racing after its check.
- Preserve active/indeterminate leases after timeout, crash, or ambiguous response. Reconcile from independent evidence; never release by TTL alone.
- Required adversarial tests: concurrent claims, stale fence, epoch change, lease expiry, owner/resource/action/operation substitution, duplicate IDs, crash after effect before acknowledgement, and lost response.
- Release evidence: production recipient adapter proves atomic fence enforcement; generic SQLite reference implementation is not sufficient.

### WP04 — Defense and segmentation (W05)
- Keep DefenseGate fail-closed and require registry-backed authoritative zone resolution.
- Add an explicit review-authority protocol for sensitive-risk requests; do not silently downgrade risk.
- Compose defense decision into the canonical effect path before dispatch and revalidate the security context at the last responsible boundary.
- Required tests: missing registry, stale zone, zone changes during authorization, revocation races, lockdown, segmentation revoke, sensitive action without review, and bypass attempts.
- Release evidence: runtime posture reports configured/enforced only after the actual effect path invokes the gate.

### WP05 — PCTF, evidence, and journal (W06/W07)
- Generate transition intent/receipt from runtime-owned authenticated context.
- Verify signatures and resolve signer/authority keys independently of structural schema validation.
- Bind intent digest to ActionGate decision, Recovery epoch/fencing token, provider operation/receipt, independent verifier verdict, and durable journal commit.
- Make receipt validation mandatory at protected effect and commit boundaries.
- Memory publication occurs only after authoritative journal commit; retries must be idempotent and crash-safe.
- Required tests: caller-supplied receipt substitution, signer/key revocation, replay, transition mismatch, crash between effect/receipt/journal/memory, and memory projection failure.
- Release evidence: replayable audit chain and independent verifier can reconstruct each accepted transition.

### WP06 — Egress and network continuity (W08)
- Separate policy evidence from actual OS enforcement.
- Implement supported OS firewall/socket controls and test bypass through alternate interfaces, IPv6, DNS rebinding, proxy, and direct IP paths.
- Authenticate resolver/peer evidence; bind nonce, clock, peer, policy revision, and session; enforce replay protection.
- Treat mesh/LoRa/Wi-Fi Direct/Bluetooth as distinct transport adapters with explicit threat models and transport-specific tests.
- Required tests: partition, delayed/reordered/duplicated frames, peer spoofing, replay, clock skew, route changes, and reconnect reconciliation.
- Release evidence: independent host-level observation that policy is enforced, plus real multi-node transport tests. Local offline admission hooks alone do not satisfy this gate.

### WP07 — Agent qualification and workload isolation (W09)
- Bind selected worker to exact qualification revision and signed envelope.
- Separate model/agent eligibility from execution authority.
- Test stale qualifications, revoked agent keys, prompt/data boundary contamination, worker substitution, resource quotas, and termination.
- Release evidence: no agent can dispatch protected effects outside ActionGate and the same lease/evidence path.

### WP08 — Federation and membership (W10)
- Preserve fixed-membership signed vote semantics and durable vote journal.
- Specify membership authority, epoch transitions, quorum reconfiguration, key rotation, equivocation handling, and partition behavior before consensus transport integration.
- Required tests: conflicting votes, stale epoch, member revocation, quorum loss, replay, split brain, and recovery.
- Release evidence: independently attested membership and consensus decision; a vote journal alone is not consensus.

### WP09 — FINCH and financial integrity (W11)
- Enforce immutable dataset provenance, training/holdout separation, model/version lineage, calibration monitoring, and drift alarms.
- Keep settlement authorization separate from settlement finality.
- Require external authoritative receipt plus independent verifier for finality.
- Required tests: dataset contamination, holdout leakage, drift, duplicate settlement, ambiguous bank response, and replay.
- Release evidence: no transaction represented as final without independently verifiable external settlement evidence.

### WP10 — Scale, resilience, and observability (cross-segment)
- Build representative workload profiles across records, tenants, endpoints, APIs, and concurrent protected actions.
- Measure p50/p95/p99 latency, throughput, availability, queue depth, recovery time, data loss, false positives/negatives, and operator workload.
- Run sustained load, burst, fault injection, rolling restart, partition, and recovery exercises.
- Report record scale separately from endpoint count, workload coverage, and physical infrastructure coverage.
- Release evidence: reproducible benchmark datasets, scripts, raw outputs, environment manifests, and independent review.

## 16-week critical path
- Weeks 1–2: freeze threat model, protected action taxonomy, identity/resource registry contract, recipient fencing contract, and measurable baseline.
- Weeks 3–5: provider lease integration, recipient atomic fencing adapter, DefenseGate composition, PCTF runtime evidence, and adversarial unit/integration suites.
- Weeks 6–8: journal/memory atomicity, OS egress enforcement, transport adapters, device enrollment and key lifecycle.
- Weeks 9–11: multi-node federation/membership, agent isolation, FINCH provenance, financial receipt adapters.
- Weeks 12–14: scale and fault campaigns; multi-tenant deployment; recovery and operator runbooks.
- Weeks 15–16: independent security review, production-like deployment qualification, residual-risk acceptance, and staged authorized rollout.

This is a critical-path plan, not a claim that the listed capabilities already exist. Any workstream blocked on a missing trusted authority or recipient contract remains fail-closed rather than substituting caller-provided metadata.

## Operational scope and safety
The 16-week objective is a meaningful operational protection capability across explicitly qualified workloads and deployments. Millions of records processed do not imply millions of protected endpoints. Endpoint, API, network segment, workload, and physical infrastructure coverage must each be measured separately. Industrial or safety-critical actuation remains excluded until independent safety interlocks, operator authorization, and applicable certification are demonstrated.

## Integrity
This commit adds an execution backlog and release criteria only. It does not change runtime source code, does not alter `main`, and does not modify the frozen architecture baseline. CI status above is tied to the exact source baseline SHA and must be refreshed for this documentation commit.
